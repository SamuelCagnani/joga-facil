from app.main import app
from fastapi.testclient import TestClient


def test_health(monkeypatch):
    monkeypatch.delenv("SQS_QUEUE_URL", raising=False)

    with TestClient(app) as cliente:
        resposta = cliente.get("/health")

    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"
    assert resposta.json()["service"] == "notification-service"
