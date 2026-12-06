import base64
import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import quote, urlencode

import requests
from botocore.exceptions import ClientError
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app import database

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
STATE_COOKIE = "oauth_state"
STATE_TTL = 600
CODE_TTL = 120
PAPEIS_OAUTH = ("PLAYER", "OWNER")


class OAuthError(Exception):
    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo


def _client_id():
    return os.getenv("GOOGLE_CLIENT_ID", "")


def _client_secret():
    return os.getenv("GOOGLE_CLIENT_SECRET", "")


def _redirect_uri():
    return os.getenv(
        "OAUTH_REDIRECT_URI",
        "https://joga-facil.app.br/api/auth/google/callback",
    )


def _frontend_url():
    return os.getenv(
        "FRONTEND_URL",
        "https://joga-facil.app.br",
    ).rstrip("/")


def configurado():
    return bool(_client_id() and _client_secret() and _redirect_uri())


def cookie_secure():
    return os.getenv("OAUTH_COOKIE_SECURE", "true").lower() != "false"


def _agora():
    return int(time.time())


def _tabela():
    return database.obter_tabela()


def _salvar_state(state, role, verifier, nonce):
    _tabela().put_item(
        Item={
            "PK": f"OAUTH_STATE#{state}",
            "SK": "STATE",
            "role": role,
            "code_verifier": verifier,
            "nonce": nonce,
            "expires_at": _agora() + STATE_TTL,
        }
    )


def _consumir_state(state):
    try:
        resposta = _tabela().delete_item(
            Key={"PK": f"OAUTH_STATE#{state}", "SK": "STATE"},
            ConditionExpression="attribute_exists(PK)",
            ReturnValues="ALL_OLD",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise

    item = resposta.get("Attributes")
    if not item or int(item.get("expires_at", 0)) < _agora():
        return None
    return item


def _salvar_codigo(user_id):
    codigo = secrets.token_urlsafe(32)
    _tabela().put_item(
        Item={
            "PK": f"OAUTH_CODE#{codigo}",
            "SK": "CODE",
            "user_id": user_id,
            "expires_at": _agora() + CODE_TTL,
        }
    )
    return codigo


def iniciar_google(role):
    role = (role or "PLAYER").upper()
    if role not in PAPEIS_OAUTH:
        raise ValueError("papel invalido")

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    nonce = secrets.token_urlsafe(24)
    challenge = (
        base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("utf-8")).digest()
        )
        .decode("utf-8")
        .rstrip("=")
    )

    _salvar_state(state, role, verifier, nonce)

    parametros = {
        "client_id": _client_id(),
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(parametros)}", state


def _trocar_codigo(code, verifier, nonce):
    try:
        resposta = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": _client_id(),
                "client_secret": _client_secret(),
                "code": code,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
                "redirect_uri": _redirect_uri(),
            },
            timeout=10,
        )
        resposta.raise_for_status()
        dados = resposta.json()
        token = dados.get("id_token")
        if not token:
            raise OAuthError("invalid_token")

        claims = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            _client_id(),
            clock_skew_in_seconds=10,
        )
    except OAuthError:
        raise
    except (ValueError, GoogleAuthError, requests.RequestException) as erro:
        raise OAuthError("google_error") from erro

    if nonce and claims.get("nonce") != nonce:
        raise OAuthError("invalid_token")
    if not claims.get("email_verified"):
        raise OAuthError("email_not_verified")
    return claims


def _resolver_usuario(claims, role):
    sub = claims.get("sub")
    email = (claims.get("email") or "").strip().lower()
    if not sub or not email:
        return None, "invalid_token"

    vinculo = database.buscar_vinculo_google(sub)
    if vinculo is not None:
        usuario = database.buscar_por_id(vinculo.get("user_id"))
        if usuario is None:
            return None, "server_error"
        if role == "OWNER" and usuario["role"] not in ("OWNER", "ADMIN"):
            return None, "role_mismatch"
        return usuario, None

    usuario = database.buscar_por_email(email)
    if usuario is not None:
        if (
            usuario.get("provider") == "google"
            and usuario.get("provider_subject") == sub
        ):
            return usuario, None
        return None, "email_exists"

    try:
        usuario = database.criar_usuario_oauth(
            email,
            claims.get("name") or email,
            role,
            sub,
        )
    except database.EmailJaExiste:
        return None, "email_exists"

    return usuario, None


def processar_callback(code, state, cookie_state):
    if not configurado():
        return {"error": "not_configured"}
    if not code or not state or not cookie_state:
        return {"error": "invalid_state"}
    if not hmac.compare_digest(state, cookie_state):
        return {"error": "invalid_state"}

    estado = _consumir_state(state)
    if estado is None:
        return {"error": "invalid_state"}

    role = estado.get("role", "PLAYER")
    try:
        claims = _trocar_codigo(
            code,
            estado.get("code_verifier"),
            estado.get("nonce"),
        )
    except OAuthError as erro:
        return {"error": erro.codigo}

    usuario, erro = _resolver_usuario(claims, role)
    if erro or usuario is None:
        return {"error": erro or "server_error"}

    return {"code": _salvar_codigo(usuario["id"])}


def trocar_codigo_oauth(codigo):
    try:
        resposta = _tabela().delete_item(
            Key={"PK": f"OAUTH_CODE#{codigo}", "SK": "CODE"},
            ConditionExpression="attribute_exists(PK)",
            ReturnValues="ALL_OLD",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise

    item = resposta.get("Attributes")
    if not item or int(item.get("expires_at", 0)) < _agora():
        return None

    return database.buscar_por_id(item.get("user_id"))


def url_sucesso(codigo):
    return f"{_frontend_url()}/oauth/callback?code={quote(codigo)}"


def url_erro(codigo):
    return f"{_frontend_url()}/oauth/callback?error={quote(codigo)}"
