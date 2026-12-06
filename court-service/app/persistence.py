import os
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key

DIAS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

_recurso = None


def obter_tabela():
    global _recurso
    if _recurso is None:
        _recurso = boto3.resource(
            "dynamodb",
            region_name=os.getenv("AWS_REGION", "us-east-1"),
        )
    return _recurso.Table(os.getenv("DYNAMODB_TABLE", "jogafacil-dev-data"))


def resetar_cliente():
    global _recurso
    _recurso = None


def _agora():
    return datetime.now(timezone.utc).isoformat()


def _limpar(item):
    dados = {
        chave: valor
        for chave, valor in item.items()
        if chave not in ("PK", "SK", "gsi1pk", "gsi1sk")
    }
    if "price_per_hour" in dados:
        dados["price_per_hour"] = float(dados["price_per_hour"])
    return dados


def _atualizar(pk, sk, dados):
    tabela = obter_tabela()
    atual = tabela.get_item(Key={"PK": pk, "SK": sk}).get("Item")
    if atual is None:
        return None

    campos = {
        campo: valor for campo, valor in dados.items() if valor is not None
    }
    if not campos:
        return _limpar(atual)

    nomes = {}
    valores = {}
    trechos = []
    for indice, (campo, valor) in enumerate(campos.items()):
        if isinstance(valor, float):
            valor = Decimal(str(valor))
        nomes[f"#c{indice}"] = campo
        valores[f":v{indice}"] = valor
        trechos.append(f"#c{indice} = :v{indice}")

    resposta = tabela.update_item(
        Key={"PK": pk, "SK": sk},
        UpdateExpression="SET " + ", ".join(trechos),
        ExpressionAttributeNames=nomes,
        ExpressionAttributeValues=valores,
        ReturnValues="ALL_NEW",
    )
    return _limpar(resposta["Attributes"])


def criar_estabelecimento(owner_id, name, address, description=""):
    est_id = f"est_{uuid4().hex[:8]}"
    item = {
        "PK": f"EST#{est_id}",
        "SK": "PROFILE",
        "gsi1pk": f"OWNER#{owner_id}",
        "gsi1sk": f"EST#{est_id}",
        "id": est_id,
        "owner_id": owner_id,
        "name": name.strip(),
        "address": address.strip(),
        "description": (description or "").strip(),
        "created_at": _agora(),
    }
    obter_tabela().put_item(Item=item)
    return _limpar(item)


def listar_estabelecimentos():
    resposta = obter_tabela().scan(
        FilterExpression="begins_with(PK, :prefix) AND SK = :sk",
        ExpressionAttributeValues={":prefix": "EST#", ":sk": "PROFILE"},
    )
    itens = [_limpar(item) for item in resposta.get("Items", [])]
    return sorted(itens, key=lambda item: item["created_at"])


def listar_estabelecimentos_do_dono(owner_id):
    resposta = obter_tabela().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("gsi1pk").eq(f"OWNER#{owner_id}")
        & Key("gsi1sk").begins_with("EST#"),
    )
    itens = [_limpar(item) for item in resposta.get("Items", [])]
    return sorted(itens, key=lambda item: item["created_at"])


def buscar_estabelecimento(est_id):
    resposta = obter_tabela().get_item(
        Key={"PK": f"EST#{est_id}", "SK": "PROFILE"}
    )
    item = resposta.get("Item")
    return _limpar(item) if item is not None else None


def atualizar_estabelecimento(est_id, dados):
    return _atualizar(f"EST#{est_id}", "PROFILE", dados)


def remover_estabelecimento(est_id):
    obter_tabela().delete_item(
        Key={"PK": f"EST#{est_id}", "SK": "PROFILE"}
    )


def criar_quadra(estabelecimento, name, sport, price_per_hour):
    court_id = f"court_{uuid4().hex[:8]}"
    item = {
        "PK": f"COURT#{court_id}",
        "SK": "PROFILE",
        "gsi1pk": f"EST#{estabelecimento['id']}",
        "gsi1sk": f"COURT#{court_id}",
        "id": court_id,
        "establishment_id": estabelecimento["id"],
        "owner_id": estabelecimento["owner_id"],
        "establishment_name": estabelecimento["name"],
        "address": estabelecimento["address"],
        "name": name.strip(),
        "sport": sport.strip().lower(),
        "price_per_hour": Decimal(str(price_per_hour)),
        "created_at": _agora(),
    }
    obter_tabela().put_item(Item=item)
    return _limpar(item)


def listar_quadras(establishment_id=None, sport=None):
    if establishment_id:
        resposta = obter_tabela().query(
            IndexName="GSI1",
            KeyConditionExpression=Key("gsi1pk").eq(
                f"EST#{establishment_id}"
            ),
        )
        itens = [_limpar(item) for item in resposta.get("Items", [])]
    else:
        resposta = obter_tabela().scan(
            FilterExpression="begins_with(PK, :prefix) AND SK = :sk",
            ExpressionAttributeValues={":prefix": "COURT#", ":sk": "PROFILE"},
        )
        itens = [_limpar(item) for item in resposta.get("Items", [])]

    if sport:
        esporte = sport.strip().lower()
        itens = [item for item in itens if item["sport"] == esporte]

    return sorted(itens, key=lambda item: item["created_at"])


def buscar_quadra(court_id):
    resposta = obter_tabela().get_item(
        Key={"PK": f"COURT#{court_id}", "SK": "PROFILE"}
    )
    item = resposta.get("Item")
    return _limpar(item) if item is not None else None


def atualizar_quadra(court_id, dados):
    return _atualizar(f"COURT#{court_id}", "PROFILE", dados)


def remover_quadra(court_id):
    obter_tabela().delete_item(
        Key={"PK": f"COURT#{court_id}", "SK": "PROFILE"}
    )


def salvar_grade(court_id, weekly):
    obter_tabela().put_item(
        Item={
            "PK": f"COURT#{court_id}",
            "SK": "SCHEDULE",
            "court_id": court_id,
            "weekly": weekly,
        }
    )
    return buscar_grade(court_id)


def buscar_grade(court_id):
    resposta = obter_tabela().get_item(
        Key={"PK": f"COURT#{court_id}", "SK": "SCHEDULE"}
    )
    item = resposta.get("Item")
    if item is None:
        return None

    semanal = item.get("weekly", {})
    weekly = {}
    for dia in DIAS:
        valor = semanal.get(dia)
        if valor is None:
            weekly[dia] = None
        else:
            weekly[dia] = {
                "open": valor["open"],
                "close": valor["close"],
                "slot_minutes": int(valor["slot_minutes"]),
            }

    return {"court_id": court_id, "weekly": weekly}


def remover_grade(court_id):
    obter_tabela().delete_item(
        Key={"PK": f"COURT#{court_id}", "SK": "SCHEDULE"}
    )


def buscar_slot(court_id, date, start):
    resposta = obter_tabela().get_item(
        Key={"PK": f"COURT#{court_id}", "SK": f"SLOT#{date}#{start}"}
    )
    return resposta.get("Item")


def listar_slots_futuros(court_id):
    hoje = datetime.now(timezone.utc).date().isoformat()
    tabela = obter_tabela()
    parametros = {
        "KeyConditionExpression": Key("PK").eq(f"COURT#{court_id}")
        & Key("SK").gte(f"SLOT#{hoje}"),
    }
    itens = []
    while True:
        resposta = tabela.query(**parametros)
        itens.extend(resposta.get("Items", []))
        if "LastEvaluatedKey" not in resposta:
            break
        parametros["ExclusiveStartKey"] = resposta["LastEvaluatedKey"]
    return itens
