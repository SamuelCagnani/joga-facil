import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import persistence
from conftest import TABELA


def _dados(**alteracoes):
    dados = {
        "court_id": "court_1",
        "court_name": "Arena Central",
        "establishment_name": "Arena",
        "title": "Pelada Teste",
        "date": "2030-01-01",
        "start_time": "20:00",
        "end_time": "21:30",
        "max_players": 12,
        "price_per_player": 10.0,
    }
    dados.update(alteracoes)
    return dados


def _organizador(user_id="user_1", email="ana@teste.com"):
    return {"id": user_id, "name": "Ana", "email": email}


def test_cria_partida_com_slot_e_organizador(dynamodb):
    item, replay = persistence.criar_partida(_dados(), _organizador())

    assert replay is False
    assert item["id"].startswith("match_")
    assert item["participants_count"] == 1
    assert item["status"] == "OPEN"
    assert item["organizer_id"] == "user_1"
    assert item["gsi1pk"] == "DATE#2030-01-01"

    slot = dynamodb.get_item(
        TableName=TABELA,
        Key={
            "PK": {"S": "COURT#court_1"},
            "SK": {"S": "SLOT#2030-01-01#20:00"},
        },
    )["Item"]
    assert slot["match_id"]["S"] == item["id"]

    participante = dynamodb.get_item(
        TableName=TABELA,
        Key={
            "PK": {"S": f"MATCH#{item['id']}"},
            "SK": {"S": "PLAYER#user_1"},
        },
    )["Item"]
    assert participante["email"]["S"] == "ana@teste.com"


def test_slot_ocupado_retorna_conflito(dynamodb):
    item, _ = persistence.criar_partida(_dados(), _organizador())

    with pytest.raises(persistence.Conflito):
        persistence.criar_partida(
            _dados(title="Outra pelada"),
            _organizador("user_2", "bia@teste.com"),
        )

    assert persistence.contar_partidas() == 1
    assert persistence.listar_participantes(item["id"])[0]["user_id"] == "user_1"


def test_idempotencia_retorna_a_mesma_partida(dynamodb):
    primeiro, replay = persistence.criar_partida(
        _dados(), _organizador(), chave="chave-1"
    )
    segundo, replay_2 = persistence.criar_partida(
        _dados(), _organizador(), chave="chave-1"
    )

    assert replay is False
    assert replay_2 is True
    assert segundo["id"] == primeiro["id"]
    assert persistence.contar_partidas() == 1


def test_entrar_na_partida_incrementa_contador(dynamodb):
    item, _ = persistence.criar_partida(
        _dados(max_players=3), _organizador()
    )

    atualizado = persistence.entrar_partida(
        item["id"],
        {"id": "user_2", "name": "Bia", "email": "bia@teste.com"},
    )

    assert atualizado["participants_count"] == 2
    assert atualizado["status"] == "OPEN"

    participantes = persistence.listar_participantes(item["id"])
    assert {p["user_id"] for p in participantes} == {"user_1", "user_2"}


def test_entrar_em_partida_lotada_retorna_conflito(dynamodb):
    item, _ = persistence.criar_partida(_dados(max_players=2), _organizador())

    atualizado = persistence.entrar_partida(
        item["id"],
        {"id": "user_2", "name": "Bia", "email": "bia@teste.com"},
    )
    assert atualizado["participants_count"] == 2
    assert atualizado["status"] == "FULL"

    with pytest.raises(persistence.Conflito):
        persistence.entrar_partida(
            item["id"],
            {"id": "user_3", "name": "Caio", "email": "caio@teste.com"},
        )

    assert persistence.buscar_partida(item["id"])["participants_count"] == 2


def test_sair_da_partida_decrementa_contador(dynamodb):
    item, _ = persistence.criar_partida(
        _dados(max_players=2), _organizador()
    )
    persistence.entrar_partida(
        item["id"],
        {"id": "user_2", "name": "Bia", "email": "bia@teste.com"},
    )

    atualizado = persistence.sair_partida(item["id"], "user_2")

    assert atualizado["participants_count"] == 1
    assert atualizado["status"] == "OPEN"
    assert [p["user_id"] for p in persistence.listar_participantes(item["id"])] == [
        "user_1"
    ]

    with pytest.raises(persistence.NaoEncontrado):
        persistence.sair_partida(item["id"], "user_2")


def test_cancelar_partida_libera_slot(dynamodb):
    item, _ = persistence.criar_partida(_dados(), _organizador())

    cancelada, alterado = persistence.cancelar_partida(item["id"])

    assert alterado is True
    assert cancelada["status"] == "CANCELLED"

    slot = dynamodb.get_item(
        TableName=TABELA,
        Key={
            "PK": {"S": "COURT#court_1"},
            "SK": {"S": "SLOT#2030-01-01#20:00"},
        },
    )
    assert "Item" not in slot

    _, alterado_2 = persistence.cancelar_partida(item["id"])
    assert alterado_2 is False


def test_lista_partidas_com_filtros(dynamodb):
    primeira, _ = persistence.criar_partida(
        _dados(), _organizador()
    )
    segunda, _ = persistence.criar_partida(
        _dados(date="2030-01-02"), _organizador()
    )
    terceira, _ = persistence.criar_partida(
        _dados(court_id="court_2"), _organizador()
    )

    por_data = persistence.listar_partidas(date="2030-01-01")
    assert {item["id"] for item in por_data} == {
        primeira["id"],
        terceira["id"],
    }

    por_quadra = persistence.listar_partidas(
        date="2030-01-01", court_id="court_1"
    )
    assert [item["id"] for item in por_quadra] == [primeira["id"]]

    abertas = persistence.listar_partidas(open=True)
    assert {item["id"] for item in abertas} == {
        primeira["id"],
        segunda["id"],
        terceira["id"],
    }

    persistence.cancelar_partida(primeira["id"])
    abertas = persistence.listar_partidas(open=True)
    assert primeira["id"] not in {item["id"] for item in abertas}


def test_publicar_evento_usa_relogio_logico_e_sns(dynamodb, monkeypatch):
    sns = MagicMock()
    monkeypatch.setattr(persistence, "_sns_client", lambda: sns)
    monkeypatch.setenv(
        "SNS_TOPIC_ARN", "arn:aws:sns:us-east-1:123456789012:eventos"
    )

    primeiro = persistence.publicar_evento(
        "MATCH_CREATED", {"match_id": "match_1"}
    )
    segundo = persistence.publicar_evento(
        "PLAYER_JOINED", {"match_id": "match_1"}
    )

    assert primeiro["logical_clock"] == 1
    assert segundo["logical_clock"] == 2
    assert sns.publish.call_count == 2
    assert sns.publish.call_args.kwargs["TopicArn"].endswith("eventos")

    evento = dynamodb.get_item(
        TableName=TABELA,
        Key={
            "PK": {"S": f"EVENT#{primeiro['event_id']}"},
            "SK": {"S": "EVENT"},
        },
    )["Item"]
    assert evento["type"]["S"] == "MATCH_CREATED"
    assert evento["logical_clock"]["N"] == "1"


def test_publicar_evento_sem_topico_nao_chama_sns(dynamodb, monkeypatch):
    sns = MagicMock()
    monkeypatch.setattr(persistence, "_sns_client", lambda: sns)
    monkeypatch.delenv("SNS_TOPIC_ARN", raising=False)

    persistencia = persistence.publicar_evento(
        "MATCH_CANCELLED", {"match_id": "match_1"}
    )

    assert persistencia["logical_clock"] == 1
    sns.publish.assert_not_called()
