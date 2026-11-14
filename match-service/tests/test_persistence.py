import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.persistence import carregar_estado, salvar_estado


def test_salvar_e_carregar_estado(tmp_path):
    caminho = tmp_path / "state.json"
    partidas = {"match_1": {"id": "match_1", "title": "Pelada"}}
    idempotencia = {"chave-1": "match_1"}

    salvar_estado(
        caminho,
        versao=3,
        termo=2,
        partidas=partidas,
        idempotencia=idempotencia,
    )
    estado = carregar_estado(caminho)

    assert estado == {
        "version": 3,
        "term": 2,
        "matches": partidas,
        "idempotency": idempotencia,
    }


def test_carregar_arquivo_inexistente_retorna_estado_vazio(tmp_path):
    estado = carregar_estado(tmp_path / "nao_existe.json")

    assert estado == {
        "version": 0,
        "term": 0,
        "matches": {},
        "idempotency": {},
    }


def test_carregar_arquivo_corrompido_retorna_estado_vazio(tmp_path):
    caminho = tmp_path / "state.json"
    caminho.write_text("{invalido", encoding="utf-8")

    estado = carregar_estado(caminho)

    assert estado == {
        "version": 0,
        "term": 0,
        "matches": {},
        "idempotency": {},
    }


def test_carregar_usa_backup_quando_principal_esta_corrompido(tmp_path):
    caminho = tmp_path / "state.json"
    salvar_estado(caminho, versao=1, termo=1, partidas={"a": {"id": "a"}})
    salvar_estado(caminho, versao=2, termo=2, partidas={"b": {"id": "b"}})
    caminho.write_text("{invalido", encoding="utf-8")

    estado = carregar_estado(caminho)

    assert estado["version"] == 1
    assert estado["matches"] == {"a": {"id": "a"}}


def test_salvar_cria_backup_do_estado_anterior(tmp_path):
    caminho = tmp_path / "state.json"
    salvar_estado(caminho, versao=1, termo=1, partidas={"a": {"id": "a"}})
    salvar_estado(caminho, versao=2, termo=1, partidas={"b": {"id": "b"}})

    backup = tmp_path / "state.json.bak"

    assert backup.exists()
    assert json.loads(backup.read_text(encoding="utf-8"))["version"] == 1


def test_salvar_nao_deixa_arquivo_temporario(tmp_path):
    caminho = tmp_path / "state.json"

    salvar_estado(caminho, versao=1, termo=1, partidas={"a": {"id": "a"}})

    assert not (tmp_path / "state.json.tmp").exists()
