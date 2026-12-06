import os
from datetime import datetime, timedelta, timezone

import boto3
import jwt
import pytest
from app import main
from fastapi.testclient import TestClient

SEGREDO = "segredo-de-teste-com-mais-de-32-bytes"
DATA_SEGUNDA = "2026-12-07"


def _token(papel="OWNER", user_id="user_1"):
    agora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": "ana@teste.com",
            "role": papel,
            "iat": agora,
            "exp": agora + timedelta(seconds=60),
            "jti": "abc",
            "iss": "jogafacil",
            "aud": "jogafacil-api",
        },
        SEGREDO,
        algorithm="HS256",
    )


def _auth(papel="OWNER", user_id="user_1"):
    return {"Authorization": f"Bearer {_token(papel, user_id)}"}


@pytest.fixture(autouse=True)
def configurar_jwt(monkeypatch):
    monkeypatch.setattr(main, "JWT_SECRET", SEGREDO)


@pytest.fixture
def cliente(banco_dynamodb):
    with TestClient(main.app) as test_client:
        yield test_client


def _criar_estabelecimento(cliente, headers, nome="Arena Teste"):
    return cliente.post(
        "/establishments",
        json={
            "name": nome,
            "address": "Rua Teste, 10",
            "description": "Estabelecimento de teste",
        },
        headers=headers,
    )


def _criar_quadra(cliente, headers, establishment_id, nome="Quadra 1"):
    return cliente.post(
        "/courts",
        json={
            "establishment_id": establishment_id,
            "name": nome,
            "sport": "society",
            "price_per_hour": 100.0,
        },
        headers=headers,
    )


def _data_futura(dias=1):
    return (datetime.now(timezone.utc).date() + timedelta(days=dias)).isoformat()


def _dia_semana(data):
    return ("mon", "tue", "wed", "thu", "fri", "sat", "sun")[
        datetime.strptime(data, "%Y-%m-%d").date().weekday()
    ]


def _inserir_slot(court_id, data, inicio="09:00", fim="10:00"):
    tabela = boto3.client(
        "dynamodb",
        region_name=os.environ["AWS_REGION"],
    )
    tabela.put_item(
        TableName=os.environ["DYNAMODB_TABLE"],
        Item={
            "PK": {"S": f"COURT#{court_id}"},
            "SK": {"S": f"SLOT#{data}#{inicio}"},
            "match_id": {"S": "match_12345678"},
            "court_id": {"S": court_id},
            "date": {"S": data},
            "start_time": {"S": inicio},
            "end_time": {"S": fim},
            "created_at": {"S": datetime.now(timezone.utc).isoformat()},
        },
    )


def _remover_slot(court_id, data, inicio="09:00"):
    tabela = boto3.client(
        "dynamodb",
        region_name=os.environ["AWS_REGION"],
    )
    tabela.delete_item(
        TableName=os.environ["DYNAMODB_TABLE"],
        Key={
            "PK": {"S": f"COURT#{court_id}"},
            "SK": {"S": f"SLOT#{data}#{inicio}"},
        },
    )


def test_seed_cria_estabelecimentos_e_quadras(cliente):
    resposta = cliente.get("/establishments")

    assert resposta.status_code == 200
    estabelecimentos = resposta.json()
    assert {item["name"] for item in estabelecimentos} == {
        "Arena Central",
        "Society do Zé",
    }
    assert all(item["owner_id"] == "user_owner" for item in estabelecimentos)
    assert all(item["courts_count"] >= 1 for item in estabelecimentos)

    quadras = cliente.get("/courts").json()

    assert quadras
    for quadra in quadras:
        assert quadra["establishment_id"]
        assert quadra["establishment_name"]
        assert quadra["address"]
        assert quadra["owner_id"] == "user_owner"
        assert quadra["sport"] == "society"
        assert quadra["price_per_hour"] > 0
        assert quadra["created_at"]


def test_lifespan_faz_backfill_do_owner_id(banco_dynamodb):
    tabela = boto3.client(
        "dynamodb",
        region_name=os.environ["AWS_REGION"],
    )
    nome_tabela = os.environ["DYNAMODB_TABLE"]

    tabela.put_item(
        TableName=nome_tabela,
        Item={
            "PK": {"S": "EST#est_antigo"},
            "SK": {"S": "PROFILE"},
            "gsi1pk": {"S": "OWNER#user_owner"},
            "gsi1sk": {"S": "EST#est_antigo"},
            "id": {"S": "est_antigo"},
            "owner_id": {"S": "user_owner"},
            "name": {"S": "Arena Antiga"},
            "address": {"S": "Rua Antiga, 1"},
            "description": {"S": ""},
            "created_at": {"S": "2026-01-01T00:00:00+00:00"},
        },
    )
    tabela.put_item(
        TableName=nome_tabela,
        Item={
            "PK": {"S": "COURT#court_antiga"},
            "SK": {"S": "PROFILE"},
            "gsi1pk": {"S": "EST#est_antigo"},
            "gsi1sk": {"S": "COURT#court_antiga"},
            "id": {"S": "court_antiga"},
            "establishment_id": {"S": "est_antigo"},
            "establishment_name": {"S": "Arena Antiga"},
            "address": {"S": "Rua Antiga, 1"},
            "name": {"S": "Quadra Antiga"},
            "sport": {"S": "society"},
            "price_per_hour": {"N": "100"},
            "created_at": {"S": "2026-01-01T00:00:00+00:00"},
        },
    )

    with TestClient(main.app) as test_client:
        quadra = test_client.get("/courts/court_antiga").json()
        assert quadra["owner_id"] == "user_owner"

    with TestClient(main.app) as test_client:
        quadra = test_client.get("/courts/court_antiga").json()
        assert quadra["owner_id"] == "user_owner"


def test_criar_estabelecimento_sem_token_retorna_401(cliente):
    resposta = _criar_estabelecimento(cliente, headers={})

    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_criar_estabelecimento_com_player_retorna_403(cliente):
    resposta = _criar_estabelecimento(cliente, headers=_auth("PLAYER"))

    assert resposta.status_code == 403


def test_criar_estabelecimento_com_owner_retorna_201(cliente):
    resposta = _criar_estabelecimento(cliente, headers=_auth("OWNER", "user_1"))

    assert resposta.status_code == 201
    dados = resposta.json()
    assert dados["id"].startswith("est_")
    assert dados["owner_id"] == "user_1"
    assert dados["courts_count"] == 0

    minhas = cliente.get(
        "/establishments/mine",
        headers=_auth("OWNER", "user_1"),
    )

    assert [item["id"] for item in minhas.json()] == [dados["id"]]


def test_admin_lista_todos_estabelecimentos_mine(cliente):
    resposta = cliente.get(
        "/establishments/mine",
        headers=_auth("ADMIN", "user_admin"),
    )

    assert resposta.status_code == 200
    assert len(resposta.json()) == 2


def test_patch_estabelecimento_exige_dono_ou_admin(cliente):
    criado = _criar_estabelecimento(
        cliente, _auth("OWNER", "user_1")
    ).json()

    outro = cliente.patch(
        f"/establishments/{criado['id']}",
        json={"name": "Outro Nome"},
        headers=_auth("OWNER", "user_2"),
    )
    assert outro.status_code == 403

    dono = cliente.patch(
        f"/establishments/{criado['id']}",
        json={"name": "Arena Renomeada"},
        headers=_auth("OWNER", "user_1"),
    )
    assert dono.status_code == 200
    assert dono.json()["name"] == "Arena Renomeada"

    admin = cliente.patch(
        f"/establishments/{criado['id']}",
        json={"address": "Rua Nova, 20"},
        headers=_auth("ADMIN", "user_admin"),
    )
    assert admin.status_code == 200
    assert admin.json()["address"] == "Rua Nova, 20"


def test_patch_estabelecimento_atualiza_quadras(cliente):
    criado = _criar_estabelecimento(
        cliente, _auth("OWNER", "user_1")
    ).json()
    quadra = _criar_quadra(
        cliente,
        _auth("OWNER", "user_1"),
        criado["id"],
    ).json()

    cliente.patch(
        f"/establishments/{criado['id']}",
        json={"name": "Arena Nova", "address": "Rua Nova, 20"},
        headers=_auth("OWNER", "user_1"),
    )

    atualizada = cliente.get(f"/courts/{quadra['id']}").json()

    assert atualizada["establishment_name"] == "Arena Nova"
    assert atualizada["address"] == "Rua Nova, 20"


def test_delete_estabelecimento_exige_dono_ou_admin(cliente):
    criado = _criar_estabelecimento(
        cliente, _auth("OWNER", "user_1")
    ).json()
    quadra = _criar_quadra(
        cliente,
        _auth("OWNER", "user_1"),
        criado["id"],
    ).json()

    outro = cliente.delete(
        f"/establishments/{criado['id']}",
        headers=_auth("OWNER", "user_2"),
    )
    assert outro.status_code == 403

    dono = cliente.delete(
        f"/establishments/{criado['id']}",
        headers=_auth("OWNER", "user_1"),
    )
    assert dono.status_code == 204
    assert cliente.get(f"/establishments/{criado['id']}").status_code == 404
    assert cliente.get(f"/courts/{quadra['id']}").status_code == 404


def test_delete_quadra_bloqueia_com_slot_futuro(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()
    data = _data_futura()
    _inserir_slot(quadra["id"], data)

    bloqueado = cliente.delete(
        f"/courts/{quadra['id']}",
        headers=headers,
    )

    assert bloqueado.status_code == 409
    assert (
        bloqueado.json()["detail"]
        == "Existem reservas futuras para esta quadra"
    )
    assert cliente.get(f"/courts/{quadra['id']}").status_code == 200

    _remover_slot(quadra["id"], data)

    liberado = cliente.delete(
        f"/courts/{quadra['id']}",
        headers=headers,
    )

    assert liberado.status_code == 204
    assert cliente.get(f"/courts/{quadra['id']}").status_code == 404


def test_delete_estabelecimento_bloqueia_com_slot_futuro(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()
    data = _data_futura()
    _inserir_slot(quadra["id"], data)

    bloqueado = cliente.delete(
        f"/establishments/{estabelecimento['id']}",
        headers=headers,
    )

    assert bloqueado.status_code == 409
    assert (
        bloqueado.json()["detail"]
        == "Existem reservas futuras para este estabelecimento"
    )
    assert (
        cliente.get(f"/establishments/{estabelecimento['id']}").status_code
        == 200
    )

    _remover_slot(quadra["id"], data)

    liberado = cliente.delete(
        f"/establishments/{estabelecimento['id']}",
        headers=headers,
    )

    assert liberado.status_code == 204
    assert (
        cliente.get(f"/establishments/{estabelecimento['id']}").status_code
        == 404
    )
    assert cliente.get(f"/courts/{quadra['id']}").status_code == 404


def test_criar_quadra_exige_dono_do_estabelecimento(cliente):
    criado = _criar_estabelecimento(
        cliente, _auth("OWNER", "user_1")
    ).json()

    sem_token = cliente.post(
        "/courts",
        json={
            "establishment_id": criado["id"],
            "name": "Quadra X",
            "sport": "society",
            "price_per_hour": 90.0,
        },
    )
    assert sem_token.status_code == 401

    outro = _criar_quadra(
        cliente,
        _auth("OWNER", "user_2"),
        criado["id"],
    )
    assert outro.status_code == 403

    dono = _criar_quadra(
        cliente,
        _auth("OWNER", "user_1"),
        criado["id"],
    )
    assert dono.status_code == 201
    dados = dono.json()
    assert dados["name"] == "Quadra 1"
    assert dados["establishment_name"] == criado["name"]
    assert dados["address"] == criado["address"]
    assert dados["owner_id"] == "user_1"


def test_quadra_publica_inclui_owner_id(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()

    assert quadra["owner_id"] == "user_1"
    detalhe = cliente.get(f"/courts/{quadra['id']}").json()
    assert detalhe["owner_id"] == "user_1"

    lista = cliente.get("/courts").json()
    item = next(item for item in lista if item["id"] == quadra["id"])
    assert item["owner_id"] == "user_1"


def test_criar_quadra_em_estabelecimento_inexistente_retorna_404(cliente):
    resposta = _criar_quadra(
        cliente,
        _auth("OWNER", "user_1"),
        "est_inexistente",
    )

    assert resposta.status_code == 404


def test_listar_quadras_com_filtros(cliente):
    headers = _auth("OWNER", "user_1")
    primeira = _criar_estabelecimento(cliente, headers, "Arena 1").json()
    segunda = _criar_estabelecimento(cliente, headers, "Arena 2").json()

    society = _criar_quadra(cliente, headers, primeira["id"], "Society 1").json()
    futsal = cliente.post(
        "/courts",
        json={
            "establishment_id": primeira["id"],
            "name": "Futsal 1",
            "sport": "futsal",
            "price_per_hour": 70.0,
        },
        headers=headers,
    ).json()
    _criar_quadra(cliente, headers, segunda["id"], "Society 2")

    por_estabelecimento = cliente.get(
        f"/courts?establishment_id={primeira['id']}"
    ).json()
    assert {item["id"] for item in por_estabelecimento} == {
        society["id"],
        futsal["id"],
    }

    por_esporte = cliente.get("/courts?sport=futsal").json()
    assert [item["id"] for item in por_esporte] == [futsal["id"]]


def test_patch_e_delete_quadra_exigem_dono_ou_admin(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(cliente, headers, estabelecimento["id"]).json()

    outro = cliente.patch(
        f"/courts/{quadra['id']}",
        json={"price_per_hour": 50.0},
        headers=_auth("OWNER", "user_2"),
    )
    assert outro.status_code == 403

    dono = cliente.patch(
        f"/courts/{quadra['id']}",
        json={"name": "Quadra Nova", "price_per_hour": 90.0},
        headers=headers,
    )
    assert dono.status_code == 200
    assert dono.json()["name"] == "Quadra Nova"
    assert dono.json()["price_per_hour"] == 90.0

    outro_delete = cliente.delete(
        f"/courts/{quadra['id']}",
        headers=_auth("OWNER", "user_2"),
    )
    assert outro_delete.status_code == 403

    admin_delete = cliente.delete(
        f"/courts/{quadra['id']}",
        headers=_auth("ADMIN", "user_admin"),
    )
    assert admin_delete.status_code == 204
    assert cliente.get(f"/courts/{quadra['id']}").status_code == 404


def test_grade_sem_configuracao_retorna_dias_nulos(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(cliente, headers, estabelecimento["id"]).json()

    resposta = cliente.get(f"/courts/{quadra['id']}/schedule")

    assert resposta.status_code == 200
    weekly = resposta.json()["weekly"]
    assert set(weekly) == {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
    assert all(valor is None for valor in weekly.values())


def test_put_grade_exige_dono_ou_admin(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(cliente, headers, estabelecimento["id"]).json()
    corpo = {
        "weekly": {
            "mon": {"open": "08:00", "close": "10:00", "slot_minutes": 60}
        }
    }

    outro = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json=corpo,
        headers=_auth("OWNER", "user_2"),
    )
    assert outro.status_code == 403

    dono = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json=corpo,
        headers=headers,
    )
    assert dono.status_code == 200

    publica = cliente.get(f"/courts/{quadra['id']}/schedule")

    assert publica.status_code == 200
    assert publica.json()["weekly"]["mon"] == {
        "open": "08:00",
        "close": "10:00",
        "slot_minutes": 60,
    }


def test_put_grade_invalida_retorna_400(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(cliente, headers, estabelecimento["id"]).json()

    resposta = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json={
            "weekly": {
                "mon": {"open": "10:00", "close": "08:00", "slot_minutes": 60}
            }
        },
        headers=headers,
    )

    assert resposta.status_code == 400


@pytest.mark.parametrize(
    "config",
    [
        None,
        {"open": "10:00", "close": "12:00", "slot_minutes": 60},
        {"open": "08:00", "close": "12:00", "slot_minutes": 30},
        {"open": "08:30", "close": "12:00", "slot_minutes": 60},
    ],
)
def test_put_grade_bloqueia_slot_futuro_incompativel(cliente, config):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()
    data = _data_futura()
    dia = _dia_semana(data)
    _inserir_slot(quadra["id"], data, "09:00", "10:00")

    resposta = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json={"weekly": {dia: config}},
        headers=headers,
    )

    assert resposta.status_code == 409
    assert f"{data} 09:00-10:00" in resposta.json()["detail"]

    grade = cliente.get(f"/courts/{quadra['id']}/schedule").json()
    assert grade["weekly"][dia] is None


def test_put_grade_mostra_ate_tres_exemplos_de_conflito(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()
    data = _data_futura()
    dia = _dia_semana(data)
    for hora in ("08:00", "09:00", "10:00", "11:00"):
        fim = f"{int(hora[:2]) + 1:02d}:00"
        _inserir_slot(quadra["id"], data, hora, fim)

    resposta = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json={"weekly": {dia: None}},
        headers=headers,
    )

    assert resposta.status_code == 409
    assert resposta.json()["detail"].count(f"{data} ") == 3


def test_put_grade_compativel_com_slot_futuro_permitida(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(
        cliente,
        headers,
        estabelecimento["id"],
    ).json()
    data = _data_futura()
    dia = _dia_semana(data)
    _inserir_slot(quadra["id"], data, "09:00", "10:00")
    config = {"open": "08:00", "close": "12:00", "slot_minutes": 60}

    resposta = cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json={"weekly": {dia: config}},
        headers=headers,
    )

    assert resposta.status_code == 200
    assert resposta.json()["weekly"][dia] == config


def test_availability_calcula_slots_e_ocupacao(cliente):
    headers = _auth("OWNER", "user_1")
    estabelecimento = _criar_estabelecimento(cliente, headers).json()
    quadra = _criar_quadra(cliente, headers, estabelecimento["id"]).json()

    sem_grade = cliente.get(
        f"/courts/{quadra['id']}/availability?date={DATA_SEGUNDA}"
    )
    assert sem_grade.status_code == 200
    assert sem_grade.json()["slots"] == []

    cliente.put(
        f"/courts/{quadra['id']}/schedule",
        json={
            "weekly": {
                "mon": {
                    "open": "08:00",
                    "close": "10:00",
                    "slot_minutes": 60,
                }
            }
        },
        headers=headers,
    )

    livres = cliente.get(
        f"/courts/{quadra['id']}/availability?date={DATA_SEGUNDA}"
    ).json()

    assert livres["slots"] == [
        {
            "start": "08:00",
            "end": "09:00",
            "available": True,
            "match_id": None,
        },
        {
            "start": "09:00",
            "end": "10:00",
            "available": True,
            "match_id": None,
        },
    ]

    tabela = boto3.client(
        "dynamodb",
        region_name=os.environ["AWS_REGION"],
    )
    tabela.put_item(
        TableName=os.environ["DYNAMODB_TABLE"],
        Item={
            "PK": {"S": f"COURT#{quadra['id']}"},
            "SK": {"S": f"SLOT#{DATA_SEGUNDA}#08:00"},
            "match_id": {"S": "match_12345678"},
        },
    )

    ocupados = cliente.get(
        f"/courts/{quadra['id']}/availability?date={DATA_SEGUNDA}"
    ).json()

    assert ocupados["slots"][0] == {
        "start": "08:00",
        "end": "09:00",
        "available": False,
        "match_id": "match_12345678",
    }
    assert ocupados["slots"][1]["available"] is True

    outro_dia = cliente.get(
        f"/courts/{quadra['id']}/availability?date=2026-12-08"
    ).json()
    assert outro_dia["slots"] == []

    invalida = cliente.get(
        f"/courts/{quadra['id']}/availability?date=invalida"
    )
    assert invalida.status_code == 400


def test_availability_de_quadra_inexistente_retorna_404(cliente):
    resposta = cliente.get(
        f"/courts/court_inexistente/availability?date={DATA_SEGUNDA}"
    )

    assert resposta.status_code == 404


def test_token_com_versao_antiga_retorna_401(cliente):
    from app import persistence

    persistence.obter_tabela().put_item(
        Item={
            "PK": "USER#user_1",
            "SK": "PROFILE",
            "token_version": 1,
        }
    )

    resposta = cliente.get("/establishments/mine", headers=_auth())

    assert resposta.status_code == 401
