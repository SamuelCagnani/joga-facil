import pytest
from app.database import (
    EmailJaExiste,
    atualizar_papel,
    atualizar_perfil,
    buscar_por_email,
    buscar_por_id,
    contar_usuarios,
    criar_usuario,
    listar_usuarios,
)


def test_criar_e_buscar_usuario():
    usuario = criar_usuario(
        "ana@teste.com",
        "Ana",
        "hash-da-senha",
        "PLAYER",
    )

    assert usuario["id"].startswith("user_")
    assert usuario["email"] == "ana@teste.com"
    assert usuario["token_version"] == 0
    assert buscar_por_email("ana@teste.com")["id"] == usuario["id"]
    assert buscar_por_email("ANA@TESTE.COM")["id"] == usuario["id"]
    assert buscar_por_id(usuario["id"])["name"] == "Ana"
    assert buscar_por_id(usuario["id"])["token_version"] == 0


def test_criar_usuario_com_id_fixo():
    usuario = criar_usuario(
        "admin@teste.com",
        "Admin",
        "hash",
        "ADMIN",
        user_id="user_admin",
    )

    assert usuario["id"] == "user_admin"
    assert buscar_por_id("user_admin")["email"] == "admin@teste.com"


def test_email_duplicado_levanta_erro():
    criar_usuario("ana@teste.com", "Ana", "hash", "PLAYER")

    with pytest.raises(EmailJaExiste):
        criar_usuario("ana@teste.com", "Outra", "hash", "PLAYER")


def test_listar_usuarios():
    criar_usuario("ana@teste.com", "Ana", "hash", "PLAYER")
    criar_usuario("bia@teste.com", "Bia", "hash", "ORGANIZER")

    usuarios = listar_usuarios()

    assert len(usuarios) == 2
    assert {usuario["email"] for usuario in usuarios} == {
        "ana@teste.com",
        "bia@teste.com",
    }


def test_atualizar_papel():
    usuario = criar_usuario(
        "ana@teste.com",
        "Ana",
        "hash",
        "PLAYER",
    )

    atualizado = atualizar_papel(usuario["id"], "ADMIN")

    assert atualizado["role"] == "ADMIN"
    assert buscar_por_email("ana@teste.com")["role"] == "ADMIN"


def test_atualizar_papel_incrementa_token_version():
    usuario = criar_usuario(
        "ana@teste.com",
        "Ana",
        "hash",
        "PLAYER",
    )

    atualizado = atualizar_papel(usuario["id"], "ORGANIZER")

    assert atualizado["role"] == "ORGANIZER"
    assert atualizado["token_version"] == 1
    assert buscar_por_id(usuario["id"])["token_version"] == 1


def test_atualizar_papel_de_usuario_inexistente_retorna_none():
    assert atualizar_papel("user_inexistente", "ADMIN") is None


def test_atualizar_perfil_nome():
    usuario = criar_usuario(
        "ana@teste.com",
        "Ana",
        "hash",
        "PLAYER",
    )

    atualizado = atualizar_perfil(usuario["id"], name="Ana Maria")

    assert atualizado["name"] == "Ana Maria"
    assert atualizado["token_version"] == 0
    assert buscar_por_id(usuario["id"])["name"] == "Ana Maria"


def test_atualizar_perfil_senha_incrementa_token_version():
    usuario = criar_usuario(
        "ana@teste.com",
        "Ana",
        "hash",
        "PLAYER",
    )

    atualizado = atualizar_perfil(usuario["id"], password_hash="novo-hash")

    assert atualizado["password_hash"] == "novo-hash"
    assert atualizado["token_version"] == 1
    assert buscar_por_id(usuario["id"])["token_version"] == 1


def test_atualizar_perfil_de_usuario_inexistente_retorna_none():
    assert atualizar_perfil("user_inexistente", name="Ana") is None


def test_buscar_usuario_inexistente_retorna_none():
    assert buscar_por_email("ninguem@teste.com") is None
    assert buscar_por_id("user_inexistente") is None


def test_contar_usuarios():
    assert contar_usuarios() == 0

    criar_usuario("ana@teste.com", "Ana", "hash", "PLAYER")

    assert contar_usuarios() == 1
