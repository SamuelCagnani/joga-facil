from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlparse

import pytest
from app import database, oauth
from app.main import criar_app
from fastapi.testclient import TestClient

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"
FRONTEND = "https://joga-facil.app.br"
REDIRECT = f"{FRONTEND}/api/auth/google/callback"
CLIENT_ID = "client-id-de-teste.apps.googleusercontent.com"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "client-secret-de-teste")
    monkeypatch.setenv("OAUTH_REDIRECT_URI", REDIRECT)
    monkeypatch.setenv("FRONTEND_URL", FRONTEND)
    monkeypatch.setenv("OAUTH_COOKIE_SECURE", "false")

    app = criar_app(jwt_secret=SEGREDO)
    with TestClient(app) as test_client:
        yield test_client


def _cookie_da_resposta(resposta, nome):
    for header in resposta.headers.get_list("set-cookie"):
        cookie = SimpleCookie()
        cookie.load(header)
        if nome in cookie:
            return cookie[nome].value
    return None


def _iniciar(cliente, role="PLAYER"):
    resposta = cliente.get(
        f"/auth/google/start?role={role}",
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    local = resposta.headers["location"]
    parametros = parse_qs(urlparse(local).query)
    state = parametros["state"][0]
    cookie = _cookie_da_resposta(resposta, oauth.STATE_COOKIE)
    assert cookie == state
    return local, state


def _callback(cliente, state, claims, code="codigo-google"):
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        oauth,
        "_trocar_codigo",
        lambda code, verifier, nonce: claims,
    )
    try:
        return cliente.get(
            "/auth/google/callback",
            params={"code": code, "state": state},
            cookies={oauth.STATE_COOKIE: state},
            follow_redirects=False,
        )
    finally:
        monkeypatch.undo()


def _claims(sub="google-sub-1", email="google@teste.com", nome="Google"):
    return {
        "sub": sub,
        "email": email,
        "name": nome,
        "email_verified": True,
    }


def _codigo_do_redirect(resposta):
    local = resposta.headers["location"]
    assert local.startswith(f"{FRONTEND}/oauth/callback?")
    return parse_qs(urlparse(local).query)


def test_config_oauth(cliente):
    assert cliente.get("/auth/oauth/config").json() == {"google": True}


def test_start_redireciona_para_google_com_state_e_pkce(cliente):
    local, state = _iniciar(cliente, "OWNER")

    assert local.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    parametros = parse_qs(urlparse(local).query)
    assert parametros["client_id"] == [CLIENT_ID]
    assert parametros["redirect_uri"] == [REDIRECT]
    assert parametros["state"] == [state]
    assert parametros["code_challenge_method"] == ["S256"]
    assert parametros["code_challenge"][0]
    assert parametros["nonce"][0]
    assert parametros["scope"] == ["openid email profile"]


def test_start_rejeita_papel_invalido(cliente):
    resposta = cliente.get("/auth/google/start?role=ADMIN")

    assert resposta.status_code == 400


def test_callback_cria_dono_e_exchange_emite_jwt(cliente):
    _, state = _iniciar(cliente, "OWNER")

    resposta = _callback(cliente, state, _claims())

    assert resposta.status_code == 302
    parametros = _codigo_do_redirect(resposta)
    codigo = parametros["code"][0]

    troca = cliente.post("/auth/oauth/exchange", json={"code": codigo})

    assert troca.status_code == 200
    dados = troca.json()
    assert dados["user"]["role"] == "OWNER"
    assert dados["user"]["email"] == "google@teste.com"

    criado = database.buscar_por_email("google@teste.com")
    assert criado["provider"] == "google"
    assert criado["provider_subject"] == "google-sub-1"
    assert "password_hash" not in criado
    assert database.buscar_vinculo_google("google-sub-1")["user_id"] == criado["id"]

    autenticado = cliente.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {dados['token']}"},
    )
    assert autenticado.status_code == 200
    assert autenticado.json()["role"] == "OWNER"


def test_codigo_de_login_e_de_uso_unico(cliente):
    _, state = _iniciar(cliente, "PLAYER")
    resposta = _callback(cliente, state, _claims())
    codigo = _codigo_do_redirect(resposta)["code"][0]

    primeira = cliente.post("/auth/oauth/exchange", json={"code": codigo})
    segunda = cliente.post("/auth/oauth/exchange", json={"code": codigo})

    assert primeira.status_code == 200
    assert segunda.status_code == 400


def test_callback_sem_cookie_e_state_invalido(cliente):
    local, state = _iniciar(cliente, "PLAYER")
    assert state

    resposta = cliente.get(
        "/auth/google/callback",
        params={"code": "x", "state": state},
        follow_redirects=False,
    )

    assert resposta.status_code == 302
    assert _codigo_do_redirect(resposta)["error"] == ["invalid_state"]


def test_email_local_existente_nao_e_vinculado(cliente):
    database.criar_usuario(
        "local@teste.com",
        "Local",
        "hash",
        "PLAYER",
    )
    _, state = _iniciar(cliente, "PLAYER")

    resposta = _callback(
        cliente,
        state,
        _claims(sub="google-local", email="local@teste.com"),
    )

    assert _codigo_do_redirect(resposta)["error"] == ["email_exists"]
    assert database.buscar_vinculo_google("google-local") is None


def test_usuario_google_existente_reutiliza_conta(cliente):
    _, state = _iniciar(cliente, "PLAYER")
    resposta = _callback(cliente, state, _claims())
    codigo = _codigo_do_redirect(resposta)["code"][0]
    primeiro = cliente.post("/auth/oauth/exchange", json={"code": codigo}).json()

    _, state2 = _iniciar(cliente, "PLAYER")
    resposta2 = _callback(cliente, state2, _claims())
    codigo2 = _codigo_do_redirect(resposta2)["code"][0]
    segundo = cliente.post("/auth/oauth/exchange", json={"code": codigo2}).json()

    assert primeiro["user"]["id"] == segundo["user"]["id"]
    assert segundo["user"]["role"] == "PLAYER"
    assert len(
        [
            usuario
            for usuario in database.listar_usuarios()
            if usuario["email"] == "google@teste.com"
        ]
    ) == 1


def test_dono_nao_promove_conta_google_existente(cliente):
    _, state = _iniciar(cliente, "PLAYER")
    _callback(cliente, state, _claims())

    _, state2 = _iniciar(cliente, "OWNER")
    resposta = _callback(cliente, state2, _claims())

    assert _codigo_do_redirect(resposta)["error"] == ["role_mismatch"]


def test_login_por_senha_de_usuario_google_orienta_oauth(cliente):
    _, state = _iniciar(cliente, "PLAYER")
    resposta = _callback(cliente, state, _claims())
    codigo = _codigo_do_redirect(resposta)["code"][0]
    token = cliente.post(
        "/auth/oauth/exchange", json={"code": codigo}
    ).json()["token"]

    login = cliente.post(
        "/auth/login",
        json={"email": "google@teste.com", "password": "senha1234"},
    )
    assert login.status_code == 401
    assert "Google" in login.json()["detail"]

    troca = cliente.patch(
        "/auth/me",
        json={"password": "senha1234"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert troca.status_code == 200

    login = cliente.post(
        "/auth/login",
        json={"email": "google@teste.com", "password": "senha1234"},
    )
    assert login.status_code == 200


class _RespostaGoogle:
    def raise_for_status(self):
        return None

    def json(self):
        return {"id_token": "id-token"}


def test_trocar_codigo_valida_nonce_e_email_verificado(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("OAUTH_REDIRECT_URI", REDIRECT)
    monkeypatch.setattr(
        oauth.requests,
        "post",
        lambda *args, **kwargs: _RespostaGoogle(),
    )

    claims = {
        "sub": "sub",
        "email": "x@teste.com",
        "nonce": "nonce",
        "email_verified": True,
    }
    monkeypatch.setattr(
        oauth.id_token,
        "verify_oauth2_token",
        lambda *args, **kwargs: claims,
    )

    assert oauth._trocar_codigo("code", "verifier", "nonce") == claims

    with pytest.raises(oauth.OAuthError) as erro:
        oauth._trocar_codigo("code", "verifier", "outro-nonce")
    assert erro.value.codigo == "invalid_token"

    claims["email_verified"] = False
    with pytest.raises(oauth.OAuthError) as erro:
        oauth._trocar_codigo("code", "verifier", "nonce")
    assert erro.value.codigo == "email_not_verified"
