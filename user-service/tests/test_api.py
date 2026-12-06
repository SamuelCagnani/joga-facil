import pytest
from app.main import criar_app
from fastapi.testclient import TestClient

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"
ADMIN_EMAIL = "admin@jogafacil.com"
ADMIN_SENHA = "admin1234"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", ADMIN_SENHA)

    app = criar_app(jwt_secret=SEGREDO)
    with TestClient(app) as test_client:
        yield test_client


def _registrar(cliente, email="ana@teste.com", senha="senha1234", role=None):
    corpo = {"email": email, "name": "Ana", "password": senha}
    if role is not None:
        corpo["role"] = role
    return cliente.post("/auth/register", json=corpo)


def _login(cliente, email, senha):
    return cliente.post(
        "/auth/login",
        json={"email": email, "password": senha},
    )


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_registro_e_login(cliente):
    registro = _registrar(cliente)

    assert registro.status_code == 201
    dados = registro.json()
    assert dados["user"]["role"] == "PLAYER"
    assert "password" not in dados["user"]
    assert "password_hash" not in dados["user"]

    meu_usuario = cliente.get(
        "/auth/me",
        headers=_headers(dados["token"]),
    )

    assert meu_usuario.status_code == 200
    assert meu_usuario.json()["email"] == "ana@teste.com"

    login = _login(cliente, "ana@teste.com", "senha1234")

    assert login.status_code == 200
    assert login.json()["token"]


def test_editar_nome_do_proprio_perfil(cliente):
    registro = _registrar(cliente)
    token_antigo = registro.json()["token"]

    resposta = cliente.patch(
        "/auth/me",
        json={"name": "Ana Maria"},
        headers=_headers(token_antigo),
    )

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["user"]["name"] == "Ana Maria"
    assert dados["token"] != token_antigo

    meu_usuario = cliente.get("/auth/me", headers=_headers(dados["token"]))

    assert meu_usuario.status_code == 200
    assert meu_usuario.json()["name"] == "Ana Maria"

    token_antigo_ainda_valido = cliente.get(
        "/auth/me",
        headers=_headers(token_antigo),
    )

    assert token_antigo_ainda_valido.status_code == 200


def test_trocar_senha_invalida_token_antigo(cliente):
    registro = _registrar(cliente)
    token_antigo = registro.json()["token"]

    troca = cliente.patch(
        "/auth/me",
        json={"password": "nova-senha123"},
        headers=_headers(token_antigo),
    )

    assert troca.status_code == 200
    token_novo = troca.json()["token"]

    antigo = cliente.get("/auth/me", headers=_headers(token_antigo))

    assert antigo.status_code == 401
    assert antigo.json()["detail"] == "Sessao expirada"

    novo = cliente.get("/auth/me", headers=_headers(token_novo))

    assert novo.status_code == 200

    assert _login(cliente, "ana@teste.com", "senha1234").status_code == 401
    assert _login(cliente, "ana@teste.com", "nova-senha123").status_code == 200


def test_token_antigo_invalido_apos_troca_de_papel(cliente):
    registro = _registrar(cliente)
    usuario_id = registro.json()["user"]["id"]
    token_antigo = registro.json()["token"]

    login_admin = _login(cliente, ADMIN_EMAIL, ADMIN_SENHA)
    alteracao = cliente.patch(
        f"/users/{usuario_id}/role",
        json={"role": "ORGANIZER"},
        headers=_headers(login_admin.json()["token"]),
    )

    assert alteracao.status_code == 200

    antigo = cliente.get("/auth/me", headers=_headers(token_antigo))

    assert antigo.status_code == 401
    assert antigo.json()["detail"] == "Sessao expirada"

    login_novo = _login(cliente, "ana@teste.com", "senha1234")

    assert login_novo.status_code == 200
    assert login_novo.json()["user"]["role"] == "ORGANIZER"

    novo = cliente.get(
        "/auth/me",
        headers=_headers(login_novo.json()["token"]),
    )

    assert novo.status_code == 200


@pytest.mark.parametrize("corpo", [{}, {"name": None}, {"name": "   "}])
def test_patch_me_exige_nome_valido(cliente, corpo):
    token = _registrar(cliente).json()["token"]

    resposta = cliente.patch(
        "/auth/me",
        json=corpo,
        headers=_headers(token),
    )

    assert resposta.status_code == 400


@pytest.mark.parametrize("senha", ["1234567", "a" * 73])
def test_patch_me_valida_senha(cliente, senha):
    token = _registrar(cliente).json()["token"]

    resposta = cliente.patch(
        "/auth/me",
        json={"password": senha},
        headers=_headers(token),
    )

    assert resposta.status_code == 400


def test_registro_aceita_owner(cliente):
    resposta = _registrar(cliente, role="OWNER")

    assert resposta.status_code == 201
    assert resposta.json()["user"]["role"] == "OWNER"


@pytest.mark.parametrize("papel", ["ORGANIZER", "ADMIN"])
def test_registro_publico_nao_aceita_papeis_internos(cliente, papel):
    resposta = _registrar(cliente, role=papel)

    assert resposta.status_code == 400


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

    resposta = cliente.get("/users", headers=_headers(registro.json()["token"]))

    assert resposta.status_code == 403


def test_admin_lista_e_atualiza_papel(cliente):
    registro = _registrar(cliente)
    usuario_id = registro.json()["user"]["id"]

    login = _login(cliente, ADMIN_EMAIL, ADMIN_SENHA)
    token_admin = login.json()["token"]
    headers = _headers(token_admin)

    listagem = cliente.get("/users", headers=headers)

    assert listagem.status_code == 200
    ids = {usuario["id"] for usuario in listagem.json()}
    assert ids == {"user_admin", usuario_id}

    alteracao = cliente.patch(
        f"/users/{usuario_id}/role",
        json={"role": "ORGANIZER"},
        headers=headers,
    )

    assert alteracao.status_code == 200
    assert alteracao.json()["role"] == "ORGANIZER"


def test_seeds_tem_ids_fixos(monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", "admin@jogafacil.com")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "admin1234")
    monkeypatch.setenv("SEED_OWNER_EMAIL", "owner@jogafacil.com")
    monkeypatch.setenv("SEED_OWNER_PASSWORD", "owner1234")
    monkeypatch.setenv("SEED_ORGANIZER_EMAIL", "organizer@jogafacil.com")
    monkeypatch.setenv("SEED_ORGANIZER_PASSWORD", "organizer1234")
    monkeypatch.setenv("SEED_PLAYER_EMAIL", "player@jogafacil.com")
    monkeypatch.setenv("SEED_PLAYER_PASSWORD", "player1234")

    app = criar_app(jwt_secret=SEGREDO)
    with TestClient(app) as cliente:
        for user_id, email, senha in [
            ("user_admin", "admin@jogafacil.com", "admin1234"),
            ("user_owner", "owner@jogafacil.com", "owner1234"),
            ("user_organizer", "organizer@jogafacil.com", "organizer1234"),
            ("user_player", "player@jogafacil.com", "player1234"),
        ]:
            login = _login(cliente, email, senha)
            assert login.status_code == 200
            assert login.json()["user"]["id"] == user_id


def test_registro_com_senha_curta_retorna_400(cliente):
    resposta = _registrar(cliente, senha="123")

    assert resposta.status_code == 400


def test_registro_com_email_duplicado_retorna_409(cliente):
    _registrar(cliente)

    resposta = _registrar(cliente)

    assert resposta.status_code == 409


def test_health_conta_usuarios(cliente):
    _registrar(cliente)

    resposta = cliente.get("/health")

    assert resposta.status_code == 200
    assert resposta.json()["users_count"] == 2
