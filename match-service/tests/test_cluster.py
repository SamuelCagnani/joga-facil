import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cluster import (  # noqa: E402
    State,
    majority,
    overlaps,
    parse_peers,
    role,
    should_apply,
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
