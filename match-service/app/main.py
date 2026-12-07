import os
from contextlib import asynccontextmanager
from datetime import date as date_type

import requests
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app import persistence
from app.cluster import Cluster, State, parse_peers, to_minutes
from app.observability import (
    RESERVATION_CONFLICTS,
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)
from app.resilience import (
    CircuitBreaker,
    CircuitoAberto,
    requisicao_com_retry,
)
from app.security import (
    TokenInvalido,
    carregar_segredo,
    carregar_token_interno,
    token_interno_valido,
    validar_token,
    versao_valida,
)

NODE_ID = int(os.getenv("NODE_ID", "1"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "match-service")
COURT_SERVICE_URL = os.getenv("COURT_SERVICE_URL", "http://localhost:8001")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8005")
ADVERTISE_URL = os.getenv("ADVERTISE_URL", "http://localhost:8002")
PEERS_RAW = os.getenv(
    "PEERS", "1@localhost:8002,2@localhost:8003,3@localhost:8004"
)
JWT_SECRET = carregar_segredo()
INTERNAL_TOKEN = carregar_token_interno()

state = State()
cluster = Cluster(
    node_id=NODE_ID,
    peers=parse_peers(PEERS_RAW),
    state=state,
    internal_token=INTERNAL_TOKEN,
)

court_breaker = CircuitBreaker(falhas_limite=3, tempo_recuperacao=10)


@asynccontextmanager
async def lifespan(app):
    cluster.start()
    yield


logger = configurar_logs(SERVICE_NAME, f"match-{NODE_ID}")

app = FastAPI(title="JogaFacil - Match Service", lifespan=lifespan)
app.add_middleware(
    MetricsMiddleware,
    service=SERVICE_NAME,
    node=f"match-{NODE_ID}",
)


class MatchIn(BaseModel):
    court_id: str
    title: str
    date: str
    start_time: str
    end_time: str
    max_players: int = 12
    price_per_player: float = 0


class ElectionIn(BaseModel):
    node_id: int


class CoordinatorIn(BaseModel):
    leader_id: int
    version: int = 0
    term: int = 0


class HeartbeatIn(BaseModel):
    leader_id: int
    version: int = 0
    term: int = 0


class PrepareIn(BaseModel):
    leader_id: int
    term: int = 0
    version: int
    matches: dict


class CommitIn(BaseModel):
    leader_id: int
    term: int = 0
    version: int


class AbortIn(BaseModel):
    leader_id: int
    term: int = 0
    version: int


class LagIn(BaseModel):
    enabled: bool


def usuario_atual(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Token ausente",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization[len("Bearer "):].strip()

    try:
        usuario = validar_token(token, JWT_SECRET)
    except TokenInvalido:
        raise HTTPException(
            status_code=401,
            detail="Token invalido",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not versao_valida(usuario):
        raise HTTPException(
            status_code=401,
            detail="Sessao expirada",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return usuario


def exigir_papeis(*papeis):
    def dependencia(usuario=Depends(usuario_atual)):
        if usuario.get("role") not in papeis:
            raise HTTPException(
                status_code=403,
                detail="Permissao insuficiente",
            )
        return usuario

    return dependencia


def verificar_token_interno(x_internal_token: str = Header(None)):
    if not token_interno_valido(x_internal_token, INTERNAL_TOKEN):
        raise HTTPException(
            status_code=401,
            detail="Token interno invalido",
        )


def _usuario_normalizado(usuario):
    email = usuario.get("email", "")
    return {
        "id": usuario["sub"],
        "name": usuario.get("name") or email or usuario["sub"],
        "email": email,
    }


def _dados_evento(item, player_email=None, player_name=None):
    dados = persistence.publico(item)
    dados["organizer_email"] = item.get("organizer_email")
    if player_email:
        dados["player_email"] = player_email
    if player_name:
        dados["player_name"] = player_name
    return {
        chave: valor
        for chave, valor in dados.items()
        if valor is not None
    }


def _total_partidas():
    try:
        return persistence.contar_partidas()
    except Exception:
        return 0


DIAS_SEMANA = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _validar_grade(court_id, data, inicio, fim):
    try:
        dia = DIAS_SEMANA[date_type.fromisoformat(data).weekday()]
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Data invalida (use YYYY-MM-DD)"
        )

    try:
        resposta = requisicao_com_retry(
            "GET",
            f"{COURT_SERVICE_URL}/courts/{court_id}/schedule",
            tentativas=2,
            timeout=3,
            breaker=court_breaker,
        )
    except (CircuitoAberto, requests.exceptions.RequestException):
        return

    if resposta.status_code != 200:
        return

    weekly = resposta.json().get("weekly") or {}
    if not weekly:
        return

    config = weekly.get(dia)
    if not config:
        raise HTTPException(
            status_code=400, detail="Quadra fechada nesse dia"
        )

    abertura = to_minutes(config["open"])
    fechamento = to_minutes(config["close"])
    slot = int(config["slot_minutes"])

    if inicio < abertura or fim > fechamento:
        raise HTTPException(
            status_code=400, detail="Horario fora da grade da quadra"
        )
    if fim - inicio != slot or (inicio - abertura) % slot != 0:
        raise HTTPException(
            status_code=400,
            detail="Horario deve coincidir com um slot da grade",
        )


def _pode_cancelar(item, usuario):
    if usuario.get("role") == "ADMIN":
        return True
    if item.get("organizer_id") == usuario["sub"]:
        return True
    if item.get("court_owner_id"):
        return item.get("court_owner_id") == usuario["sub"]

    try:
        resposta = requisicao_com_retry(
            "GET",
            f"{COURT_SERVICE_URL}/courts/{item['court_id']}",
            tentativas=2,
            timeout=3,
            breaker=court_breaker,
        )
    except (CircuitoAberto, requests.exceptions.RequestException):
        return False

    if resposta.status_code != 200:
        return False

    return resposta.json().get("owner_id") == usuario["sub"]


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "node_id": NODE_ID,
        "role": cluster.role(),
        "term": state.term,
        "version": state.version,
    }


@app.get("/metrics")
def metrics():
    return resposta_metricas(
        SERVICE_NAME,
        f"match-{NODE_ID}",
        state=state,
        cluster=cluster,
        breaker=court_breaker,
    )


@app.get("/cluster/status")
def cluster_status():
    return {
        "node_id": NODE_ID,
        "instance": f"match-{NODE_ID}",
        "role": cluster.role(),
        "leader_id": cluster.leader_id,
        "leader": (
            f"match-{cluster.leader_id}"
            if cluster.leader_id is not None
            else None
        ),
        "term": state.term,
        "version": state.version,
        "matches_count": _total_partidas(),
        "replication_paused": state.replication_paused,
        "pending_version": (
            cluster.pending["version"] if cluster.pending else None
        ),
        "peers": [f"match-{peer_id}" for peer_id in sorted(cluster.peers)],
    }


@app.get("/naming")
def naming():
    return {
        "cluster": "jogafacil",
        "service": SERVICE_NAME,
        "instance": {
            "name": f"match-{NODE_ID}",
            "node_id": NODE_ID,
            "address": ADVERTISE_URL,
        },
        "leader": (
            {
                "name": f"match-{cluster.leader_id}",
                "node_id": cluster.leader_id,
            }
            if cluster.leader_id is not None
            else None
        ),
        "services": {
            "court-service": COURT_SERVICE_URL,
            "user-service": USER_SERVICE_URL,
            "match-service": [
                f"http://match-{peer_id}:8002"
                for peer_id in sorted(cluster.peers)
            ],
        },
        "resource_id_patterns": {
            "court": "court_<8 hex>",
            "match": "match_<8 hex>",
        },
    }


@app.post("/matches", status_code=201)
def create_match(
    body: MatchIn,
    request: Request,
    usuario=Depends(
        exigir_papeis("PLAYER", "ORGANIZER", "OWNER", "ADMIN")
    ),
):
    chave = request.headers.get("Idempotency-Key")

    try:
        resposta = requisicao_com_retry(
            "GET",
            f"{COURT_SERVICE_URL}/courts/{body.court_id}",
            tentativas=3,
            timeout=5,
            breaker=court_breaker,
        )
    except CircuitoAberto:
        raise HTTPException(
            status_code=503,
            detail="Circuito aberto para o court-service",
        )
    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503, detail="court-service indisponivel"
        )

    if resposta.status_code == 404:
        raise HTTPException(
            status_code=400, detail="Quadra nao encontrada no court-service"
        )

    quadra = resposta.json()

    try:
        inicio = to_minutes(body.start_time)
        fim = to_minutes(body.end_time)
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Horario invalido (use HH:MM)"
        )

    if fim <= inicio:
        raise HTTPException(
            status_code=400,
            detail="Horario final deve ser maior que o inicial",
        )

    _validar_grade(body.court_id, body.date, inicio, fim)

    if body.max_players < 1:
        raise HTTPException(
            status_code=400,
            detail="max_players deve ser maior que zero",
        )

    dados = {
        "court_id": quadra.get("id", body.court_id),
        "court_name": quadra.get("name", ""),
        "establishment_name": quadra.get("establishment_name", ""),
        "court_owner_id": quadra.get("owner_id"),
        "title": body.title,
        "date": body.date,
        "start_time": body.start_time,
        "end_time": body.end_time,
        "max_players": body.max_players,
        "price_per_player": body.price_per_player,
    }

    try:
        item, replay = persistence.criar_partida(
            dados,
            _usuario_normalizado(usuario),
            chave,
        )
    except persistence.Conflito as erro:
        RESERVATION_CONFLICTS.labels(
            SERVICE_NAME,
            f"match-{NODE_ID}",
        ).inc()
        raise HTTPException(status_code=409, detail=str(erro))

    partida = persistence.publico(item)

    if replay:
        return JSONResponse(
            status_code=200,
            content=partida,
            headers={"Idempotent-Replay": "true"},
        )

    persistence.publicar_evento(
        "MATCH_CREATED", _dados_evento(item)
    )
    if partida["status"] == "FULL":
        persistence.publicar_evento("MATCH_FULL", _dados_evento(item))

    return JSONResponse(status_code=201, content=partida)


@app.get("/matches")
def list_matches(
    response: Response,
    date: str = None,
    court_id: str = None,
    open: bool = None,
):
    response.headers["X-Node-Id"] = str(NODE_ID)
    response.headers["X-Role"] = cluster.role()
    response.headers["X-State-Version"] = str(state.version)
    response.headers["X-State-Term"] = str(state.term)
    response.headers["X-Leader-Id"] = (
        str(cluster.leader_id) if cluster.leader_id is not None else ""
    )

    partidas = persistence.listar_partidas(
        date=date,
        court_id=court_id,
        open=open,
    )
    return [persistence.publico(item) for item in partidas]


@app.get("/matches/mine")
def my_matches(usuario=Depends(usuario_atual)):
    partidas = persistence.listar_partidas_do_usuario(usuario["sub"])
    return [persistence.publico(item) for item in partidas]


@app.get("/matches/{match_id}")
def get_match(match_id: str):
    try:
        item, participantes = persistence.detalhar_partida(match_id)
    except persistence.NaoEncontrado:
        raise HTTPException(status_code=404, detail="Partida nao encontrada")

    return {
        "match": persistence.publico(item),
        "participants": [
            persistence.participante_publico(participante)
            for participante in participantes
        ],
    }


@app.post("/matches/{match_id}/join")
def join_match(match_id: str, usuario=Depends(usuario_atual)):
    participante = _usuario_normalizado(usuario)

    try:
        item = persistence.entrar_partida(match_id, participante)
    except persistence.NaoEncontrado:
        raise HTTPException(status_code=404, detail="Partida nao encontrada")
    except persistence.Conflito as erro:
        raise HTTPException(status_code=409, detail=str(erro))

    dados = _dados_evento(
        item,
        participante["email"],
        usuario.get("name"),
    )
    persistence.publicar_evento("PLAYER_JOINED", dados)

    partida = persistence.publico(item)
    if partida["status"] == "FULL":
        persistence.publicar_evento("MATCH_FULL", dados)

    return partida


@app.delete("/matches/{match_id}/participants/me", status_code=204)
def leave_match(match_id: str, usuario=Depends(usuario_atual)):
    try:
        item = persistence.sair_partida(match_id, usuario["sub"])
    except persistence.NaoEncontrado:
        raise HTTPException(status_code=404, detail="Participante nao encontrado")
    except persistence.Conflito as erro:
        raise HTTPException(status_code=409, detail=str(erro))

    persistence.publicar_evento(
        "PLAYER_LEFT",
        _dados_evento(
            item,
            usuario.get("email"),
            usuario.get("name"),
        ),
    )

    return Response(status_code=204)


@app.delete("/matches/{match_id}", status_code=204)
def delete_match(
    match_id: str,
    usuario=Depends(usuario_atual),
):
    item = persistence.buscar_partida(match_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Partida nao encontrada")

    if not _pode_cancelar(item, usuario):
        raise HTTPException(
            status_code=403, detail="Permissao insuficiente"
        )

    try:
        item, alterado = persistence.cancelar_partida(match_id)
    except persistence.NaoEncontrado:
        raise HTTPException(status_code=404, detail="Partida nao encontrada")

    if alterado:
        persistence.publicar_evento(
            "MATCH_CANCELLED", _dados_evento(item)
        )

    return Response(status_code=204)


@app.post("/internal/election")
def internal_election(
    body: ElectionIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_election(body.node_id)


@app.post("/internal/coordinator")
def internal_coordinator(
    body: CoordinatorIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_coordinator(
        body.leader_id, body.version, body.term
    )


@app.post("/internal/heartbeat")
def internal_heartbeat(
    body: HeartbeatIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_heartbeat(
        body.leader_id, body.version, body.term
    )


@app.post("/internal/prepare")
def internal_prepare(
    body: PrepareIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_prepare(
        body.term, body.version, body.matches, body.leader_id
    )


@app.post("/internal/commit")
def internal_commit(
    body: CommitIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_commit(body.term, body.version)


@app.post("/internal/abort")
def internal_abort(
    body: AbortIn, _=Depends(verificar_token_interno)
):
    return cluster.receive_abort(body.term, body.version)


@app.get("/internal/state")
def internal_state(_=Depends(verificar_token_interno)):
    try:
        partidas = persistence.listar_partidas()
    except Exception:
        partidas = []

    return {
        "node_id": NODE_ID,
        "term": state.term,
        "version": state.version,
        "leader_id": cluster.leader_id,
        "matches": {
            item["id"]: persistence.publico(item) for item in partidas
        },
    }


@app.post("/internal/lag")
def internal_lag(
    body: LagIn, _=Depends(verificar_token_interno)
):
    state.replication_paused = body.enabled
    cluster.log(
        "replicacao pausada" if body.enabled else "replicacao retomada"
    )
    return {"replication_paused": state.replication_paused}


@app.post("/admin/lag")
def admin_lag(
    body: LagIn,
    usuario=Depends(exigir_papeis("ADMIN")),
):
    state.replication_paused = body.enabled
    cluster.log(
        "replicacao pausada" if body.enabled else "replicacao retomada"
    )
    return {"replication_paused": state.replication_paused}
