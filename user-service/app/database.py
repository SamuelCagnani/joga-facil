import os
from datetime import datetime, timezone
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError


class EmailJaExiste(Exception):
    pass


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


def _normalizar_email(email):
    return email.strip().lower()


def _limpar(item):
    dados = {
        chave: valor
        for chave, valor in item.items()
        if chave not in ("PK", "SK", "gsi1pk", "gsi1sk")
    }
    if "token_version" in dados:
        dados["token_version"] = int(dados["token_version"])
    return dados


def criar_usuario(email, name, password_hash, role, user_id=None):
    email = _normalizar_email(email)
    if buscar_por_email(email) is not None:
        raise EmailJaExiste("email ja cadastrado")

    user_id = user_id or f"user_{uuid4().hex[:8]}"
    usuario = {
        "id": user_id,
        "email": email,
        "name": name.strip(),
        "password_hash": password_hash,
        "role": role,
        "token_version": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    item = {
        "PK": f"USER#{user_id}",
        "SK": "PROFILE",
        "gsi1pk": f"EMAIL#{email}",
        "gsi1sk": f"USER#{user_id}",
        **usuario,
    }

    try:
        obter_tabela().put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(PK)",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise EmailJaExiste("email ja cadastrado") from erro
        raise

    return usuario


def buscar_por_email(email):
    resposta = obter_tabela().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("gsi1pk").eq(
            f"EMAIL#{_normalizar_email(email)}"
        ),
        Limit=1,
    )
    itens = resposta.get("Items", [])
    return _limpar(itens[0]) if itens else None


def buscar_por_id(user_id):
    resposta = obter_tabela().get_item(
        Key={"PK": f"USER#{user_id}", "SK": "PROFILE"}
    )
    item = resposta.get("Item")
    return _limpar(item) if item is not None else None


def listar_usuarios():
    resposta = obter_tabela().scan(
        FilterExpression="begins_with(PK, :prefix) AND SK = :sk",
        ExpressionAttributeValues={":prefix": "USER#", ":sk": "PROFILE"},
    )
    usuarios = [_limpar(item) for item in resposta.get("Items", [])]
    return sorted(
        usuarios,
        key=lambda usuario: (usuario["created_at"], usuario["email"]),
    )


def atualizar_papel(user_id, role):
    try:
        resposta = obter_tabela().update_item(
            Key={"PK": f"USER#{user_id}", "SK": "PROFILE"},
            UpdateExpression="SET #role = :role ADD token_version :um",
            ExpressionAttributeNames={"#role": "role"},
            ExpressionAttributeValues={":role": role, ":um": 1},
            ConditionExpression="attribute_exists(PK)",
            ReturnValues="ALL_NEW",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise

    return _limpar(resposta["Attributes"])


def atualizar_perfil(user_id, name=None, password_hash=None):
    partes = []
    nomes = {}
    valores = {}

    if name is not None:
        partes.append("#name = :name")
        nomes["#name"] = "name"
        valores[":name"] = name.strip()

    if password_hash is not None:
        partes.append("password_hash = :password_hash")
        valores[":password_hash"] = password_hash

    if not partes:
        return buscar_por_id(user_id)

    expressao = "SET " + ", ".join(partes)
    if password_hash is not None:
        expressao += " ADD token_version :um"
        valores[":um"] = 1

    argumentos = {
        "Key": {"PK": f"USER#{user_id}", "SK": "PROFILE"},
        "UpdateExpression": expressao,
        "ExpressionAttributeValues": valores,
        "ConditionExpression": "attribute_exists(PK)",
        "ReturnValues": "ALL_NEW",
    }
    if nomes:
        argumentos["ExpressionAttributeNames"] = nomes

    try:
        resposta = obter_tabela().update_item(**argumentos)
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise

    return _limpar(resposta["Attributes"])


def contar_usuarios():
    resposta = obter_tabela().scan(
        Select="COUNT",
        FilterExpression="begins_with(PK, :prefix) AND SK = :sk",
        ExpressionAttributeValues={":prefix": "USER#", ":sk": "PROFILE"},
    )
    return resposta["Count"]


def buscar_vinculo_google(provider_subject):
    resposta = obter_tabela().get_item(
        Key={
            "PK": f"OAUTH#google#{provider_subject}",
            "SK": "PROFILE",
        }
    )
    item = resposta.get("Item")
    return _limpar(item) if item is not None else None


def criar_usuario_oauth(email, name, role, provider_subject):
    email = _normalizar_email(email)
    if buscar_por_email(email) is not None:
        raise EmailJaExiste("email ja cadastrado")

    user_id = f"user_{uuid4().hex[:8]}"
    criado_em = datetime.now(timezone.utc).isoformat()
    usuario = {
        "id": user_id,
        "email": email,
        "name": name.strip(),
        "role": role,
        "provider": "google",
        "provider_subject": provider_subject,
        "token_version": 0,
        "created_at": criado_em,
    }
    item = {
        "PK": f"USER#{user_id}",
        "SK": "PROFILE",
        "gsi1pk": f"EMAIL#{email}",
        "gsi1sk": f"USER#{user_id}",
        **usuario,
    }
    vinculo = {
        "PK": f"OAUTH#google#{provider_subject}",
        "SK": "PROFILE",
        "user_id": user_id,
        "email": email,
        "created_at": criado_em,
    }

    tabela = obter_tabela()
    tabela.meta.client.transact_write_items(
        TransactItems=[
            {
                "Put": {
                    "TableName": tabela.name,
                    "Item": item,
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Put": {
                    "TableName": tabela.name,
                    "Item": vinculo,
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
        ]
    )

    return _limpar(item)
