import hmac
import os
from pathlib import Path

import jwt

EMISSOR = "jogafacil"
PUBLICO = "jogafacil-api"
ALGORITMO = "HS256"


class TokenInvalido(Exception):
    pass


def _ler_segredo_arquivo(nome):
    caminho = Path(f"/run/secrets/{nome}")
    if caminho.exists():
        return caminho.read_text(encoding="utf-8").strip()
    return ""


def carregar_segredo():
    return os.getenv("JWT_SECRET") or _ler_segredo_arquivo("jwt_secret")


def carregar_token_interno():
    return os.getenv("INTERNAL_TOKEN") or _ler_segredo_arquivo(
        "internal_token"
    )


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


def token_interno_valido(recebido, esperado):
    if not recebido or not esperado:
        return False
    return hmac.compare_digest(recebido, esperado)
