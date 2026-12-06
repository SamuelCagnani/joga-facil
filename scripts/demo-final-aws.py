#!/usr/bin/env python3
"""Demonstracao do JogaFacil no ambiente AWS."""

import datetime as dt
import os
import sys
import time
from uuid import uuid4

import boto3
import requests

APP_URL = os.getenv("APP_URL", "https://d1yf0z8r1x3o5c.cloudfront.net").rstrip("/")
API = f"{APP_URL}/api"
REGION = os.getenv("AWS_REGION", "us-east-1")
CLUSTER = os.getenv("CLUSTER", "jogafacil-dev")
QUEUE_URL = os.getenv(
    "QUEUE_URL",
    "https://sqs.us-east-1.amazonaws.com/473009223019/jogafacil-dev-notifications",
)

EMAIL = os.getenv("DEMO_EMAIL", "player@jogafacil.com")
PASSWORD = os.getenv("DEMO_PASSWORD", "player1234")
FAILOVER = "--failover" in sys.argv


def titulo(texto):
    print(f"\n=== {texto} ===")


def login(email, senha):
    resposta = requests.post(
        f"{API}/auth/login",
        json={"email": email, "password": senha},
        timeout=30,
    )
    resposta.raise_for_status()
    return resposta.json()["token"]


def login_ou_cadastro(email, senha):
    resposta = requests.post(
        f"{API}/auth/register",
        json={
            "name": "Demonstracao",
            "email": email,
            "password": senha,
            "role": "PLAYER",
        },
        timeout=30,
    )
    if resposta.status_code == 201:
        return resposta.json()["token"]
    return login(email, senha)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def escolher_slot(court_id):
    hoje = dt.date.today()
    for dias in range(1, 15):
        data = (hoje + dt.timedelta(days=dias)).isoformat()
        resposta = requests.get(
            f"{API}/courts/{court_id}/availability",
            params={"date": data},
            timeout=30,
        )
        if resposta.status_code != 200:
            continue
        for slot in resposta.json().get("slots", []):
            if slot.get("available"):
                return data, slot["start"], slot["end"]
    raise SystemExit("nenhum slot livre encontrado nos proximos 15 dias")


def main():
    titulo("Saude da plataforma")
    for servico in ("user", "court", "match"):
        resposta = requests.get(f"{API}/health/{servico}", timeout=30)
        print(servico, resposta.status_code, resposta.text)

    titulo("Quadras e estabelecimentos")
    quadras = requests.get(f"{API}/courts", timeout=30).json()
    for quadra in quadras:
        print(
            quadra["id"],
            "-",
            quadra["establishment_name"],
            "/",
            quadra["name"],
            "-",
            quadra.get("sport"),
        )
    if not quadras:
        raise SystemExit("sem quadras cadastradas")

    quadra = quadras[0]
    court_id = quadra["id"]

    titulo("Grade semanal")
    grade = requests.get(f"{API}/courts/{court_id}/schedule", timeout=30)
    print(grade.status_code, grade.text[:400])

    data, inicio, fim = escolher_slot(court_id)
    print("slot escolhido:", data, inicio, fim)

    titulo("Login/cadastro do jogador")
    token = login_ou_cadastro(EMAIL, PASSWORD)
    usuario = requests.get(f"{API}/auth/me", headers=auth(token), timeout=30).json()
    print("usuario:", usuario["name"], usuario["email"], usuario["role"])

    titulo("Criando partida")
    resposta = requests.post(
        f"{API}/matches",
        headers={**auth(token), "Idempotency-Key": f"demo-{uuid4().hex}"},
        json={
            "court_id": court_id,
            "title": "Pelada da demonstracao",
            "date": data,
            "start_time": inicio,
            "end_time": fim,
            "max_players": 10,
            "price_per_player": 20,
        },
        timeout=30,
    )
    print(resposta.status_code, resposta.text[:500])
    if resposta.status_code not in (200, 201):
        raise SystemExit("falha ao criar partida")
    partida = resposta.json()

    titulo("Entrando com o organizador")
    token_organizador = login("organizer@jogafacil.com", "organizer1234")
    resposta = requests.post(
        f"{API}/matches/{partida['id']}/join",
        headers=auth(token_organizador),
        timeout=30,
    )
    print(resposta.status_code, resposta.text[:300])

    titulo("Detalhe da partida")
    detalhe = requests.get(
        f"{API}/matches/{partida['id']}", timeout=30
    ).json()
    print("status:", detalhe["match"]["status"])
    print("participantes:", detalhe["match"]["participants_count"])
    for participante in detalhe["participants"]:
        print(" -", participante["name"], participante["email"])

    titulo("Nomeacao e cluster")
    nomeacao = requests.get(f"{API}/naming", timeout=30).json()
    print("instancia:", nomeacao["instance"])
    print("lider:", nomeacao["leader"])
    status = requests.get(f"{API}/cluster/status", timeout=30).json()
    print(
        "no",
        status["node_id"],
        "papel",
        status["role"],
        "termo",
        status["term"],
        "partidas",
        status["matches_count"],
    )

    if FAILOVER:
        titulo("Teste de failover")
        lider = nomeacao["leader"]["node_id"]
        ecs = boto3.client("ecs", region_name=REGION)
        tarefas = ecs.list_tasks(
            cluster=CLUSTER,
            serviceName=f"{CLUSTER}-match-{lider}",
        )["taskArns"]
        if tarefas:
            print("derrubando lider match-", lider, tarefas[0])
            ecs.stop_task(
                cluster=CLUSTER,
                task=tarefas[0],
                reason="demonstracao de failover",
            )
            for _ in range(20):
                time.sleep(3)
                atual = requests.get(f"{API}/naming", timeout=30).json()
                if atual["leader"] and atual["leader"]["node_id"] != lider:
                    print("novo lider:", atual["leader"])
                    break
            else:
                print("lideranca ainda nao convergiu; consulte /naming")
        else:
            print("tarefa do lider nao encontrada")

    titulo("Mensageria e e-mail")
    sqs = boto3.client("sqs", region_name=REGION)
    atributos = sqs.get_queue_attributes(
        QueueUrl=QUEUE_URL,
        AttributeNames=["ApproximateNumberOfMessages"],
    )["Attributes"]
    print("fila de notificacoes:", atributos)
    ses = boto3.client("ses", region_name=REGION)
    print("SES:", ses.get_send_quota())

    titulo("Resumo")
    print("plataforma:", APP_URL)
    print("partida:", partida["id"])
    print("data:", data, inicio, "-", fim)
    print("consulte tambem o dashboard CloudWatch e os alarmes.")


if __name__ == "__main__":
    main()
