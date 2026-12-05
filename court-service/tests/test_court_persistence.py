import os

import boto3
from app import persistence


def test_criar_e_buscar_estabelecimento():
    estabelecimento = persistence.criar_estabelecimento(
        "user_owner",
        "Arena Central",
        "Rua A, 100",
        "Quadras de society",
    )

    assert estabelecimento["id"].startswith("est_")
    assert estabelecimento["owner_id"] == "user_owner"
    assert persistence.buscar_estabelecimento(estabelecimento["id"])["name"] == (
        "Arena Central"
    )
    assert [
        item["id"] for item in persistence.listar_estabelecimentos()
    ] == [estabelecimento["id"]]
    assert [
        item["id"]
        for item in persistence.listar_estabelecimentos_do_dono("user_owner")
    ] == [estabelecimento["id"]]
    assert persistence.listar_estabelecimentos_do_dono("outro") == []


def test_atualizar_estabelecimento():
    estabelecimento = persistence.criar_estabelecimento(
        "user_owner", "Arena", "Rua A"
    )

    atualizado = persistence.atualizar_estabelecimento(
        estabelecimento["id"],
        {"name": "Arena Nova", "description": "Atualizada"},
    )

    assert atualizado["name"] == "Arena Nova"
    assert atualizado["description"] == "Atualizada"
    assert persistence.atualizar_estabelecimento(
        "est_inexistente", {"name": "Nada"}
    ) is None


def test_remover_estabelecimento():
    estabelecimento = persistence.criar_estabelecimento(
        "user_owner", "Arena", "Rua A"
    )

    persistence.remover_estabelecimento(estabelecimento["id"])

    assert persistence.buscar_estabelecimento(estabelecimento["id"]) is None
    assert persistence.listar_estabelecimentos() == []


def test_criar_e_listar_quadras():
    estabelecimento = persistence.criar_estabelecimento(
        "user_owner", "Arena Central", "Rua A, 100"
    )

    quadra = persistence.criar_quadra(
        estabelecimento, "Quadra 1", "society", 120.0
    )
    outra = persistence.criar_quadra(
        estabelecimento, "Quadra 2", "futsal", 80.0
    )

    assert quadra["id"].startswith("court_")
    assert quadra["establishment_id"] == estabelecimento["id"]
    assert quadra["establishment_name"] == "Arena Central"
    assert quadra["address"] == "Rua A, 100"
    assert quadra["price_per_hour"] == 120.0
    assert persistence.buscar_quadra(quadra["id"])["name"] == "Quadra 1"
    assert {
        item["id"]
        for item in persistence.listar_quadras(
            establishment_id=estabelecimento["id"]
        )
    } == {quadra["id"], outra["id"]}
    assert [
        item["id"] for item in persistence.listar_quadras(sport="futsal")
    ] == [outra["id"]]
    assert persistence.listar_quadras(sport="volei") == []


def test_atualizar_e_remover_quadra():
    estabelecimento = persistence.criar_estabelecimento(
        "user_owner", "Arena", "Rua A"
    )
    quadra = persistence.criar_quadra(
        estabelecimento, "Quadra 1", "society", 100.0
    )

    atualizada = persistence.atualizar_quadra(
        quadra["id"],
        {"name": "Quadra Nova", "price_per_hour": 90.0},
    )

    assert atualizada["name"] == "Quadra Nova"
    assert atualizada["price_per_hour"] == 90.0

    persistence.remover_quadra(quadra["id"])

    assert persistence.buscar_quadra(quadra["id"]) is None


def test_salvar_e_buscar_grade():
    assert persistence.buscar_grade("court_1") is None

    grade = persistence.salvar_grade(
        "court_1",
        {
            "mon": {"open": "08:00", "close": "10:00", "slot_minutes": 60},
            "sat": {"open": "09:00", "close": "12:00", "slot_minutes": 30},
        },
    )

    assert grade["court_id"] == "court_1"

    lida = persistence.buscar_grade("court_1")

    assert lida["weekly"]["mon"] == {
        "open": "08:00",
        "close": "10:00",
        "slot_minutes": 60,
    }
    assert lida["weekly"]["sun"] is None


def test_buscar_slot():
    assert persistence.buscar_slot("court_1", "2026-12-07", "08:00") is None

    tabela = boto3.resource(
        "dynamodb",
        region_name=os.environ["AWS_REGION"],
    ).Table(os.environ["DYNAMODB_TABLE"])
    tabela.put_item(
        Item={
            "PK": "COURT#court_1",
            "SK": "SLOT#2026-12-07#08:00",
            "match_id": "match_12345678",
        }
    )

    slot = persistence.buscar_slot("court_1", "2026-12-07", "08:00")

    assert slot["match_id"] == "match_12345678"
