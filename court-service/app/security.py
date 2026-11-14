import os
from pathlib import Path

import jwt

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
