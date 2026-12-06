from contextlib import asynccontextmanager
from datetime import datetime

from app import persistence
from app.observability import (
    MetricsMiddleware,
    configurar_logs,
    resposta_metricas,
)
from app.security import (
    TokenInvalido,
    carregar_segredo,
    validar_token,
    versao_valida,
)
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

JWT_SECRET = carregar_segredo()

DIAS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

logger = configurar_logs("court-service", "court-service")


class EstablishmentIn(BaseModel):
    name: str
    address: str
    description: str = ""


class EstablishmentPatch(BaseModel):
    name: str | None = None
    address: str | None = None
    description: str | None = None


class CourtIn(BaseModel):
    establishment_id: str
    name: str
    sport: str = "society"
    price_per_hour: float


class CourtPatch(BaseModel):
    name: str | None = None
    sport: str | None = None
    price_per_hour: float | None = None


class DaySchedule(BaseModel):
    open: str
    close: str
    slot_minutes: int


class ScheduleIn(BaseModel):
    weekly: dict[str, DaySchedule | None]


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


def _exigir_dono(usuario, owner_id):
    if usuario.get("role") != "ADMIN" and usuario.get("sub") != owner_id:
        raise HTTPException(
            status_code=403,
            detail="Permissao insuficiente",
        )


def _estabelecimento_publico(estabelecimento):
    quadras = persistence.listar_quadras(
        establishment_id=estabelecimento["id"]
    )
    return {**estabelecimento, "courts_count": len(quadras)}


def _minutos(horario):
    try:
        horas, minutos = [int(parte) for parte in horario.split(":")]
    except (AttributeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Horario invalido (use HH:MM)",
        )

    if not (0 <= horas <= 23 and 0 <= minutos <= 59):
        raise HTTPException(
            status_code=400,
            detail="Horario invalido (use HH:MM)",
        )
    return horas * 60 + minutos


def _formatar(minutos):
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _conflito_slot(slot, weekly):
    data = slot.get("date")
    inicio_txt = slot.get("start_time")
    fim_txt = slot.get("end_time")
    exemplo = f"{data} {inicio_txt}-{fim_txt}"

    if not data or not inicio_txt or not fim_txt:
        return exemplo

    try:
        dia = DIAS[datetime.strptime(data, "%Y-%m-%d").date().weekday()]
        inicio = _minutos(inicio_txt)
        fim = _minutos(fim_txt)
    except (HTTPException, ValueError):
        return exemplo

    config = weekly.get(dia)
    if config is None:
        return exemplo

    abertura = _minutos(config["open"])
    fechamento = _minutos(config["close"])
    passo = config["slot_minutes"]

    if (
        inicio < abertura
        or fim > fechamento
        or fim - inicio != passo
        or (inicio - abertura) % passo != 0
    ):
        return exemplo
    return None


def _semear():
    if persistence.listar_estabelecimentos():
        return

    arenas = [
        (
            "Arena Central",
            "Rua A, 100",
            "Quadras de society no centro",
            [
                ("Quadra 1", "society", 120.0),
                ("Quadra 2", "society", 120.0),
            ],
        ),
        (
            "Society do Zé",
            "Av. B, 200",
            "Society para os amigos",
            [("Quadra 1", "society", 90.0)],
        ),
    ]

    for nome, endereco, descricao, quadras in arenas:
        estabelecimento = persistence.criar_estabelecimento(
            "user_owner",
            nome,
            endereco,
            descricao,
        )
        for nome_quadra, esporte, preco in quadras:
            quadra = persistence.criar_quadra(
                estabelecimento,
                nome_quadra,
                esporte,
                preco,
            )
            persistence.salvar_grade(
                quadra["id"],
                {
                    dia: {
                        "open": "08:00",
                        "close": "23:00",
                        "slot_minutes": 60,
                    }
                    for dia in DIAS
                },
            )


def _backfill_owner_id():
    for quadra in persistence.listar_quadras():
        if quadra.get("owner_id"):
            continue

        estabelecimento = persistence.buscar_estabelecimento(
            quadra["establishment_id"]
        )
        if estabelecimento is None:
            continue

        persistence.atualizar_quadra(
            quadra["id"],
            {"owner_id": estabelecimento["owner_id"]},
        )


@asynccontextmanager
async def lifespan(app):
    _semear()
    _backfill_owner_id()
    yield


app = FastAPI(title="JogaFacil - Court Service", lifespan=lifespan)
app.add_middleware(
    MetricsMiddleware,
    service="court-service",
    node="court-service",
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "court-service",
        "establishments_count": len(
            persistence.listar_estabelecimentos()
        ),
        "courts_count": len(persistence.listar_quadras()),
    }


@app.get("/metrics")
def metrics():
    return resposta_metricas()


@app.post("/establishments", status_code=201)
def create_establishment(
    body: EstablishmentIn,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    estabelecimento = persistence.criar_estabelecimento(
        usuario["sub"],
        body.name,
        body.address,
        body.description,
    )
    return _estabelecimento_publico(estabelecimento)


@app.get("/establishments")
def list_establishments():
    return [
        _estabelecimento_publico(item)
        for item in persistence.listar_estabelecimentos()
    ]


@app.get("/establishments/mine")
def my_establishments(usuario=Depends(exigir_papeis("OWNER", "ADMIN"))):
    if usuario.get("role") == "ADMIN":
        itens = persistence.listar_estabelecimentos()
    else:
        itens = persistence.listar_estabelecimentos_do_dono(usuario["sub"])
    return [_estabelecimento_publico(item) for item in itens]


@app.get("/establishments/{establishment_id}")
def get_establishment(establishment_id: str):
    estabelecimento = persistence.buscar_estabelecimento(establishment_id)
    if estabelecimento is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado",
        )
    return _estabelecimento_publico(estabelecimento)


@app.patch("/establishments/{establishment_id}")
def update_establishment(
    establishment_id: str,
    body: EstablishmentPatch,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    atual = persistence.buscar_estabelecimento(establishment_id)
    if atual is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado",
        )
    _exigir_dono(usuario, atual["owner_id"])

    dados = body.model_dump(exclude_none=True)
    atualizado = persistence.atualizar_estabelecimento(
        establishment_id,
        dados,
    )

    mudancas = {}
    if "name" in dados:
        mudancas["establishment_name"] = atualizado["name"]
    if "address" in dados:
        mudancas["address"] = atualizado["address"]
    if mudancas:
        for quadra in persistence.listar_quadras(
            establishment_id=establishment_id
        ):
            persistence.atualizar_quadra(quadra["id"], mudancas)

    return _estabelecimento_publico(atualizado)


@app.delete("/establishments/{establishment_id}", status_code=204)
def delete_establishment(
    establishment_id: str,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    atual = persistence.buscar_estabelecimento(establishment_id)
    if atual is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado",
        )
    _exigir_dono(usuario, atual["owner_id"])

    quadras = persistence.listar_quadras(establishment_id=establishment_id)
    for quadra in quadras:
        if persistence.listar_slots_futuros(quadra["id"]):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Existem reservas futuras para este estabelecimento"
                ),
            )

    for quadra in quadras:
        persistence.remover_grade(quadra["id"])
        persistence.remover_quadra(quadra["id"])
    persistence.remover_estabelecimento(establishment_id)


@app.post("/courts", status_code=201)
def create_court(
    body: CourtIn,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    estabelecimento = persistence.buscar_estabelecimento(
        body.establishment_id
    )
    if estabelecimento is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado",
        )
    _exigir_dono(usuario, estabelecimento["owner_id"])

    return persistence.criar_quadra(
        estabelecimento,
        body.name,
        body.sport,
        body.price_per_hour,
    )


@app.get("/courts")
def list_courts(
    establishment_id: str | None = None,
    sport: str | None = None,
):
    return persistence.listar_quadras(establishment_id, sport)


@app.get("/courts/{court_id}")
def get_court(court_id: str):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")
    return quadra


@app.patch("/courts/{court_id}")
def update_court(
    court_id: str,
    body: CourtPatch,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")

    estabelecimento = persistence.buscar_estabelecimento(
        quadra["establishment_id"]
    )
    _exigir_dono(usuario, estabelecimento["owner_id"])

    dados = body.model_dump(exclude_none=True)
    if "sport" in dados:
        dados["sport"] = dados["sport"].strip().lower()

    return persistence.atualizar_quadra(court_id, dados)


@app.delete("/courts/{court_id}", status_code=204)
def delete_court(
    court_id: str,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")

    estabelecimento = persistence.buscar_estabelecimento(
        quadra["establishment_id"]
    )
    _exigir_dono(usuario, estabelecimento["owner_id"])

    if persistence.listar_slots_futuros(court_id):
        raise HTTPException(
            status_code=409,
            detail="Existem reservas futuras para esta quadra",
        )

    persistence.remover_grade(court_id)
    persistence.remover_quadra(court_id)


@app.get("/courts/{court_id}/schedule")
def get_schedule(court_id: str):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")

    grade = persistence.buscar_grade(court_id)
    if grade is None:
        return {"court_id": court_id, "weekly": {dia: None for dia in DIAS}}
    return grade


@app.put("/courts/{court_id}/schedule")
def put_schedule(
    court_id: str,
    body: ScheduleIn,
    usuario=Depends(exigir_papeis("OWNER", "ADMIN")),
):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")

    estabelecimento = persistence.buscar_estabelecimento(
        quadra["establishment_id"]
    )
    _exigir_dono(usuario, estabelecimento["owner_id"])

    weekly = {}
    for dia, config in body.weekly.items():
        if dia not in DIAS:
            raise HTTPException(status_code=400, detail="Dia invalido")
        if config is None:
            weekly[dia] = None
            continue

        inicio = _minutos(config.open)
        fim = _minutos(config.close)
        if fim <= inicio:
            raise HTTPException(
                status_code=400,
                detail="Horario final deve ser maior que o inicial",
            )
        if config.slot_minutes <= 0:
            raise HTTPException(
                status_code=400,
                detail="Duracao do slot invalida",
            )

        weekly[dia] = {
            "open": config.open,
            "close": config.close,
            "slot_minutes": config.slot_minutes,
        }

    conflitos = []
    for slot in persistence.listar_slots_futuros(court_id):
        exemplo = _conflito_slot(slot, weekly)
        if exemplo:
            conflitos.append(exemplo)

    if conflitos:
        raise HTTPException(
            status_code=409,
            detail=(
                "Existem reservas futuras em conflito com a nova grade: "
                + ", ".join(conflitos[:3])
            ),
        )

    return persistence.salvar_grade(court_id, weekly)


@app.get("/courts/{court_id}/availability")
def get_availability(court_id: str, date: str):
    quadra = persistence.buscar_quadra(court_id)
    if quadra is None:
        raise HTTPException(status_code=404, detail="Quadra nao encontrada")

    try:
        dia = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Data invalida (use YYYY-MM-DD)",
        )

    grade = persistence.buscar_grade(court_id)
    if grade is None:
        return {"court_id": court_id, "date": date, "slots": []}

    config = grade["weekly"].get(DIAS[dia.weekday()])
    if config is None:
        return {"court_id": court_id, "date": date, "slots": []}

    inicio = _minutos(config["open"])
    fim = _minutos(config["close"])
    passo = int(config["slot_minutes"])

    slots = []
    while inicio + passo <= fim:
        start = _formatar(inicio)
        end = _formatar(inicio + passo)
        ocupado = persistence.buscar_slot(court_id, date, start)
        slots.append(
            {
                "start": start,
                "end": end,
                "available": ocupado is None,
                "match_id": ocupado.get("match_id") if ocupado else None,
            }
        )
        inicio += passo

    return {"court_id": court_id, "date": date, "slots": slots}
