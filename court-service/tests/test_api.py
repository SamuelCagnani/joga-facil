import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import main

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"


def _token(papel="OWNER"):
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


def _auth(papel="OWNER"):
    return {"Authorization": f"Bearer {_token(papel)}"}


@pytest.fixture(autouse=True)
def preparar_ambiente(monkeypatch):
    main.courts.clear()
    main.courts["court_1"] = {
        "id": "court_1",
        "name": "Arena Central",
        "address": "Rua A",
        "price_per_hour": 100,
    }
    monkeypatch.setattr(main, "JWT_SECRET", SEGREDO, raising=False)


@pytest.fixture
def cliente():
    return TestClient(main.app)


def test_criar_quadra_sem_token_retorna_401(cliente):
    resposta = cliente.post(
        "/courts",
        json={
            "name": "Arena Nova",
            "address": "Rua B",
            "price_per_hour": 80,
        },
    )

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_criar_quadra_com_player_retorna_403(cliente):
    resposta = cliente.post(
        "/courts",
        json={
            "name": "Arena Nova",
            "address": "Rua B",
            "price_per_hour": 80,
        },
        headers=_auth("PLAYER"),
    )

    assert resposta.status_code == 403


def test_criar_quadra_com_owner_retorna_201(cliente):
    resposta = cliente.post(
        "/courts",
        json={
            "name": "Arena Nova",
            "address": "Rua B",
            "price_per_hour": 80,
        },
        headers=_auth("OWNER"),
    )

    assert resposta.status_code == 201
    assert resposta.json()["name"] == "Arena Nova"
    assert len(main.courts) == 2


def test_remover_quadra_com_owner_retorna_204(cliente):
    resposta = cliente.delete("/courts/court_1", headers=_auth("OWNER"))

    assert resposta.status_code == 204
    assert "court_1" not in main.courts


def test_remover_quadra_com_player_retorna_403(cliente):
    resposta = cliente.delete("/courts/court_1", headers=_auth("PLAYER"))

    assert resposta.status_code == 403
    assert "court_1" in main.courts
