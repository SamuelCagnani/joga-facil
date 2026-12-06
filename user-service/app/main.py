import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr

from app import oauth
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
    atualizar_perfil,
    buscar_por_email,
    buscar_por_id,
    contar_usuarios,
    criar_usuario,
    listar_usuarios,
)
from app.observability import (
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)

SEEDS = [
    ("user_admin", "ADMIN", "SEED_ADMIN_EMAIL", "SEED_ADMIN_PASSWORD"),
    ("user_owner", "OWNER", "SEED_OWNER_EMAIL", "SEED_OWNER_PASSWORD"),
    (
        "user_organizer",
        "ORGANIZER",
        "SEED_ORGANIZER_EMAIL",
        "SEED_ORGANIZER_PASSWORD",
    ),
    ("user_player", "PLAYER", "SEED_PLAYER_EMAIL", "SEED_PLAYER_PASSWORD"),
]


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
    dados = senha.encode("utf-8")
    if len(dados) < 8:
        raise HTTPException(400, "Senha deve ter pelo menos 8 bytes")
    if len(dados) > 72:
        raise HTTPException(400, "Senha deve ter no maximo 72 bytes")


def _semear_usuarios():
    for user_id, papel, email_env, senha_env in SEEDS:
        email = os.getenv(email_env)
        senha = os.getenv(senha_env)
        if not email or not senha:
            continue
        if buscar_por_id(user_id) is not None:
            continue
        if buscar_por_email(email) is not None:
            continue
        criar_usuario(
            email,
            papel.title(),
            hash_senha(senha),
            papel,
            user_id=user_id,
        )


class RegisterIn(BaseModel):
    email: EmailStr
    name: str
    password: str
    role: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RoleIn(BaseModel):
    role: str


class PerfilIn(BaseModel):
    name: str | None = None
    password: str | None = None


class OAuthExchangeIn(BaseModel):
    code: str


def criar_app(jwt_secret=None):
    segredo = jwt_secret or carregar_segredo()

    configurar_logs("user-service", "user-service")

    @asynccontextmanager
    async def lifespan(app):
        _semear_usuarios()
        yield

    app = FastAPI(title="JogaFacil - User Service", lifespan=lifespan)
    app.add_middleware(
        MetricsMiddleware,
        service="user-service",
        node="user-service",
    )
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

        usuario = buscar_por_id(dados["sub"])
        versao = usuario.get("token_version", 0) if usuario else None
        if usuario is None or dados.get("ver", 0) != versao:
            raise HTTPException(
                401,
                "Sessao expirada",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return {
            "sub": usuario["id"],
            "email": usuario["email"],
            "name": usuario["name"],
            "role": usuario["role"],
            "ver": versao,
        }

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
            "users_count": contar_usuarios(),
        }

    @app.get("/metrics")
    def metrics():
        return resposta_metricas()

    @app.post("/auth/register", status_code=201)
    def registrar(body: RegisterIn):
        _validar_senha(body.password)
        papel = (body.role or "PLAYER").upper()
        if papel not in ("PLAYER", "OWNER"):
            raise HTTPException(400, "Papel invalido")

        try:
            usuario = criar_usuario(
                body.email,
                body.name,
                hash_senha(body.password),
                papel,
            )
        except EmailJaExiste:
            raise HTTPException(409, "Email ja cadastrado")
        return _resposta_autenticacao(usuario)

    @app.post("/auth/login")
    def login(body: LoginIn):
        usuario = buscar_por_email(body.email)
        if usuario is None:
            raise HTTPException(401, "Email ou senha invalidos")
        if not usuario.get("password_hash"):
            raise HTTPException(
                401, "Use o login com Google para esta conta"
            )
        if not verificar_senha(body.password, usuario["password_hash"]):
            raise HTTPException(401, "Email ou senha invalidos")
        return _resposta_autenticacao(usuario)

    @app.get("/auth/me")
    def meu_usuario(usuario=Depends(usuario_atual)):
        return _usuario_publico(buscar_por_id(usuario["sub"]))

    @app.patch("/auth/me")
    def atualizar_meu_usuario(
        body: PerfilIn,
        usuario=Depends(usuario_atual),
    ):
        if body.name is None and body.password is None:
            raise HTTPException(400, "Informe ao menos um campo")

        nome = None
        if body.name is not None:
            nome = body.name.strip()
            if not nome:
                raise HTTPException(400, "Nome nao pode ser vazio")

        senha_hash = None
        if body.password is not None:
            _validar_senha(body.password)
            senha_hash = hash_senha(body.password)

        atualizado = atualizar_perfil(
            usuario["sub"],
            name=nome,
            password_hash=senha_hash,
        )
        if atualizado is None:
            raise HTTPException(
                401,
                "Sessao expirada",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return _resposta_autenticacao(atualizado)

    @app.get("/auth/oauth/config")
    def oauth_config():
        return {"google": oauth.configurado()}

    @app.get("/auth/google/start")
    def google_start(role: str = "PLAYER"):
        if not oauth.configurado():
            raise HTTPException(503, "OAuth Google nao configurado")

        try:
            url, state = oauth.iniciar_google(role)
        except ValueError:
            raise HTTPException(400, "Papel invalido")

        resposta = RedirectResponse(url, status_code=302)
        resposta.set_cookie(
            oauth.STATE_COOKIE,
            state,
            max_age=oauth.STATE_TTL,
            httponly=True,
            secure=oauth.cookie_secure(),
            samesite="lax",
            path="/api/auth/google",
        )
        return resposta

    @app.get("/auth/google/callback")
    def google_callback(
        request: Request,
        code: str = None,
        state: str = None,
        error: str = None,
    ):
        if error:
            return RedirectResponse(
                oauth.url_erro(error),
                status_code=302,
            )

        cookie = request.cookies.get(oauth.STATE_COOKIE)
        resultado = oauth.processar_callback(code, state, cookie)
        if resultado.get("error"):
            destino = oauth.url_erro(resultado["error"])
        else:
            destino = oauth.url_sucesso(resultado["code"])

        resposta = RedirectResponse(destino, status_code=302)
        resposta.delete_cookie(
            oauth.STATE_COOKIE,
            path="/api/auth/google",
        )
        return resposta

    @app.post("/auth/oauth/exchange")
    def oauth_exchange(body: OAuthExchangeIn):
        usuario = oauth.trocar_codigo_oauth(body.code)
        if usuario is None:
            raise HTTPException(400, "Codigo invalido ou expirado")
        return _resposta_autenticacao(usuario)

    @app.get("/users")
    def usuarios(usuario=Depends(exigir_admin)):
        return [_usuario_publico(item) for item in listar_usuarios()]

    @app.patch("/users/{user_id}/role")
    def alterar_papel(
        user_id: str,
        body: RoleIn,
        usuario=Depends(exigir_admin),
    ):
        papel = body.role.upper()
        if papel not in PAPEIS:
            raise HTTPException(400, "Papel invalido")
        if user_id == usuario["sub"] and papel != "ADMIN":
            raise HTTPException(400, "Admin nao pode remover o proprio papel")

        atualizado = atualizar_papel(user_id, papel)
        if atualizado is None:
            raise HTTPException(404, "Usuario nao encontrado")
        return _usuario_publico(atualizado)

    return app


app = criar_app()
