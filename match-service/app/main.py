import os
from uuid import uuid4

import requests
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.cluster import (
    Cluster,
    State,
    overlaps,
    parse_peers,
    to_minutes,
)

NODE_ID = int(os.getenv("NODE_ID", "1"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "match-service")
COURT_SERVICE_URL = os.getenv("COURT_SERVICE_URL", "http://localhost:8001")
ADVERTISE_URL = os.getenv("ADVERTISE_URL", "http://localhost:8002")
PEERS_RAW = os.getenv(
    "PEERS", "1@localhost:8002,2@localhost:8003,3@localhost:8004"
)

state = State()
cluster = Cluster(node_id=NODE_ID, peers=parse_peers(PEERS_RAW), state=state)

app = FastAPI(title="JogaFacil - Match Service")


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


class HeartbeatIn(BaseModel):
    leader_id: int
    version: int = 0


class ReplicateIn(BaseModel):
    leader_id: int
    version: int
    matches: dict


class LagIn(BaseModel):
    enabled: bool


@app.on_event("startup")
def startup():
    cluster.start()


def _encaminhar_post(body: MatchIn):
    if cluster.leader_id is None:
        cluster.start_election()
        raise HTTPException(
            status_code=503, detail="Sem lider eleito; tente novamente"
        )

    url = cluster.peers[cluster.leader_id]
    try:
        resposta = requests.post(
            f"{url}/matches", json=body.model_dump(), timeout=5
        )
    except requests.RequestException:
        raise HTTPException(status_code=503, detail="Lider indisponivel")

    return JSONResponse(
        status_code=resposta.status_code, content=resposta.json()
    )


def _encaminhar_delete(match_id: str):
    if cluster.leader_id is None:
        cluster.start_election()
        raise HTTPException(
            status_code=503, detail="Sem lider eleito; tente novamente"
        )

    url = cluster.peers[cluster.leader_id]
    try:
        resposta = requests.delete(f"{url}/matches/{match_id}", timeout=5)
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
    }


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
        "version": state.version,
        "matches_count": len(state.matches),
        "replication_paused": state.replication_paused,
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
def create_match(body: MatchIn):
    if not cluster.is_leader():
        return _encaminhar_post(body)

    try:
        resposta = requests.get(
            f"{COURT_SERVICE_URL}/courts/{body.court_id}", timeout=5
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

        for partida in state.matches.values():
            if partida["court_id"] != quadra["id"] or partida["date"] != body.date:
                continue
            if overlaps(
                inicio,
                fim,
                to_minutes(partida["start_time"]),
                to_minutes(partida["end_time"]),
            ):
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
        }

        novo_estado = dict(state.matches)
        novo_estado[match_id] = novo
        nova_versao = state.next_version + 1
        state.next_version = nova_versao

        if not cluster.replicate(novo_estado, nova_versao):
            raise HTTPException(
                status_code=503, detail="Sem quorum para replicar a partida"
            )

        state.matches = novo_estado
        state.version = nova_versao
        return novo


@app.get("/matches")
def list_matches(response: Response):
    response.headers["X-Node-Id"] = str(NODE_ID)
    response.headers["X-Role"] = cluster.role()
    response.headers["X-State-Version"] = str(state.version)
    response.headers["X-Leader-Id"] = (
        str(cluster.leader_id) if cluster.leader_id is not None else ""
    )
    return list(state.matches.values())


@app.delete("/matches/{match_id}", status_code=204)
def delete_match(match_id: str):
    if not cluster.is_leader():
        return _encaminhar_delete(match_id)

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
        state.next_version = nova_versao

        if not cluster.replicate(novo_estado, nova_versao):
            raise HTTPException(
                status_code=503, detail="Sem quorum para replicar a remocao"
            )

        state.matches = novo_estado
        state.version = nova_versao
        return Response(status_code=204)


@app.post("/internal/election")
def internal_election(body: ElectionIn):
    return cluster.receive_election(body.node_id)


@app.post("/internal/coordinator")
def internal_coordinator(body: CoordinatorIn):
    return cluster.receive_coordinator(body.leader_id, body.version)


@app.post("/internal/heartbeat")
def internal_heartbeat(body: HeartbeatIn):
    return cluster.receive_heartbeat(body.leader_id, body.version)


@app.get("/internal/state")
def internal_state():
    return {
        "node_id": NODE_ID,
        "version": state.version,
        "leader_id": cluster.leader_id,
        "matches": state.matches,
    }


@app.post("/internal/replicate")
def internal_replicate(body: ReplicateIn):
    aplicado = cluster.apply_replication(body.version, body.matches)
    return {"applied": aplicado, "version": state.version}


@app.post("/internal/lag")
def internal_lag(body: LagIn):
    state.replication_paused = body.enabled
    cluster.log(
        "replicacao pausada" if body.enabled else "replicacao retomada"
    )
    return {"replication_paused": state.replication_paused}
