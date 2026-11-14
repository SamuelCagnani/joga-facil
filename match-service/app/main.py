import os
from contextlib import asynccontextmanager
from uuid import uuid4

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

from app.cluster import (
    Cluster,
    State,
    overlaps,
    parse_peers,
    to_minutes,
)
from app.observability import (
    RESERVATION_CONFLICTS,
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)
from app.persistence import carregar_estado, salvar_estado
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
)

NODE_ID = int(os.getenv("NODE_ID", "1"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "match-service")
COURT_SERVICE_URL = os.getenv("COURT_SERVICE_URL", "http://localhost:8001")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8005")
ADVERTISE_URL = os.getenv("ADVERTISE_URL", "http://localhost:8002")
STATE_FILE = os.getenv("STATE_FILE", "")
MAX_IDEMPOTENCY = int(os.getenv("MAX_IDEMPOTENCY", "1000"))
PEERS_RAW = os.getenv(
    "PEERS", "1@localhost:8002,2@localhost:8003,3@localhost:8004"
)
JWT_SECRET = carregar_segredo()
INTERNAL_TOKEN = carregar_token_interno()


def _carregar_estado_inicial():
    if not STATE_FILE:
        return {
            "version": 0,
            "term": 0,
            "matches": {},
            "idempotency": {},
        }
    return carregar_estado(STATE_FILE)


_estado_inicial = _carregar_estado_inicial()

state = State()
state.matches = _estado_inicial["matches"]
state.version = _estado_inicial["version"]
state.next_version = state.version
state.term = _estado_inicial["term"]
state.idempotency = _estado_inicial["idempotency"]


def _salvar_estado():
    if not STATE_FILE:
        return
    salvar_estado(
        STATE_FILE,
        state.version,
        state.term,
        state.matches,
        state.idempotency,
    )


cluster = Cluster(
    node_id=NODE_ID,
    peers=parse_peers(PEERS_RAW),
    state=state,
    salvar_estado=_salvar_estado,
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
        return validar_token(token, JWT_SECRET)
    except TokenInvalido:
        raise HTTPException(
            status_code=401,
            detail="Token invalido",
            headers={"WWW-Authenticate": "Bearer"},
        )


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


def _limitar_idempotencia():
    while len(state.idempotency) > MAX_IDEMPOTENCY:
        chave_antiga = next(iter(state.idempotency))
        del state.idempotency[chave_antiga]


def _encaminhar_post(body: MatchIn, chave=None, authorization=None):
    if cluster.leader_id is None:
        cluster.start_election()
        raise HTTPException(
            status_code=503, detail="Sem lider eleito; tente novamente"
        )

    url = cluster.peers[cluster.leader_id]
    headers = {}
    if chave:
        headers["Idempotency-Key"] = chave
    if authorization:
        headers["Authorization"] = authorization

    try:
        resposta = requests.post(
            f"{url}/matches",
            json=body.model_dump(),
            headers=headers or None,
            timeout=5,
        )
    except requests.RequestException:
        raise HTTPException(status_code=503, detail="Lider indisponivel")

    return JSONResponse(
        status_code=resposta.status_code, content=resposta.json()
    )


def _encaminhar_delete(match_id: str, authorization=None):
    if cluster.leader_id is None:
        cluster.start_election()
        raise HTTPException(
            status_code=503, detail="Sem lider eleito; tente novamente"
        )

    url = cluster.peers[cluster.leader_id]
    headers = {"Authorization": authorization} if authorization else None

    try:
        resposta = requests.delete(
            f"{url}/matches/{match_id}",
            headers=headers,
            timeout=5,
        )
    except requests.RequestException:
        raise HTTPException(status_code=503, detail="Lider indisponivel")

    if resposta.status_code == 204:
        return Response(status_code=204)
    return JSONResponse(
        status_code=resposta.status_code, content=resposta.json()
    )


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
        "matches_count": len(state.matches),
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
    usuario=Depends(exigir_papeis("ORGANIZER", "ADMIN")),
):
    chave = request.headers.get("Idempotency-Key")
    authorization = request.headers.get("Authorization")

    if not cluster.is_leader():
        return _encaminhar_post(body, chave, authorization)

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
        raise HTTPException(status_code=503, detail="court-service indisponivel")

    if resposta.status_code == 404:
        raise HTTPException(
            status_code=400, detail="Quadra nao encontrada no court-service"
        )

    quadra = resposta.json()

    try:
        inicio = to_minutes(body.start_time)
        fim = to_minutes(body.end_time)
    except ValueError:
        raise HTTPException(status_code=400, detail="Horario invalido (use HH:MM)")

    if fim <= inicio:
        raise HTTPException(
            status_code=400, detail="Horario final deve ser maior que o inicial"
        )

    with state.lock:
        if not cluster.is_leader():
            raise HTTPException(
                status_code=503, detail="Lideranca mudou; tente novamente"
            )

        if chave and chave in state.idempotency:
            match_id = state.idempotency[chave]
            if match_id in state.matches:
                return JSONResponse(
                    status_code=200,
                    content=state.matches[match_id],
                    headers={"Idempotent-Replay": "true"},
                )

        for partida in state.matches.values():
            if partida["court_id"] != quadra["id"] or partida["date"] != body.date:
                continue
            if overlaps(
                inicio,
                fim,
                to_minutes(partida["start_time"]),
                to_minutes(partida["end_time"]),
            ):
                RESERVATION_CONFLICTS.labels(
                    SERVICE_NAME,
                    f"match-{NODE_ID}",
                ).inc()
                raise HTTPException(
                    status_code=409,
                    detail="Ja existe uma reserva nesse horario para esta quadra",
                )

        match_id = f"match_{uuid4().hex[:8]}"
        novo = {
            "id": match_id,
            "court_id": quadra["id"],
            "court_name": quadra["name"],
            "title": body.title,
            "date": body.date,
            "start_time": body.start_time,
            "end_time": body.end_time,
            "max_players": body.max_players,
            "price_per_player": body.price_per_player,
            "created_by": usuario["sub"],
        }

        novo_estado = dict(state.matches)
        novo_estado[match_id] = novo
        nova_versao = state.next_version + 1

        if not cluster.prepare_replication(novo_estado, nova_versao):
            cluster.abort_replication(nova_versao)
            raise HTTPException(
                status_code=503,
                detail="Sem quorum para preparar a replicacao da partida",
            )

        state.matches = novo_estado
        state.version = nova_versao
        state.next_version = nova_versao

        if chave:
            state.idempotency[chave] = match_id
            _limitar_idempotencia()

        _salvar_estado()

        if not cluster.commit_replication(nova_versao):
            raise HTTPException(
                status_code=503,
                detail="Sem quorum para confirmar a replicacao da partida",
            )

        return novo


@app.get("/matches")
def list_matches(response: Response):
    response.headers["X-Node-Id"] = str(NODE_ID)
    response.headers["X-Role"] = cluster.role()
    response.headers["X-State-Version"] = str(state.version)
    response.headers["X-State-Term"] = str(state.term)
    response.headers["X-Leader-Id"] = (
        str(cluster.leader_id) if cluster.leader_id is not None else ""
    )
    return list(state.matches.values())


@app.delete("/matches/{match_id}", status_code=204)
def delete_match(
    match_id: str,
    request: Request,
    usuario=Depends(exigir_papeis("ORGANIZER", "ADMIN")),
):
    if not cluster.is_leader():
        return _encaminhar_delete(
            match_id,
            request.headers.get("Authorization"),
        )

    with state.lock:
        if not cluster.is_leader():
            raise HTTPException(
                status_code=503, detail="Lideranca mudou; tente novamente"
            )

        if match_id not in state.matches:
            raise HTTPException(status_code=404, detail="Partida nao encontrada")

        novo_estado = {
            chave: valor
            for chave, valor in state.matches.items()
            if chave != match_id
        }
        nova_versao = state.next_version + 1

        if not cluster.prepare_replication(novo_estado, nova_versao):
            cluster.abort_replication(nova_versao)
            raise HTTPException(
                status_code=503,
                detail="Sem quorum para preparar a remocao",
            )

        state.matches = novo_estado
        state.version = nova_versao
        state.next_version = nova_versao
        state.idempotency = {
            chave: valor
            for chave, valor in state.idempotency.items()
            if valor != match_id
        }
        _salvar_estado()

        if not cluster.commit_replication(nova_versao):
            raise HTTPException(
                status_code=503,
                detail="Sem quorum para confirmar a remocao",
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
    return {
        "node_id": NODE_ID,
        "term": state.term,
        "version": state.version,
        "leader_id": cluster.leader_id,
        "matches": state.matches,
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
