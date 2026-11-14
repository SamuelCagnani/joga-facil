import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cluster import (
    Cluster,
    State,
    majority,
    overlaps,
    parse_peers,
    role,
    should_apply,
    termo_aceito,
    to_minutes,
)


def test_parse_peers_sem_esquema_adiciona_http():
    assert parse_peers("1@match-1:8002,2@match-2:8002") == {
        1: "http://match-1:8002",
        2: "http://match-2:8002",
    }


def test_parse_peers_com_esquema_mantem_como_esta():
    assert parse_peers("1@http://localhost:8002, 3@https://match-3:8002") == {
        1: "http://localhost:8002",
        3: "https://match-3:8002",
    }


def test_majority_de_tres_nos_e_dois():
    assert majority(3) == 2


def test_majority_de_um_no_e_um():
    assert majority(1) == 1


def test_majority_de_cinco_nos_e_tres():
    assert majority(5) == 3


def test_so_aplica_versao_maior():
    assert should_apply(3, 4) is True
    assert should_apply(3, 3) is False
    assert should_apply(3, 2) is False


def test_role_do_no():
    assert role(1, 1) == "leader"
    assert role(1, 2) == "follower"
    assert role(1, None) == "candidate"


def test_to_minutes_e_overlaps():
    assert to_minutes("20:00") == 1200
    assert to_minutes("21:30") == 1290
    assert overlaps(1200, 1290, 1260, 1320) is True
    assert overlaps(1200, 1290, 1290, 1320) is False


def test_state_aplica_somente_versao_maior():
    estado = State()
    assert estado.apply(2, {"match_1": {"id": "match_1"}}) is True
    assert estado.version == 2
    assert "match_1" in estado.matches

    assert estado.apply(1, {"match_old": {"id": "match_old"}}) is False
    assert estado.version == 2
    assert "match_old" not in estado.matches

    assert estado.apply(3, {"match_2": {"id": "match_2"}}) is True
    assert estado.version == 3
    assert list(estado.matches) == ["match_2"]


def test_termo_aceito_quando_recebido_e_maior_ou_igual():
    assert termo_aceito(2, 2) is True
    assert termo_aceito(2, 3) is True
    assert termo_aceito(3, 2) is False


def test_state_inicia_com_termo_zero_e_idempotencia_vazia():
    estado = State()

    assert estado.term == 0
    assert estado.idempotency == {}


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


def _cluster_com_estado(termo=1):
    estado = State()
    estado.term = termo
    cluster = Cluster(
        1,
        {1: "http://n1:8002", 2: "http://n2:8002", 3: "http://n3:8002"},
        estado,
    )
    return cluster, estado


def test_prepare_replication_confirma_com_maioria(monkeypatch):
    chamadas = []

    def fake_post(url, json=None, timeout=None, **kwargs):
        chamadas.append((url, json))
        return FakeResponse(200, {"prepared": True})

    monkeypatch.setattr("app.cluster.requests.post", fake_post)
    cluster, estado = _cluster_com_estado(termo=4)

    assert cluster.prepare_replication({"a": {"id": "a"}}, 1) is True
    assert len(chamadas) == 2
    assert all(chamada[1]["term"] == 4 for chamada in chamadas)


def test_prepare_replication_falha_sem_maioria(monkeypatch):
    def fake_post(url, json=None, timeout=None, **kwargs):
        raise requests.ConnectionError("fora")

    monkeypatch.setattr("app.cluster.requests.post", fake_post)
    cluster, estado = _cluster_com_estado(termo=1)

    assert cluster.prepare_replication({}, 1) is False


def test_receive_prepare_guarda_pendencia_sem_aplicar():
    cluster, estado = _cluster_com_estado(termo=2)

    resposta = cluster.receive_prepare(
        termo=2,
        versao=1,
        partidas={"a": {"id": "a"}},
        leader_id=3,
    )

    assert resposta["prepared"] is True
    assert estado.version == 0
    assert cluster.pending["version"] == 1


def test_receive_commit_aplica_pendencia():
    cluster, estado = _cluster_com_estado(termo=2)
    cluster.receive_prepare(
        termo=2,
        versao=1,
        partidas={"a": {"id": "a"}},
        leader_id=3,
    )

    resposta = cluster.receive_commit(termo=2, versao=1)

    assert resposta["committed"] is True
    assert estado.version == 1
    assert "a" in estado.matches
    assert cluster.pending is None


def test_receive_abort_descarta_pendencia():
    cluster, estado = _cluster_com_estado(termo=2)
    cluster.receive_prepare(
        termo=2,
        versao=1,
        partidas={"a": {"id": "a"}},
        leader_id=3,
    )

    resposta = cluster.receive_abort(termo=2, versao=1)

    assert resposta["aborted"] is True
    assert cluster.pending is None
    assert estado.version == 0


def test_receive_prepare_rejeita_termo_antigo():
    cluster, estado = _cluster_com_estado(termo=5)

    resposta = cluster.receive_prepare(
        termo=4,
        versao=1,
        partidas={},
        leader_id=3,
    )

    assert resposta["prepared"] is False


def test_receive_prepare_pausado_nao_prepara():
    cluster, estado = _cluster_com_estado(termo=2)
    estado.replication_paused = True

    resposta = cluster.receive_prepare(
        termo=2,
        versao=1,
        partidas={},
        leader_id=3,
    )

    assert resposta["prepared"] is False


def test_commit_replication_confirma_com_maioria(monkeypatch):
    chamadas = []

    def fake_post(url, json=None, timeout=None, **kwargs):
        chamadas.append((url, json))
        return FakeResponse(200, {"committed": True})

    monkeypatch.setattr("app.cluster.requests.post", fake_post)
    cluster, estado = _cluster_com_estado(termo=4)

    assert cluster.commit_replication(1) is True
    assert all(chamada[1]["term"] == 4 for chamada in chamadas)
