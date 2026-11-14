import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.security import (
    TokenInvalido,
    carregar_segredo,
    carregar_token_interno,
    token_interno_valido,
    validar_token,
)

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"


def _token(role="ORGANIZER", segredo=SEGREDO):
    agora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "user_1",
            "email": "ana@teste.com",
            "role": role,
            "iat": agora,
            "exp": agora + timedelta(seconds=60),
            "jti": "abc",
            "iss": "jogafacil",
            "aud": "jogafacil-api",
        },
        segredo,
        algorithm="HS256",
    )


def test_validar_token_valido():
    dados = validar_token(_token(), SEGREDO)

    assert dados["sub"] == "user_1"
    assert dados["role"] == "ORGANIZER"


def test_validar_token_com_segredo_errado():
    with pytest.raises(TokenInvalido):
        validar_token(
            _token(),
            "outro-segredo-de-teste-com-mais-de-32-bytes",
        )


def test_carregar_segredo_do_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SEGREDO)

    assert carregar_segredo() == SEGREDO


def test_carregar_token_interno_do_env(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "token-interno")

    assert carregar_token_interno() == "token-interno"


def test_token_interno_valido():
    assert token_interno_valido("abc", "abc") is True
    assert token_interno_valido("abc", "outro") is False
    assert token_interno_valido(None, "abc") is False
    assert token_interno_valido("abc", "") is False
