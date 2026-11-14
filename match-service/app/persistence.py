import json
import os
from pathlib import Path


def _estado_vazio():
    return {
        "version": 0,
        "term": 0,
        "matches": {},
        "idempotency": {},
    }


def _estado_valido(estado):
    return (
        isinstance(estado, dict)
        and isinstance(estado.get("version"), int)
        and isinstance(estado.get("term"), int)
        and isinstance(estado.get("matches"), dict)
        and isinstance(estado.get("idempotency"), dict)
    )


def _ler_arquivo(caminho):
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            estado = json.load(arquivo)
    except (OSError, json.JSONDecodeError):
        return None

    if not _estado_valido(estado):
        return None
    return estado


def carregar_estado(caminho):
    estado = _ler_arquivo(caminho)
    if estado is not None:
        return estado

    estado_backup = _ler_arquivo(f"{caminho}.bak")
    if estado_backup is not None:
        return estado_backup

    return _estado_vazio()


def salvar_estado(caminho, versao, termo, partidas, idempotencia=None):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    estado = {
        "version": versao,
        "term": termo,
        "matches": partidas,
        "idempotency": idempotencia or {},
    }

    temporario = Path(f"{caminho}.tmp")
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(estado, arquivo, ensure_ascii=False, indent=2)
        arquivo.flush()
        os.fsync(arquivo.fileno())

    if caminho.exists():
        os.replace(caminho, f"{caminho}.bak")

    os.replace(temporario, caminho)
