import re

import pytest
from app import main as app_main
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


@pytest.fixture(autouse=True)
def emails(monkeypatch):
    enviados = []

    def fake(destinatario, assunto, corpo, html=None):
        enviados.append(
            {
                "destinatario": destinatario,
                "assunto": assunto,
                "corpo": corpo,
                "html": html,
            }
        )

    monkeypatch.setattr(app_main, "enviar_email", fake)
    return enviados


def _registrar(
    cliente,
    email="ana@teste.com",
    senha="senha1234",
    role=None,
    nome="Ana",
):
    corpo = {"email": email, "name": nome, "password": senha}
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


def _codigo(emails, destinatario="ana@teste.com"):
    for enviado in reversed(emails):
        if enviado["destinatario"] != destinatario:
            continue
        encontrado = re.search(r"\b\d{6}\b", enviado["corpo"])
        if encontrado:
            return encontrado.group(0)
    raise AssertionError("codigo nao encontrado no e-mail")


def _criar_verificado(
    cliente,
    email="ana@teste.com",
    senha="senha1234",
    role="PLAYER",
):
    admin = _login(cliente, ADMIN_EMAIL, ADMIN_SENHA)
    assert admin.status_code == 200

    criado = cliente.post(
        "/users",
        json={
            "name": "Ana",
            "email": email,
            "password": senha,
            "role": role,
        },
        headers=_headers(admin.json()["token"]),
    )
    assert criado.status_code == 201, criado.text

    login = _login(cliente, email, senha)
    assert login.status_code == 200, login.text
    return login.json()


def test_registro_e_login(cliente, emails):
    registro = _registrar(cliente)

    assert registro.status_code == 201
    dados = registro.json()
    assert dados["requires_verification"] is True
    assert "token" not in dados
    assert dados["user"]["role"] == "PLAYER"
    assert dados["user"]["email_verified"] is False
    assert "password" not in dados["user"]
    assert "password_hash" not in dados["user"]

    pendente = _login(cliente, "ana@teste.com", "senha1234")

    assert pendente.status_code == 200
    assert pendente.json()["requires_verification"] is True
    assert "token" not in pendente.json()

    codigo = _codigo(emails)
    verificacao = cliente.post(
        "/auth/verify-email",
        json={"email": "ana@teste.com", "code": codigo},
    )

    assert verificacao.status_code == 200
    token = verificacao.json()["token"]

    meu_usuario = cliente.get("/auth/me", headers=_headers(token))

    assert meu_usuario.status_code == 200
    assert meu_usuario.json()["email"] == "ana@teste.com"
    assert meu_usuario.json()["email_verified"] is True

    login = _login(cliente, "ana@teste.com", "senha1234")

    assert login.status_code == 200
    assert login.json()["token"]


def test_codigo_errado_e_expira(cliente, emails, monkeypatch):
    _registrar(cliente)

    errado = cliente.post(
        "/auth/verify-email",
        json={"email": "ana@teste.com", "code": "000000"},
    )

    assert errado.status_code == 400

    monkeypatch.setattr(app_main, "CODIGO_TTL", -1)
    monkeypatch.setattr(app_main, "REENVIO_INTERVALO", 0)
    reenvio = cliente.post(
        "/auth/resend-verification",
        json={"email": "ana@teste.com"},
    )
    assert reenvio.status_code == 202

    codigo = _codigo(emails)
    expirado = cliente.post(
        "/auth/verify-email",
        json={"email": "ana@teste.com", "code": codigo},
    )
    assert expirado.status_code == 400
    assert "expirado" in expirado.json()["detail"].lower()


def test_resend_tem_cooldown(cliente, emails, monkeypatch):
    _registrar(cliente)
    assert len(emails) == 1

    cliente.post(
        "/auth/resend-verification",
        json={"email": "ana@teste.com"},
    )
    assert len(emails) == 1

    monkeypatch.setattr(app_main, "REENVIO_INTERVALO", 0)
    cliente.post(
        "/auth/resend-verification",
        json={"email": "ana@teste.com"},
    )
    assert len(emails) == 2


def test_forgot_e_reset_senha(cliente, emails):
    login = _criar_verificado(cliente)
    token_antigo = login["token"]

    forgot = cliente.post(
        "/auth/forgot-password",
        json={"email": "ana@teste.com"},
    )
    assert forgot.status_code == 202

    codigo = _codigo(emails)
    reset = cliente.post(
        "/auth/reset-password",
        json={
            "email": "ana@teste.com",
            "code": codigo,
            "password": "nova-senha123",
        },
    )

    assert reset.status_code == 200
    token_novo = reset.json()["token"]
    assert reset.json()["user"]["email_verified"] is True

    assert _login(cliente, "ana@teste.com", "senha1234").status_code == 401
    assert _login(cliente, "ana@teste.com", "nova-senha123").status_code == 200
    assert cliente.get(
        "/auth/me", headers=_headers(token_antigo)
    ).status_code == 401
    assert cliente.get(
        "/auth/me", headers=_headers(token_novo)
    ).status_code == 200


def test_forgot_email_desconhecido_retorna_202_sem_email(cliente, emails):
    resposta = cliente.post(
        "/auth/forgot-password",
        json={"email": "ninguem@teste.com"},
    )

    assert resposta.status_code == 202
    assert emails == []


def test_email_verificacao_usa_html_branding(cliente, emails, monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://joga-facil.app.br")
    resposta = _registrar(cliente)
    assert resposta.status_code == 201

    enviado = emails[-1]
    codigo = _codigo(emails)
    assert enviado["assunto"] == "Confirme seu e-mail no JogaFácil"
    assert "Olá, Ana!" in enviado["html"]
    assert codigo in enviado["corpo"]
    assert codigo in enviado["html"]
    assert (
        "https://joga-facil.app.br/brand/jogafacil-email.png"
        in enviado["html"]
    )
    assert (
        "https://joga-facil.app.br/verificar-email?email=ana%40teste.com"
        in enviado["html"]
    )


def test_email_reset_usa_html_branding(cliente, emails, monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://joga-facil.app.br")
    _criar_verificado(cliente)
    resposta = cliente.post(
        "/auth/forgot-password",
        json={"email": "ana@teste.com"},
    )
    assert resposta.status_code == 202

    enviado = emails[-1]
    codigo = _codigo(emails)
    assert enviado["assunto"] == "Redefinição de senha — JogaFácil"
    assert "Olá, Ana!" in enviado["html"]
    assert codigo in enviado["html"]
    assert (
        "https://joga-facil.app.br/redefinir-senha?email=ana%40teste.com"
        in enviado["html"]
    )


def test_email_escapa_nome_no_html(cliente, emails, monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://joga-facil.app.br")
    resposta = _registrar(
        cliente,
        nome="Ana <script>alert(1)</script>",
    )
    assert resposta.status_code == 201
    enviado = emails[-1]
    assert "Ana &lt;script&gt;" in enviado["html"]
    assert "<script>alert(1)</script>" not in enviado["html"]


def test_admin_cria_verificado_e_verifica_pendente(cliente):
    admin = _login(cliente, ADMIN_EMAIL, ADMIN_SENHA).json()["token"]
    headers = _headers(admin)

    criado = cliente.post(
        "/users",
        json={
            "name": "Bia",
            "email": "bia@teste.com",
            "password": "senha1234",
            "role": "ORGANIZER",
        },
        headers=headers,
    )
    assert criado.status_code == 201
    assert criado.json()["email_verified"] is True
    assert _login(cliente, "bia@teste.com", "senha1234").status_code == 200

    pendente = _registrar(cliente, email="carla@teste.com")
    assert pendente.status_code == 201
    usuario_id = pendente.json()["user"]["id"]

    verificado = cliente.patch(
        f"/users/{usuario_id}/verify",
        headers=headers,
    )
    assert verificado.status_code == 200
    assert verificado.json()["email_verified"] is True
    assert _login(cliente, "carla@teste.com", "senha1234").status_code == 200


def test_editar_nome_do_proprio_perfil(cliente):
    login = _criar_verificado(cliente)
    token_antigo = login["token"]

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
    login = _criar_verificado(cliente)
    token_antigo = login["token"]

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
    login = _criar_verificado(cliente)
    usuario_id = login["user"]["id"]
    token_antigo = login["token"]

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
    token = _criar_verificado(cliente)["token"]

    resposta = cliente.patch(
        "/auth/me",
        json=corpo,
        headers=_headers(token),
    )

    assert resposta.status_code == 400


@pytest.mark.parametrize("senha", ["1234567", "a" * 73])
def test_patch_me_valida_senha(cliente, senha):
    token = _criar_verificado(cliente)["token"]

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
    login = _criar_verificado(cliente)

    resposta = cliente.get("/users", headers=_headers(login["token"]))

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
