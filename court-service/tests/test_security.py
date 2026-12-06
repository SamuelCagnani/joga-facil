import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.security import (
    TokenInvalido,
    carregar_segredo,
    validar_token,
    versao_valida,
)

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"


def _token(role="OWNER", segredo=SEGREDO):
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
    assert dados["role"] == "OWNER"


def test_validar_token_com_segredo_errado():
    with pytest.raises(TokenInvalido):
        validar_token(
            _token(),
            "outro-segredo-de-teste-com-mais-de-32-bytes",
        )


def test_carregar_segredo_do_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SEGREDO)

    assert carregar_segredo() == SEGREDO


def test_versao_valida_rejeita_token_antigo():
    from app import persistence

    persistence.obter_tabela().put_item(
        Item={
            "PK": "USER#user_1",
            "SK": "PROFILE",
            "token_version": 1,
        }
    )

    assert versao_valida({"sub": "user_1", "ver": 0}) is False
    assert versao_valida({"sub": "user_1", "ver": 1}) is True


def test_versao_valida_permite_usuario_ausente():
    assert versao_valida({"sub": "user_x", "ver": 0}) is True
