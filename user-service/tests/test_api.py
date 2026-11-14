import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import criar_app

ADMIN_EMAIL = "admin@teste.com"
ADMIN_SENHA = "admin1234"


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", ADMIN_SENHA)

    app = criar_app(
        db_path=tmp_path / "users.db",
        jwt_secret="segredo-de-teste-com-mais-de-32-bytes",
    )
    with TestClient(app) as test_client:
        yield test_client


def _registrar(cliente, email="ana@teste.com", senha="senha1234"):
    return cliente.post(
        "/auth/register",
        json={"email": email, "name": "Ana", "password": senha},
    )


def _login(cliente, email, senha):
    return cliente.post(
        "/auth/login",
        json={"email": email, "password": senha},
    )


def test_registro_e_login(cliente):
    registro = _registrar(cliente)

    assert registro.status_code == 201
    dados = registro.json()
    assert dados["user"]["role"] == "PLAYER"
    assert "password" not in dados["user"]
    assert "password_hash" not in dados["user"]

    token = dados["token"]
    meu_usuario = cliente.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert meu_usuario.status_code == 200
    assert meu_usuario.json()["email"] == "ana@teste.com"

    login = _login(cliente, "ana@teste.com", "senha1234")

    assert login.status_code == 200
    assert login.json()["token"]


def test_login_com_senha_errada_retorna_401(cliente):
    _registrar(cliente)

    resposta = _login(cliente, "ana@teste.com", "errada")

    assert resposta.status_code == 401


def test_me_sem_token_retorna_401(cliente):
    resposta = cliente.get("/auth/me")

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_listar_usuarios_exige_admin(cliente):
    registro = _registrar(cliente)
    token = registro.json()["token"]

    resposta = cliente.get(
        "/users",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 403


def test_admin_lista_e_atualiza_papel(cliente):
    registro = _registrar(cliente)
    usuario_id = registro.json()["user"]["id"]

    login = _login(cliente, ADMIN_EMAIL, ADMIN_SENHA)
    token_admin = login.json()["token"]
    headers = {"Authorization": f"Bearer {token_admin}"}

    listagem = cliente.get("/users", headers=headers)

    assert listagem.status_code == 200
    assert len(listagem.json()) == 2

    alteracao = cliente.patch(
        f"/users/{usuario_id}/role",
        json={"role": "ORGANIZER"},
        headers=headers,
    )

    assert alteracao.status_code == 200
    assert alteracao.json()["role"] == "ORGANIZER"


def test_registro_com_senha_curta_retorna_400(cliente):
    resposta = _registrar(cliente, senha="123")

    assert resposta.status_code == 400


def test_registro_com_email_duplicado_retorna_409(cliente):
    _registrar(cliente)

    resposta = _registrar(cliente)

    assert resposta.status_code == 409
