import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
import requests
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import main
from app.main import app, cluster, state
from app.resilience import CircuitoAberto

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"
TOKEN_INTERNO = "token-interno-de-teste"


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


def _partida_valida():
    return {
        "court_id": "court_1",
        "title": "Pelada Teste",
        "date": "2030-01-01",
        "start_time": "20:00",
        "end_time": "21:30",
    }


def _token(papel="ORGANIZER"):
    agora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "user_1",
            "email": "ana@teste.com",
            "role": papel,
            "iat": agora,
            "exp": agora + timedelta(seconds=60),
            "jti": "abc",
            "iss": "jogafacil",
            "aud": "jogafacil-api",
        },
        main.JWT_SECRET,
        algorithm="HS256",
    )


def _auth(papel="ORGANIZER"):
    return {"Authorization": f"Bearer {_token(papel)}"}


@pytest.fixture(autouse=True)
def preparar_ambiente(monkeypatch):
    state.matches.clear()
    state.idempotency.clear()
    state.version = 0
    state.next_version = 0
    state.term = 0
    state.replication_paused = False
    cluster.leader_id = 1
    cluster.pending = None

    monkeypatch.setattr(main, "JWT_SECRET", SEGREDO, raising=False)
    monkeypatch.setattr(main, "INTERNAL_TOKEN", TOKEN_INTERNO, raising=False)
    monkeypatch.setattr(
        cluster,
        "internal_token",
        TOKEN_INTERNO,
        raising=False,
    )

    monkeypatch.setattr(
        cluster,
        "prepare_replication",
        lambda partidas, versao: True,
    )
    monkeypatch.setattr(
        cluster,
        "commit_replication",
        lambda versao: True,
    )
    monkeypatch.setattr(
        cluster,
        "abort_replication",
        lambda versao: None,
    )


@pytest.fixture
def cliente():
    return TestClient(app)


def test_cria_partida_e_replay_idempotente(cliente, monkeypatch):
    monkeypatch.setattr(
        main,
        "requisicao_com_retry",
        lambda *args, **kwargs: FakeResponse(
            200,
            {
                "id": "court_1",
                "name": "Arena Central",
                "address": "Rua A",
                "price_per_hour": 100,
            },
        ),
    )
    headers = {**_auth("ORGANIZER"), "Idempotency-Key": "chave-1"}

    primeira = cliente.post("/matches", json=_partida_valida(), headers=headers)
    segunda = cliente.post("/matches", json=_partida_valida(), headers=headers)

    assert primeira.status_code == 201
    assert segunda.status_code == 200
    assert segunda.json()["id"] == primeira.json()["id"]
    assert segunda.headers["Idempotent-Replay"] == "true"
    assert len(state.matches) == 1


def test_cria_partida_sem_token_retorna_401(cliente):
    resposta = cliente.post("/matches", json=_partida_valida())

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_cria_partida_com_papel_errado_retorna_403(cliente):
    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("PLAYER"),
    )

    assert resposta.status_code == 403


def test_cria_partida_sem_quorum_retorna_503(cliente, monkeypatch):
    monkeypatch.setattr(
        main,
        "requisicao_com_retry",
        lambda *args, **kwargs: FakeResponse(
            200,
            {
                "id": "court_1",
                "name": "Arena Central",
                "address": "Rua A",
                "price_per_hour": 100,
            },
        ),
    )
    monkeypatch.setattr(
        cluster,
        "prepare_replication",
        lambda partidas, versao: False,
    )

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("ORGANIZER"),
    )

    assert resposta.status_code == 503
    assert state.matches == {}


def test_court_service_com_circuito_aberto_retorna_503(cliente, monkeypatch):
    def falhar(*args, **kwargs):
        raise CircuitoAberto("aberto")

    monkeypatch.setattr(main, "requisicao_com_retry", falhar)

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("ORGANIZER"),
    )

    assert resposta.status_code == 503
    assert "circuito" in resposta.json()["detail"].lower()


def test_court_service_indisponivel_retorna_503(cliente, monkeypatch):
    def falhar(*args, **kwargs):
        raise requests.ConnectionError("fora")

    monkeypatch.setattr(main, "requisicao_com_retry", falhar)

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("ORGANIZER"),
    )

    assert resposta.status_code == 503


def test_internal_prepare_e_commit(cliente):
    headers = {"X-Internal-Token": TOKEN_INTERNO}

    preparo = cliente.post(
        "/internal/prepare",
        json={
            "leader_id": 3,
            "term": 2,
            "version": 1,
            "matches": {"a": {"id": "a"}},
        },
        headers=headers,
    )

    assert preparo.status_code == 200
    assert preparo.json()["prepared"] is True
    assert state.version == 0

    commit = cliente.post(
        "/internal/commit",
        json={"leader_id": 3, "term": 2, "version": 1},
        headers=headers,
    )

    assert commit.status_code == 200
    assert commit.json()["committed"] is True
    assert state.version == 1
    assert "a" in state.matches


def test_internal_prepare_rejeita_termo_antigo(cliente):
    state.term = 5

    resposta = cliente.post(
        "/internal/prepare",
        json={
            "leader_id": 3,
            "term": 4,
            "version": 1,
            "matches": {},
        },
        headers={"X-Internal-Token": TOKEN_INTERNO},
    )

    assert resposta.status_code == 200
    assert resposta.json()["prepared"] is False


def test_internal_sem_token_retorna_401(cliente):
    resposta = cliente.post(
        "/internal/prepare",
        json={
            "leader_id": 3,
            "term": 2,
            "version": 1,
            "matches": {},
        },
    )

    assert resposta.status_code == 401


def test_cluster_status_e_internal_state_incluem_termo(cliente):
    status = cliente.get("/cluster/status")
    estado = cliente.get(
        "/internal/state",
        headers={"X-Internal-Token": TOKEN_INTERNO},
    )

    assert "term" in status.json()
    assert "term" in estado.json()
