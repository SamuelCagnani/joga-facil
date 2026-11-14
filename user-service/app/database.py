import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class EmailJaExiste(Exception):
    pass


def _conectar(caminho):
    conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    return conexao


def _normalizar_email(email):
    return email.strip().lower()


def inicializar_banco(caminho):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with _conectar(caminho) as conexao:
        conexao.execute("PRAGMA journal_mode=WAL")
        conexao.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def criar_usuario(caminho, email, name, password_hash, role):
    usuario = {
        "id": f"user_{uuid4().hex[:8]}",
        "email": _normalizar_email(email),
        "name": name.strip(),
        "password_hash": password_hash,
        "role": role,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    try:
        with _conectar(caminho) as conexao:
            conexao.execute(
                """
                INSERT INTO users
                    (id, email, name, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    usuario["id"],
                    usuario["email"],
                    usuario["name"],
                    usuario["password_hash"],
                    usuario["role"],
                    usuario["created_at"],
                ),
            )
    except sqlite3.IntegrityError as erro:
        raise EmailJaExiste("email ja cadastrado") from erro

    return usuario


def buscar_por_email(caminho, email):
    with _conectar(caminho) as conexao:
        linha = conexao.execute(
            "SELECT * FROM users WHERE email = ?",
            (_normalizar_email(email),),
        ).fetchone()
    return dict(linha) if linha is not None else None


def buscar_por_id(caminho, user_id):
    with _conectar(caminho) as conexao:
        linha = conexao.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(linha) if linha is not None else None


def listar_usuarios(caminho):
    with _conectar(caminho) as conexao:
        linhas = conexao.execute(
            "SELECT * FROM users ORDER BY created_at, email"
        ).fetchall()
    return [dict(linha) for linha in linhas]


def atualizar_papel(caminho, user_id, role):
    with _conectar(caminho) as conexao:
        alteradas = conexao.execute(
            "UPDATE users SET role = ? WHERE id = ?",
            (role, user_id),
        ).rowcount

    if alteradas == 0:
        return None
    return buscar_por_id(caminho, user_id)


def contar_usuarios(caminho):
    with _conectar(caminho) as conexao:
        linha = conexao.execute("SELECT COUNT(*) AS total FROM users").fetchone()
    return linha["total"]
