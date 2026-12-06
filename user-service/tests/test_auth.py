import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import (
    TokenInvalido,
    criar_token,
    hash_senha,
    validar_token,
    verificar_senha,
)


def test_hash_e_verificacao_de_senha():
    senha_hash = hash_senha("senha1234")

    assert senha_hash != "senha1234"
    assert verificar_senha("senha1234", senha_hash) is True
    assert verificar_senha("errada", senha_hash) is False


def test_senha_muito_longa_e_rejeitada():
    with pytest.raises(ValueError):
        hash_senha("a" * 73)


def test_criar_e_validar_token():
    usuario = {
        "id": "user_1",
        "email": "ana@teste.com",
        "role": "PLAYER",
    }

    token = criar_token(usuario, "segredo-de-teste-com-mais-de-32-bytes", expira_em=60)
    dados = validar_token(token, "segredo-de-teste-com-mais-de-32-bytes")

    assert dados["sub"] == "user_1"
    assert dados["email"] == "ana@teste.com"
    assert dados["role"] == "PLAYER"
    assert dados["iss"] == "jogafacil"
    assert dados["aud"] == "jogafacil-api"


def test_token_inclui_versao_atual():
    usuario = {
        "id": "user_1",
        "email": "ana@teste.com",
        "role": "PLAYER",
        "token_version": 3,
    }

    token = criar_token(usuario, "segredo-de-teste-com-mais-de-32-bytes", expira_em=60)
    dados = validar_token(token, "segredo-de-teste-com-mais-de-32-bytes")

    assert dados["ver"] == 3


def test_token_sem_versao_usa_zero():
    usuario = {"id": "user_1", "email": "ana@teste.com", "role": "PLAYER"}

    token = criar_token(usuario, "segredo-de-teste-com-mais-de-32-bytes", expira_em=60)
    dados = validar_token(token, "segredo-de-teste-com-mais-de-32-bytes")

    assert dados["ver"] == 0


def test_token_com_segredo_errado_e_invalido():
    usuario = {"id": "user_1", "email": "ana@teste.com", "role": "PLAYER"}
    token = criar_token(usuario, "segredo-de-teste-com-mais-de-32-bytes", expira_em=60)

    with pytest.raises(TokenInvalido):
        validar_token(token, "outro-segredo-de-teste-com-mais-de-32-bytes")


def test_token_expirado_e_invalido():
    usuario = {"id": "user_1", "email": "ana@teste.com", "role": "PLAYER"}
    token = criar_token(usuario, "segredo-de-teste-com-mais-de-32-bytes", expira_em=-1)

    with pytest.raises(TokenInvalido):
        validar_token(token, "segredo-de-teste-com-mais-de-32-bytes")
