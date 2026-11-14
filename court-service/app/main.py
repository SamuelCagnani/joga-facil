import os
import threading
from uuid import uuid4

from app.observability import (
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)
from app.persistence import carregar_quadras, salvar_quadras
from app.security import TokenInvalido, carregar_segredo, validar_token
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

STATE_FILE = os.getenv("STATE_FILE", "")
JWT_SECRET = carregar_segredo()

logger = configurar_logs("court-service", "court-service")

app = FastAPI(title="JogaFacil - Court Service")
app.add_middleware(
    MetricsMiddleware,
    service="court-service",
    node="court-service",
)

courts = {}
_lock = threading.Lock()


def _normalize(texto: str) -> str:
    return texto.strip().lower()


def _salvar_quadras():
    if STATE_FILE:
        salvar_quadras(STATE_FILE, courts)


def _carregar_ou_semear():
    global courts

    if STATE_FILE and os.path.exists(STATE_FILE):
        courts = carregar_quadras(STATE_FILE)
        return

    courts = {}
    for nome, endereco, preco in [
        ("Arena Central", "Rua A, 100", 120.0),
        ("Society do Ze", "Av. B, 200", 90.0),
    ]:
        cid = f"court_{uuid4().hex[:8]}"
        courts[cid] = {
            "id": cid,
            "name": nome,
            "address": endereco,
            "price_per_hour": preco,
        }
    _salvar_quadras()


class CourtIn(BaseModel):
    name: str
    address: str
    price_per_hour: float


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


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "court-service",
        "courts_count": len(courts),
    }


@app.get("/metrics")
def metrics():
    return resposta_metricas()


@app.post("/courts", status_code=201)
def create_court(
    body: CourtIn,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    with _lock:
        for quadra in courts.values():
            if (
                _normalize(quadra["name"]) == _normalize(body.name)
                and _normalize(quadra["address"]) == _normalize(body.address)
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Ja existe uma quadra com esse nome e endereco",
                )

        court_id = f"court_{uuid4().hex[:8]}"
        courts[court_id] = {
            "id": court_id,
            "name": body.name,
            "address": body.address,
            "price_per_hour": body.price_per_hour,
        }
        _salvar_quadras()
        return courts[court_id]


@app.delete("/courts/{court_id}", status_code=204)
def delete_court(
    court_id: str,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    with _lock:
        if court_id not in courts:
            raise HTTPException(status_code=404, detail="Quadra nao encontrada")
        del courts[court_id]
        _salvar_quadras()


@app.get("/courts")
def list_courts():
    return list(courts.values())


@app.get("/courts/{court_id}")
def get_court(court_id: str):
    if court_id not in courts:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")
    return courts[court_id]


_carregar_ou_semear()
