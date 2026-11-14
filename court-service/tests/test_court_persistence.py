import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.persistence import carregar_quadras, salvar_quadras


def test_salvar_e_carregar_quadras(tmp_path):
    caminho = tmp_path / "courts.json"
    quadras = {
        "court_1": {
            "id": "court_1",
            "name": "Arena Central",
            "address": "Rua A",
            "price_per_hour": 100,
        }
    }

    salvar_quadras(caminho, quadras)

    assert carregar_quadras(caminho) == quadras


def test_carregar_arquivo_inexistente_retorna_vazio(tmp_path):
    assert carregar_quadras(tmp_path / "nao_existe.json") == {}


def test_carregar_arquivo_corrompido_retorna_vazio(tmp_path):
    caminho = tmp_path / "courts.json"
    caminho.write_text("{invalido", encoding="utf-8")

    assert carregar_quadras(caminho) == {}


def test_carregar_usa_backup_quando_principal_esta_corrompido(tmp_path):
    caminho = tmp_path / "courts.json"
    salvar_quadras(caminho, {"court_1": {"id": "court_1"}})
    salvar_quadras(caminho, {"court_2": {"id": "court_2"}})
    caminho.write_text("{invalido", encoding="utf-8")

    quadras = carregar_quadras(caminho)

    assert quadras == {"court_1": {"id": "court_1"}}


def test_salvar_cria_backup_e_nao_deixa_temporario(tmp_path):
    caminho = tmp_path / "courts.json"
    salvar_quadras(caminho, {"court_1": {"id": "court_1"}})
    salvar_quadras(caminho, {"court_2": {"id": "court_2"}})

    backup = tmp_path / "courts.json.bak"

    assert backup.exists()
    assert json.loads(backup.read_text(encoding="utf-8")) == {
        "court_1": {"id": "court_1"}
    }
    assert not (tmp_path / "courts.json.tmp").exists()
