import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
import requests
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import main, persistence
from app.main import app, cluster, state
from app.resilience import CircuitoAberto
from conftest import TABELA

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"
TOKEN_INTERNO = "token-interno-de-teste"


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


def _partida_valida(**alteracoes):
    dados = {
        "court_id": "court_1",
        "title": "Pelada Teste",
        "date": "2030-01-01",
        "start_time": "20:00",
        "end_time": "21:30",
    }
    dados.update(alteracoes)
    return dados


def _token(
    user_id="user_1",
    email="ana@teste.com",
    papel="ORGANIZER",
    ver=0,
    nome=None,
):
    agora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "name": nome or email,
            "role": papel,
            "ver": ver,
            "iat": agora,
            "exp": agora + timedelta(seconds=60),
            "jti": "abc",
            "iss": "jogafacil",
            "aud": "jogafacil-api",
        },
        main.JWT_SECRET,
        algorithm="HS256",
    )


def _auth(
    user_id="user_1",
    email="ana@teste.com",
    papel="ORGANIZER",
    ver=0,
    nome=None,
):
    return {
        "Authorization": (
            f"Bearer {_token(user_id, email, papel, ver, nome)}"
        )
    }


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


@pytest.fixture(autouse=True)
def eventos(monkeypatch):
    registrados = []

    def registrar(tipo, dados):
        registrados.append({"type": tipo, "data": dados})

    monkeypatch.setattr(persistence, "publicar_evento", registrar)
    return registrados


@pytest.fixture
def cliente(dynamodb, monkeypatch):
    def requisitar(metodo, url, *args, **kwargs):
        court_id = url.rsplit("/", 1)[-1]
        return FakeResponse(
            200,
            {
                "id": court_id,
                "name": "Arena Central",
                "establishment_name": "Arena Esportiva",
                "address": "Rua A",
                "price_per_hour": 100,
                "owner_id": "owner_1",
            },
        )

    monkeypatch.setattr(main, "requisicao_com_retry", requisitar)
    return TestClient(app)


def test_cria_partida_e_replay_idempotente(cliente, eventos):
    headers = {**_auth(), "Idempotency-Key": "chave-1"}

    primeira = cliente.post("/matches", json=_partida_valida(), headers=headers)
    segunda = cliente.post("/matches", json=_partida_valida(), headers=headers)

    assert primeira.status_code == 201
    assert segunda.status_code == 200
    assert segunda.json()["id"] == primeira.json()["id"]
    assert segunda.headers["Idempotent-Replay"] == "true"

    partida = primeira.json()
    assert partida["id"].startswith("match_")
    assert partida["court_name"] == "Arena Central"
    assert partida["establishment_name"] == "Arena Esportiva"
    assert partida["participants_count"] == 1
    assert partida["status"] == "OPEN"
    assert partida["organizer_id"] == "user_1"

    assert [evento["type"] for evento in eventos] == ["MATCH_CREATED"]
    assert eventos[0]["data"]["organizer_email"] == "ana@teste.com"

    detalhe = cliente.get(f"/matches/{partida['id']}")
    assert detalhe.status_code == 200
    assert detalhe.json()["match"]["id"] == partida["id"]
    assert detalhe.json()["participants"][0]["user_id"] == "user_1"


def test_owner_cria_partida(cliente, eventos):
    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("owner_1", "dono@teste.com", "OWNER"),
    )

    assert resposta.status_code == 201
    assert resposta.json()["court_owner_id"] == "owner_1"


def test_conflito_de_slot_retorna_409(cliente, eventos):
    primeira = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    )
    segunda = cliente.post(
        "/matches",
        json=_partida_valida(title="Outra pelada"),
        headers=_auth("user_2", "bia@teste.com", "ORGANIZER"),
    )

    assert primeira.status_code == 201
    assert segunda.status_code == 409
    assert [evento["type"] for evento in eventos] == ["MATCH_CREATED"]


def test_join_incrementa_participantes(cliente, eventos):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(max_players=3),
        headers=_auth(),
    ).json()

    resposta = cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )

    assert resposta.status_code == 200
    assert resposta.json()["participants_count"] == 2

    detalhe = cliente.get(f"/matches/{partida['id']}").json()
    assert {
        participante["user_id"] for participante in detalhe["participants"]
    } == {"user_1", "user_2"}

    assert [evento["type"] for evento in eventos] == [
        "MATCH_CREATED",
        "PLAYER_JOINED",
    ]


def test_join_publica_nome_do_jogador(cliente, eventos):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(max_players=3),
        headers=_auth(),
    ).json()

    resposta = cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER", nome="Bia"),
    )

    assert resposta.status_code == 200
    evento = [
        item for item in eventos if item["type"] == "PLAYER_JOINED"
    ][0]
    assert evento["data"]["player_name"] == "Bia"


def test_join_em_partida_lotada_retorna_409(cliente, eventos):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(max_players=2),
        headers=_auth(),
    ).json()

    primeira = cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )
    segunda = cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_3", "caio@teste.com", "PLAYER"),
    )

    assert primeira.status_code == 200
    assert primeira.json()["status"] == "FULL"
    assert segunda.status_code == 409
    assert "lotada" in segunda.json()["detail"].lower()
    assert "MATCH_FULL" in [evento["type"] for evento in eventos]


def test_leave_remove_participante(cliente, eventos):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(max_players=2),
        headers=_auth(),
    ).json()
    cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )

    resposta = cliente.delete(
        f"/matches/{partida['id']}/participants/me",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )

    assert resposta.status_code == 204

    detalhe = cliente.get(f"/matches/{partida['id']}").json()
    assert detalhe["match"]["participants_count"] == 1
    assert detalhe["match"]["status"] == "OPEN"
    assert [p["user_id"] for p in detalhe["participants"]] == ["user_1"]
    assert "PLAYER_LEFT" in [evento["type"] for evento in eventos]

    repetido = cliente.delete(
        f"/matches/{partida['id']}/participants/me",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )
    assert repetido.status_code == 404


def test_cancelamento_libera_slot(cliente, eventos, dynamodb):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    ).json()

    resposta = cliente.delete(
        f"/matches/{partida['id']}",
        headers=_auth(),
    )

    assert resposta.status_code == 204

    detalhe = cliente.get(f"/matches/{partida['id']}").json()
    assert detalhe["match"]["status"] == "CANCELLED"

    slot = dynamodb.get_item(
        TableName=TABELA,
        Key={
            "PK": {"S": "COURT#court_1"},
            "SK": {"S": "SLOT#2030-01-01#20:00"},
        },
    )
    assert "Item" not in slot

    join = cliente.post(
        f"/matches/{partida['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )
    assert join.status_code == 409
    assert "MATCH_CANCELLED" in [evento["type"] for evento in eventos]


def test_cancelamento_por_outra_pessoa_retorna_403(cliente):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    ).json()

    resposta = cliente.delete(
        f"/matches/{partida['id']}",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )

    assert resposta.status_code == 403


def test_dono_da_quadra_cancela_partida_de_jogador(cliente, eventos):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    ).json()

    resposta = cliente.delete(
        f"/matches/{partida['id']}",
        headers=_auth("owner_1", "dono@teste.com", "OWNER"),
    )

    assert resposta.status_code == 204
    detalhe = cliente.get(f"/matches/{partida['id']}").json()
    assert detalhe["match"]["status"] == "CANCELLED"


def test_dono_cancela_partida_antiga_sem_court_owner_id(
    cliente, eventos, dynamodb
):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    ).json()

    dynamodb.update_item(
        TableName=TABELA,
        Key={
            "PK": {"S": f"MATCH#{partida['id']}"},
            "SK": {"S": "PROFILE"},
        },
        UpdateExpression="REMOVE court_owner_id",
    )

    resposta = cliente.delete(
        f"/matches/{partida['id']}",
        headers=_auth("owner_1", "dono@teste.com", "OWNER"),
    )

    assert resposta.status_code == 204


def test_cancelamento_sem_dono_com_court_service_fora_retorna_403(
    cliente, dynamodb, monkeypatch
):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    ).json()

    dynamodb.update_item(
        TableName=TABELA,
        Key={
            "PK": {"S": f"MATCH#{partida['id']}"},
            "SK": {"S": "PROFILE"},
        },
        UpdateExpression="REMOVE court_owner_id",
    )

    def falhar(*args, **kwargs):
        raise requests.ConnectionError("fora")

    monkeypatch.setattr(main, "requisicao_com_retry", falhar)

    resposta = cliente.delete(
        f"/matches/{partida['id']}",
        headers=_auth("user_3", "caio@teste.com", "PLAYER"),
    )

    assert resposta.status_code == 403


def test_lista_partidas_com_filtros(cliente):
    primeira = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    ).json()
    segunda = cliente.post(
        "/matches",
        json=_partida_valida(date="2030-01-02"),
        headers=_auth(),
    ).json()
    terceira = cliente.post(
        "/matches",
        json=_partida_valida(court_id="court_2"),
        headers=_auth(),
    ).json()

    por_data = cliente.get("/matches?date=2030-01-01").json()
    assert {item["id"] for item in por_data} == {
        primeira["id"],
        terceira["id"],
    }

    por_quadra = cliente.get(
        "/matches?date=2030-01-01&court_id=court_1"
    ).json()
    assert [item["id"] for item in por_quadra] == [primeira["id"]]

    abertas = cliente.get("/matches?open=true").json()
    assert {item["id"] for item in abertas} == {
        primeira["id"],
        segunda["id"],
        terceira["id"],
    }

    cliente.delete(
        f"/matches/{segunda['id']}",
        headers=_auth(),
    )
    abertas = cliente.get("/matches?open=true").json()
    assert segunda["id"] not in {item["id"] for item in abertas}


def test_minhas_partidas_inclui_organizador_e_participante(
    cliente, eventos
):
    segunda = cliente.post(
        "/matches",
        json=_partida_valida(
            date="2030-01-02",
            start_time="19:00",
            end_time="20:30",
        ),
        headers=_auth(),
    ).json()
    primeira = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    ).json()

    cliente.post(
        f"/matches/{segunda['id']}/join",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )
    cliente.delete(
        f"/matches/{primeira['id']}",
        headers=_auth(),
    )

    minhas_organizador = cliente.get(
        "/matches/mine", headers=_auth()
    )
    minhas_participante = cliente.get(
        "/matches/mine",
        headers=_auth("user_2", "bia@teste.com", "PLAYER"),
    )
    minhas_outro = cliente.get(
        "/matches/mine",
        headers=_auth("user_3", "caio@teste.com", "PLAYER"),
    )

    assert minhas_organizador.status_code == 200
    assert [item["id"] for item in minhas_organizador.json()] == [
        primeira["id"],
        segunda["id"],
    ]
    assert minhas_organizador.json()[0]["status"] == "CANCELLED"
    assert [item["id"] for item in minhas_participante.json()] == [
        segunda["id"]
    ]
    assert minhas_outro.json() == []


def test_minhas_partidas_sem_token_retorna_401(cliente):
    resposta = cliente.get("/matches/mine")

    assert resposta.status_code == 401


def test_get_partida_inexistente_retorna_404(cliente):
    resposta = cliente.get("/matches/match_nao_existe")

    assert resposta.status_code == 404


def test_cria_partida_sem_token_retorna_401(cliente):
    resposta = cliente.post("/matches", json=_partida_valida())

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_cria_partida_com_papel_errado_retorna_403(cliente):
    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth("user_2", "bia@teste.com", "VISITANTE"),
    )

    assert resposta.status_code == 403


def test_token_com_versao_divergente_retorna_401(cliente, dynamodb):
    dynamodb.put_item(
        TableName=TABELA,
        Item={
            "PK": {"S": "USER#user_1"},
            "SK": {"S": "PROFILE"},
            "token_version": {"N": "1"},
        },
    )

    resposta = cliente.get("/matches/mine", headers=_auth(ver=0))

    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "Sessao expirada"


def test_token_com_versao_igual_e_permitido(cliente, dynamodb):
    dynamodb.put_item(
        TableName=TABELA,
        Item={
            "PK": {"S": "USER#user_1"},
            "SK": {"S": "PROFILE"},
            "token_version": {"N": "1"},
        },
    )

    resposta = cliente.get("/matches/mine", headers=_auth(ver=1))

    assert resposta.status_code == 200


def test_court_service_indisponivel_retorna_503(cliente, monkeypatch):
    def falhar(*args, **kwargs):
        raise requests.ConnectionError("fora")

    monkeypatch.setattr(main, "requisicao_com_retry", falhar)

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    )

    assert resposta.status_code == 503


def test_court_service_com_circuito_aberto_retorna_503(cliente, monkeypatch):
    def falhar(*args, **kwargs):
        raise CircuitoAberto("aberto")

    monkeypatch.setattr(main, "requisicao_com_retry", falhar)

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    )

    assert resposta.status_code == 503
    assert "circuito" in resposta.json()["detail"].lower()


def test_court_service_sem_quadra_retorna_400(cliente, monkeypatch):
    monkeypatch.setattr(
        main,
        "requisicao_com_retry",
        lambda *args, **kwargs: FakeResponse(404, {"detail": "nao encontrada"}),
    )

    resposta = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    )

    assert resposta.status_code == 400


def test_cluster_status_e_internal_state(cliente):
    partida = cliente.post(
        "/matches",
        json=_partida_valida(),
        headers=_auth(),
    ).json()

    status = cliente.get("/cluster/status")
    naming = cliente.get("/naming")
    estado = cliente.get(
        "/internal/state",
        headers={"X-Internal-Token": TOKEN_INTERNO},
    )

    assert status.status_code == 200
    assert status.json()["matches_count"] == 1
    assert naming.status_code == 200
    assert estado.status_code == 200
    assert partida["id"] in estado.json()["matches"]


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

    commit = cliente.post(
        "/internal/commit",
        json={"leader_id": 3, "term": 2, "version": 1},
        headers=headers,
    )

    assert commit.status_code == 200
    assert commit.json()["committed"] is True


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
