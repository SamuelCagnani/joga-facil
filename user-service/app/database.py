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
    return {
        chave: valor
        for chave, valor in item.items()
        if chave not in ("PK", "SK", "gsi1pk", "gsi1sk")
    }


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
            UpdateExpression="SET #role = :role",
            ExpressionAttributeNames={"#role": "role"},
            ExpressionAttributeValues={":role": role},
            ConditionExpression="attribute_exists(PK)",
            ReturnValues="ALL_NEW",
        )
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
