import json
import os
from pathlib import Path


def _ler_arquivo(caminho):
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            quadras = json.load(arquivo)
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(quadras, dict):
        return None
    return quadras


def carregar_quadras(caminho):
    quadras = _ler_arquivo(caminho)
    if quadras is not None:
        return quadras

    quadras_backup = _ler_arquivo(f"{caminho}.bak")
    if quadras_backup is not None:
        return quadras_backup

    return {}


def salvar_quadras(caminho, quadras):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    temporario = Path(f"{caminho}.tmp")
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(quadras, arquivo, ensure_ascii=False, indent=2)
        arquivo.flush()
        os.fsync(arquivo.fileno())

    if caminho.exists():
        os.replace(caminho, f"{caminho}.bak")

    os.replace(temporario, caminho)
