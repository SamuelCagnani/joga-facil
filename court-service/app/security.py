import os
from pathlib import Path

import jwt
from app.persistence import obter_tabela

EMISSOR = "jogafacil"
PUBLICO = "jogafacil-api"
ALGORITMO = "HS256"


class TokenInvalido(Exception):
    pass


def carregar_segredo():
    segredo = os.getenv("JWT_SECRET")
    if segredo:
        return segredo

    caminho = Path("/run/secrets/jwt_secret")
    if caminho.exists():
        return caminho.read_text(encoding="utf-8").strip()

    return ""


def validar_token(token, segredo):
    if not segredo:
        raise TokenInvalido("segredo ausente")

    try:
        return jwt.decode(
            token,
            segredo,
            algorithms=[ALGORITMO],
            audience=PUBLICO,
            issuer=EMISSOR,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as erro:
        raise TokenInvalido("token invalido") from erro


def versao_valida(usuario):
    try:
        item = obter_tabela().get_item(
            Key={
                "PK": f"USER#{usuario['sub']}",
                "SK": "PROFILE",
            }
        ).get("Item")
    except Exception:
        return True

    if item is None:
        return True

    return int(item.get("token_version", 0)) == int(usuario.get("ver", 0))
