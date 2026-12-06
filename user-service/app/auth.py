from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import jwt

EMISSOR = "jogafacil"
PUBLICO = "jogafacil-api"
ALGORITMO = "HS256"
EXPIRACAO_SEGUNDOS = 3600
PAPEIS = {"PLAYER", "ORGANIZER", "OWNER", "ADMIN"}


class TokenInvalido(Exception):
    pass


def hash_senha(senha):
    dados = senha.encode("utf-8")
    if len(dados) > 72:
        raise ValueError("senha deve ter no maximo 72 bytes")
    return bcrypt.hashpw(dados, bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha, senha_hash):
    try:
        return bcrypt.checkpw(
            senha.encode("utf-8"),
            senha_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def criar_token(usuario, segredo, expira_em=EXPIRACAO_SEGUNDOS):
    agora = datetime.now(timezone.utc)
    dados = {
        "sub": usuario["id"],
        "email": usuario["email"],
        "name": usuario.get("name", ""),
        "role": usuario["role"],
        "ver": int(usuario.get("token_version", 0)),
        "iat": agora,
        "exp": agora + timedelta(seconds=expira_em),
        "jti": uuid4().hex,
        "iss": EMISSOR,
        "aud": PUBLICO,
    }
    return jwt.encode(dados, segredo, algorithm=ALGORITMO)


def validar_token(token, segredo):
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
