import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import (
    EmailJaExiste,
    atualizar_papel,
    buscar_por_email,
    buscar_por_id,
    criar_usuario,
    inicializar_banco,
    listar_usuarios,
)


@pytest.fixture
def banco(tmp_path):
    caminho = tmp_path / "users.db"
    inicializar_banco(caminho)
    return caminho


def test_criar_e_buscar_usuario(banco):
    usuario = criar_usuario(
        banco,
        "ana@teste.com",
        "Ana",
        "hash-da-senha",
        "PLAYER",
    )

    assert usuario["id"].startswith("user_")
    assert usuario["email"] == "ana@teste.com"
    assert buscar_por_email(banco, "ana@teste.com")["id"] == usuario["id"]
    assert buscar_por_id(banco, usuario["id"])["name"] == "Ana"


def test_email_duplicado_levanta_erro(banco):
    criar_usuario(banco, "ana@teste.com", "Ana", "hash", "PLAYER")

    with pytest.raises(EmailJaExiste):
        criar_usuario(banco, "ana@teste.com", "Outra", "hash", "PLAYER")


def test_listar_usuarios(banco):
    criar_usuario(banco, "ana@teste.com", "Ana", "hash", "PLAYER")
    criar_usuario(banco, "bia@teste.com", "Bia", "hash", "ORGANIZER")

    usuarios = listar_usuarios(banco)

    assert len(usuarios) == 2
    assert {usuario["email"] for usuario in usuarios} == {
        "ana@teste.com",
        "bia@teste.com",
    }


def test_atualizar_papel(banco):
    usuario = criar_usuario(
        banco,
        "ana@teste.com",
        "Ana",
        "hash",
        "PLAYER",
    )

    atualizado = atualizar_papel(banco, usuario["id"], "ADMIN")

    assert atualizado["role"] == "ADMIN"
    assert buscar_por_email(banco, "ana@teste.com")["role"] == "ADMIN"


def test_buscar_usuario_inexistente_retorna_none(banco):
    assert buscar_por_email(banco, "ninguem@teste.com") is None
    assert buscar_por_id(banco, "user_inexistente") is None
