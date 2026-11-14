import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, EmailStr

from app.auth import (
    PAPEIS,
    TokenInvalido,
    criar_token,
    hash_senha,
    validar_token,
    verificar_senha,
)
from app.database import (
    EmailJaExiste,
    atualizar_papel,
    buscar_por_email,
    buscar_por_id,
    contar_usuarios,
    criar_usuario,
    inicializar_banco,
    listar_usuarios,
)
from app.observability import (
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)

DB_PATH_PADRAO = os.getenv("DB_PATH", "/data/users.db")


def carregar_segredo():
    segredo = os.getenv("JWT_SECRET")
    if segredo:
        return segredo

    caminho = Path("/run/secrets/jwt_secret")
    if caminho.exists():
        return caminho.read_text(encoding="utf-8").strip()

    return secrets.token_hex(32)


def _usuario_publico(usuario):
    return {
        "id": usuario["id"],
        "email": usuario["email"],
        "name": usuario["name"],
        "role": usuario["role"],
        "created_at": usuario["created_at"],
    }


def _validar_senha(senha):
    if len(senha) < 8:
        raise HTTPException(400, "Senha deve ter pelo menos 8 caracteres")
    if len(senha.encode("utf-8")) > 72:
        raise HTTPException(400, "Senha deve ter no maximo 72 bytes")


def _semear_usuarios(db_path):
    seeds = [
        ("ADMIN", "SEED_ADMIN_EMAIL", "SEED_ADMIN_PASSWORD"),
        ("OWNER", "SEED_OWNER_EMAIL", "SEED_OWNER_PASSWORD"),
        ("ORGANIZER", "SEED_ORGANIZER_EMAIL", "SEED_ORGANIZER_PASSWORD"),
        ("PLAYER", "SEED_PLAYER_EMAIL", "SEED_PLAYER_PASSWORD"),
    ]

    for papel, email_env, senha_env in seeds:
        email = os.getenv(email_env)
        senha = os.getenv(senha_env)
        if not email or not senha:
            continue
        if buscar_por_email(db_path, email) is not None:
            continue
        criar_usuario(
            db_path,
            email,
            papel.title(),
            hash_senha(senha),
            papel,
        )


class RegisterIn(BaseModel):
    email: EmailStr
    name: str
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RoleIn(BaseModel):
    role: str


def criar_app(db_path=None, jwt_secret=None):
    db_path = Path(db_path or DB_PATH_PADRAO)
    segredo = jwt_secret or carregar_segredo()

    configurar_logs("user-service", "user-service")

    @asynccontextmanager
    async def lifespan(app):
        inicializar_banco(db_path)
        _semear_usuarios(db_path)
        yield

    app = FastAPI(title="JogaFacil - User Service", lifespan=lifespan)
    app.add_middleware(
        MetricsMiddleware,
        service="user-service",
        node="user-service",
    )
    app.state.db_path = db_path
    app.state.jwt_secret = segredo

    def usuario_atual(request: Request, authorization: str = Header(None)):
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                401,
                "Token ausente",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = authorization[len("Bearer "):].strip()

        try:
            dados = validar_token(token, request.app.state.jwt_secret)
        except TokenInvalido:
            raise HTTPException(
                401,
                "Token invalido",
                headers={"WWW-Authenticate": "Bearer"},
            )

        usuario = buscar_por_id(request.app.state.db_path, dados["sub"])
        if usuario is None:
            raise HTTPException(
                401,
                "Usuario nao encontrado",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return usuario

    def exigir_admin(usuario=Depends(usuario_atual)):
        if usuario["role"] != "ADMIN":
            raise HTTPException(403, "Permissao insuficiente")
        return usuario

    def _resposta_autenticacao(usuario):
        return {
            "token": criar_token(usuario, segredo),
            "token_type": "bearer",
            "user": _usuario_publico(usuario),
        }

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": "user-service",
            "users_count": contar_usuarios(db_path),
        }

    @app.get("/metrics")
    def metrics():
        return resposta_metricas()

    @app.post("/auth/register", status_code=201)
    def registrar(body: RegisterIn):
        _validar_senha(body.password)
        try:
            usuario = criar_usuario(
                db_path,
                body.email,
                body.name,
                hash_senha(body.password),
                "PLAYER",
            )
        except EmailJaExiste:
            raise HTTPException(409, "Email ja cadastrado")
        return _resposta_autenticacao(usuario)

    @app.post("/auth/login")
    def login(body: LoginIn):
        usuario = buscar_por_email(db_path, body.email)
        if usuario is None or not verificar_senha(
            body.password, usuario["password_hash"]
        ):
            raise HTTPException(401, "Email ou senha invalidos")
        return _resposta_autenticacao(usuario)

    @app.get("/auth/me")
    def meu_usuario(usuario=Depends(usuario_atual)):
        return _usuario_publico(usuario)

    @app.get("/users")
    def usuarios(usuario=Depends(exigir_admin)):
        return [_usuario_publico(item) for item in listar_usuarios(db_path)]

    @app.patch("/users/{user_id}/role")
    def alterar_papel(
        user_id: str,
        body: RoleIn,
        usuario=Depends(exigir_admin),
    ):
        papel = body.role.upper()
        if papel not in PAPEIS:
            raise HTTPException(400, "Papel invalido")
        if user_id == usuario["id"] and papel != "ADMIN":
            raise HTTPException(400, "Admin nao pode remover o proprio papel")

        atualizado = atualizar_papel(db_path, user_id, papel)
        if atualizado is None:
            raise HTTPException(404, "Usuario nao encontrado")
        return _usuario_publico(atualizado)

    return app


app = criar_app()
