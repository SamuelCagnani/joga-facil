import json
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

logger = logging.getLogger("match-service")

_serializador = TypeSerializer()
_recurso = None
_tabela_cache = None
_cliente = None
_sns = None

CAMPOS_PARTIDA = (
    "id",
    "court_id",
    "court_name",
    "establishment_name",
    "court_owner_id",
    "title",
    "date",
    "start_time",
    "end_time",
    "max_players",
    "price_per_player",
    "participants_count",
    "status",
    "organizer_id",
    "organizer_name",
    "created_at",
)


class PersistenciaError(Exception):
    pass


class NaoEncontrado(PersistenciaError):
    pass


class Conflito(PersistenciaError):
    pass


def reiniciar_clientes():
    global _recurso, _tabela_cache, _cliente, _sns
    _recurso = None
    _tabela_cache = None
    _cliente = None
    _sns = None


def _regiao():
    return os.getenv("AWS_REGION", "us-east-1")


def _nome_tabela():
    return os.getenv("DYNAMODB_TABLE", "jogafacil-dev-data")


def _tabela():
    global _recurso, _tabela_cache
    if _tabela_cache is None:
        _recurso = boto3.resource("dynamodb", region_name=_regiao())
        _tabela_cache = _recurso.Table(_nome_tabela())
    return _tabela_cache


def _cliente_dynamodb():
    global _cliente
    if _cliente is None:
        _cliente = boto3.client("dynamodb", region_name=_regiao())
    return _cliente


def _sns_client():
    global _sns
    if _sns is None:
        _sns = boto3.client("sns", region_name=_regiao())
    return _sns


def _agora():
    return datetime.now(timezone.utc).isoformat()


def _numero(valor):
    return Decimal(str(valor))


def _serializar(item):
    return {chave: _serializador.serialize(valor) for chave, valor in item.items()}


def _valores(valores):
    return {chave: _serializador.serialize(valor) for chave, valor in valores.items()}


def _put(item, condicao=None):
    entrada = {
        "Put": {
            "TableName": _nome_tabela(),
            "Item": _serializar(item),
        }
    }
    if condicao:
        entrada["Put"]["ConditionExpression"] = condicao
    return entrada


def _delete(chave, condicao=None):
    entrada = {
        "Delete": {
            "TableName": _nome_tabela(),
            "Key": _serializar(chave),
        }
    }
    if condicao:
        entrada["Delete"]["ConditionExpression"] = condicao
    return entrada


def _transacao(entradas):
    _cliente_dynamodb().transact_write_items(TransactItems=entradas)


def _motivos(erro):
    resposta = getattr(erro, "response", {}) or {}
    return resposta.get("CancellationReasons", []) or []


def _falhou(motivos, indice):
    if indice >= len(motivos):
        return False
    return motivos[indice].get("Code") == "ConditionalCheckFailed"


def _item_participante(match_id, usuario, agora):
    return {
        "PK": f"MATCH#{match_id}",
        "SK": f"PLAYER#{usuario['id']}",
        "gsi1pk": f"PLAYER#{usuario['id']}",
        "gsi1sk": f"MATCH#{match_id}",
        "user_id": usuario["id"],
        "name": usuario["name"],
        "email": usuario["email"],
        "joined_at": agora,
    }


def _chave_slot(item):
    return {
        "PK": f"COURT#{item['court_id']}",
        "SK": f"SLOT#{item['date']}#{item['start_time']}",
    }


def publico(item):
    resultado = {}
    for campo in CAMPOS_PARTIDA:
        valor = item.get(campo)
        if isinstance(valor, Decimal):
            valor = int(valor) if valor == int(valor) else float(valor)
        resultado[campo] = valor
    return resultado


def participante_publico(item):
    return {
        "user_id": item.get("user_id"),
        "name": item.get("name"),
        "email": item.get("email"),
        "joined_at": item.get("joined_at"),
    }


def criar_partida(dados, organizador, chave=None):
    match_id = f"match_{uuid4().hex[:8]}"
    agora = _agora()
    status = "FULL" if dados["max_players"] <= 1 else "OPEN"

    partida = {
        "PK": f"MATCH#{match_id}",
        "SK": "PROFILE",
        "gsi1pk": f"DATE#{dados['date']}",
        "gsi1sk": f"START#{dados['start_time']}#{match_id}",
        "id": match_id,
        "court_id": dados["court_id"],
        "court_name": dados["court_name"],
        "establishment_name": dados["establishment_name"],
        "title": dados["title"],
        "date": dados["date"],
        "start_time": dados["start_time"],
        "end_time": dados["end_time"],
        "max_players": int(dados["max_players"]),
        "price_per_player": _numero(dados["price_per_player"]),
        "participants_count": 1,
        "status": status,
        "organizer_id": organizador["id"],
        "organizer_name": organizador["name"],
        "organizer_email": organizador["email"],
        "created_at": agora,
    }
    if dados.get("court_owner_id"):
        partida["court_owner_id"] = dados["court_owner_id"]

    slot = {
        **_chave_slot(partida),
        "court_id": partida["court_id"],
        "date": partida["date"],
        "start_time": partida["start_time"],
        "end_time": partida["end_time"],
        "match_id": match_id,
        "created_at": agora,
    }

    participante = _item_participante(match_id, organizador, agora)
    entradas = [
        _put(slot, "attribute_not_exists(PK)"),
        _put(partida),
        _put(participante, "attribute_not_exists(PK)"),
    ]

    if chave:
        entradas.append(
            _put(
                {
                    "PK": f"IDEMP#{chave}",
                    "SK": "IDEMP",
                    "key": chave,
                    "match_id": match_id,
                    "created_at": agora,
                },
                "attribute_not_exists(PK)",
            )
        )

    try:
        _transacao(entradas)
    except ClientError as erro:
        motivos = _motivos(erro)
        if chave and _falhou(motivos, 3):
            existente = _buscar_idempotencia(chave)
            if existente is not None:
                partida_existente = buscar_partida(existente)
                if partida_existente is not None:
                    return partida_existente, True
        if _falhou(motivos, 0):
            raise Conflito(
                "Ja existe uma reserva nesse horario para esta quadra"
            ) from erro
        raise

    return partida, False


def _buscar_idempotencia(chave):
    resposta = _tabela().get_item(
        Key={"PK": f"IDEMP#{chave}", "SK": "IDEMP"}
    )
    item = resposta.get("Item")
    return item.get("match_id") if item else None


def buscar_partida(match_id):
    resposta = _tabela().get_item(
        Key={"PK": f"MATCH#{match_id}", "SK": "PROFILE"}
    )
    return resposta.get("Item")


def listar_participantes(match_id):
    resposta = _tabela().query(
        KeyConditionExpression="PK = :pk AND begins_with(SK, :prefixo)",
        ExpressionAttributeValues={
            ":pk": f"MATCH#{match_id}",
            ":prefixo": "PLAYER#",
        },
    )
    participantes = resposta.get("Items", [])
    return sorted(participantes, key=lambda item: item.get("joined_at", ""))


def detalhar_partida(match_id):
    item = buscar_partida(match_id)
    if item is None:
        raise NaoEncontrado("Partida nao encontrada")
    return item, listar_participantes(match_id)


def listar_partidas(date=None, court_id=None, open=None):
    itens = []
    inicio = None
    while True:
        if date:
            argumentos = {
                "IndexName": "GSI1",
                "KeyConditionExpression": "gsi1pk = :pk",
                "ExpressionAttributeValues": {":pk": f"DATE#{date}"},
            }
        else:
            argumentos = {
                "FilterExpression": (
                    "SK = :perfil AND begins_with(PK, :prefixo)"
                ),
                "ExpressionAttributeValues": {
                    ":perfil": "PROFILE",
                    ":prefixo": "MATCH#",
                },
            }
        if inicio:
            argumentos["ExclusiveStartKey"] = inicio

        if date:
            resposta = _tabela().query(**argumentos)
        else:
            resposta = _tabela().scan(**argumentos)

        itens.extend(resposta.get("Items", []))
        inicio = resposta.get("LastEvaluatedKey")
        if not inicio:
            break

    if court_id:
        itens = [item for item in itens if item.get("court_id") == court_id]

    if open is not None:
        itens = [
            item
            for item in itens
            if (item.get("status") == "OPEN") is open
        ]

    return sorted(
        itens,
        key=lambda item: (item.get("date", ""), item.get("start_time", "")),
    )


def listar_partidas_do_usuario(user_id):
    ids = []
    inicio = None
    while True:
        argumentos = {
            "IndexName": "GSI1",
            "KeyConditionExpression": (
                "gsi1pk = :pk AND begins_with(gsi1sk, :prefixo)"
            ),
            "ExpressionAttributeValues": {
                ":pk": f"PLAYER#{user_id}",
                ":prefixo": "MATCH#",
            },
        }
        if inicio:
            argumentos["ExclusiveStartKey"] = inicio

        resposta = _tabela().query(**argumentos)
        for participante in resposta.get("Items", []):
            match_id = participante.get("gsi1sk", "")[len("MATCH#"):]
            if match_id and match_id not in ids:
                ids.append(match_id)
        inicio = resposta.get("LastEvaluatedKey")
        if not inicio:
            break

    partidas = []
    for match_id in ids:
        item = buscar_partida(match_id)
        if item is not None:
            partidas.append(item)

    return sorted(
        partidas,
        key=lambda item: (item.get("date", ""), item.get("start_time", "")),
    )


def contar_partidas():
    total = 0
    inicio = None
    while True:
        argumentos = {
            "Select": "COUNT",
            "FilterExpression": (
                "SK = :perfil AND begins_with(PK, :prefixo)"
            ),
            "ExpressionAttributeValues": {
                ":perfil": "PROFILE",
                ":prefixo": "MATCH#",
            },
        }
        if inicio:
            argumentos["ExclusiveStartKey"] = inicio
        resposta = _tabela().scan(**argumentos)
        total += resposta.get("Count", 0)
        inicio = resposta.get("LastEvaluatedKey")
        if not inicio:
            return total


def entrar_partida(match_id, usuario):
    item = buscar_partida(match_id)
    if item is None:
        raise NaoEncontrado("Partida nao encontrada")
    if item.get("status") == "CANCELLED":
        raise Conflito("Partida cancelada")

    participante = _item_participante(match_id, usuario, _agora())
    entradas = [
        _put(participante, "attribute_not_exists(PK)"),
        {
            "Update": {
                "TableName": _nome_tabela(),
                "Key": _serializar(
                    {"PK": f"MATCH#{match_id}", "SK": "PROFILE"}
                ),
                "UpdateExpression": (
                    "SET participants_count = participants_count + :um"
                ),
                "ConditionExpression": (
                    "attribute_exists(PK) "
                    "AND participants_count < max_players "
                    "AND #status = :aberta"
                ),
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": _valores(
                    {":um": 1, ":aberta": "OPEN"}
                ),
            }
        },
    ]

    try:
        _transacao(entradas)
    except ClientError as erro:
        motivos = _motivos(erro)
        if _falhou(motivos, 0):
            raise Conflito("Voce ja esta na partida") from erro
        if _falhou(motivos, 1):
            if int(item.get("participants_count", 0)) >= int(
                item.get("max_players", 0)
            ):
                raise Conflito("Partida lotada") from erro
            raise Conflito("Partida nao esta aberta") from erro
        raise

    atualizado = buscar_partida(match_id)
    if atualizado["participants_count"] >= atualizado["max_players"]:
        _marcar_status(match_id, "FULL", "OPEN")
        atualizado = buscar_partida(match_id)
    return atualizado


def _marcar_status(match_id, novo, esperado):
    try:
        _tabela().update_item(
            Key={"PK": f"MATCH#{match_id}", "SK": "PROFILE"},
            UpdateExpression="SET #status = :novo",
            ConditionExpression="#status = :esperado",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":novo": novo, ":esperado": esperado},
        )
    except ClientError as erro:
        if erro.response.get("Error", {}).get("Code") != (
            "ConditionalCheckFailedException"
        ):
            raise


def sair_partida(match_id, user_id):
    item = buscar_partida(match_id)
    if item is None:
        raise NaoEncontrado("Partida nao encontrada")
    if item.get("status") == "CANCELLED":
        raise Conflito("Partida cancelada")

    entradas = [
        _delete(
            {"PK": f"MATCH#{match_id}", "SK": f"PLAYER#{user_id}"},
            "attribute_exists(PK)",
        ),
        {
            "Update": {
                "TableName": _nome_tabela(),
                "Key": _serializar(
                    {"PK": f"MATCH#{match_id}", "SK": "PROFILE"}
                ),
                "UpdateExpression": (
                    "SET participants_count = participants_count - :um"
                ),
                "ConditionExpression": (
                    "attribute_exists(PK) "
                    "AND participants_count > :zero "
                    "AND #status <> :cancelada"
                ),
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": _valores(
                    {":um": 1, ":zero": 0, ":cancelada": "CANCELLED"}
                ),
            }
        },
    ]

    try:
        _transacao(entradas)
    except ClientError as erro:
        motivos = _motivos(erro)
        if _falhou(motivos, 0):
            raise NaoEncontrado("Participante nao encontrado") from erro
        if _falhou(motivos, 1):
            raise Conflito("Partida cancelada") from erro
        raise

    atualizado = buscar_partida(match_id)
    if atualizado["status"] == "FULL":
        _marcar_status(match_id, "OPEN", "FULL")
        atualizado = buscar_partida(match_id)
    return atualizado


def cancelar_partida(match_id):
    item = buscar_partida(match_id)
    if item is None:
        raise NaoEncontrado("Partida nao encontrada")
    if item.get("status") == "CANCELLED":
        return item, False

    entradas = [
        {
            "Update": {
                "TableName": _nome_tabela(),
                "Key": _serializar(
                    {"PK": f"MATCH#{match_id}", "SK": "PROFILE"}
                ),
                "UpdateExpression": "SET #status = :cancelada",
                "ConditionExpression": (
                    "attribute_exists(PK) AND #status <> :cancelada"
                ),
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": _valores(
                    {":cancelada": "CANCELLED"}
                ),
            }
        },
        _delete(_chave_slot(item)),
    ]

    try:
        _transacao(entradas)
    except ClientError:
        atual = buscar_partida(match_id)
        if atual is not None and atual.get("status") == "CANCELLED":
            return atual, False
        raise

    return buscar_partida(match_id), True


def proximo_relogio(servico=None):
    servico = servico or os.getenv("SERVICE_NAME", "match-service")
    resposta = _tabela().update_item(
        Key={"PK": f"CLOCK#{servico}", "SK": "CLOCK"},
        UpdateExpression=(
            "SET logical_clock = if_not_exists(logical_clock, :zero) + :um"
        ),
        ExpressionAttributeValues={":zero": 0, ":um": 1},
        ReturnValues="ALL_NEW",
    )
    return int(resposta["Attributes"]["logical_clock"])


def publicar_evento(tipo, dados):
    servico = os.getenv("SERVICE_NAME", "match-service")
    evento_id = f"event_{uuid4().hex[:8]}"
    payload = {
        "event_id": evento_id,
        "type": tipo,
        "timestamp": _agora(),
        "logical_clock": proximo_relogio(servico),
        "service": servico,
        "data": dados,
    }

    item = {
        "PK": f"EVENT#{evento_id}",
        "SK": "EVENT",
        "event_id": evento_id,
        "type": tipo,
        "timestamp": payload["timestamp"],
        "logical_clock": payload["logical_clock"],
        "service": servico,
        "data": dados,
    }
    _tabela().put_item(Item=item)

    topico = os.getenv("SNS_TOPIC_ARN")
    if topico:
        try:
            _sns_client().publish(
                TopicArn=topico,
                Message=json.dumps(payload),
            )
        except Exception as erro:
            logger.warning("falha ao publicar evento no SNS: %s", erro)

    return payload
