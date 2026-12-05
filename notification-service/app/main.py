import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.worker import iniciar_consumo


@asynccontextmanager
async def lifespan(app):
    parar = threading.Event()
    iniciar_consumo(parar)
    yield
    parar.set()


app = FastAPI(
    title="JogaFacil - Notification Service",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "notification-service",
    }
