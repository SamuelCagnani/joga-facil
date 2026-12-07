import json
import logging
import os
import threading

import boto3

from app.email_templates import email_partida

logger = logging.getLogger("notification-service")

_sqs = None
_ses = None


def _regiao():
    return os.getenv("AWS_REGION", "us-east-1")


def _sqs_client():
    global _sqs
    if _sqs is None:
        _sqs = boto3.client("sqs", region_name=_regiao())
    return _sqs


def _ses_client():
    global _ses
    if _ses is None:
        _ses = boto3.client("ses", region_name=_regiao())
    return _ses


DOMINIOS_IGNORADOS = ("@jogafacil.com", "@example.com")


def emails_do_evento(dados):
    emails = {dados.get("organizer_email"), dados.get("player_email")}
    return sorted(
        email
        for email in emails
        if email and not email.lower().endswith(DOMINIOS_IGNORADOS)
    )


def _remetente_com_nome(remetente):
    if "<" in remetente:
        return remetente
    return f"JogaFácil <{remetente}>"


def _nome_destinatario(dados, email):
    if email == dados.get("organizer_email"):
        return dados.get("organizer_name")
    if email == dados.get("player_email"):
        return dados.get("player_name")
    return None


def _parse_evento(mensagem):
    evento = json.loads(mensagem)
    if isinstance(evento, dict) and isinstance(evento.get("Message"), str):
        evento = json.loads(evento["Message"])
    if not isinstance(evento, dict):
        raise ValueError("evento invalido")
    return evento


def processar_evento(mensagem, ses=None):
    evento = _parse_evento(mensagem)
    dados = evento.get("data") or {}
    destinatarios = emails_do_evento(dados)
    if not destinatarios:
        return 0

    ses = ses or _ses_client()
    remetente = os.getenv("SES_SENDER", "no-reply@joga-facil.app.br")
    frontend_url = os.getenv("FRONTEND_URL")

    enviados = 0
    for email in destinatarios:
        try:
            nome = _nome_destinatario(dados, email)
            assunto, texto, html = email_partida(
                evento,
                email,
                nome,
                frontend_url,
            )
            ses.send_email(
                Source=_remetente_com_nome(remetente),
                Destination={"ToAddresses": [email]},
                Message={
                    "Subject": {"Data": assunto, "Charset": "UTF-8"},
                    "Body": {
                        "Text": {"Data": texto, "Charset": "UTF-8"},
                        "Html": {"Data": html, "Charset": "UTF-8"},
                    },
                },
            )
            enviados += 1
        except Exception:
            logger.exception("falha ao enviar para %s", email)

    if enviados == 0:
        raise RuntimeError("nenhum e-mail foi enviado")

    return enviados


def consumir_lote(sqs, fila, ses=None):
    resposta = sqs.receive_message(
        QueueUrl=fila,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=5,
    )

    processados = 0
    for mensagem in resposta.get("Messages", []):
        try:
            processados += processar_evento(
                mensagem.get("Body", ""),
                ses=ses,
            )
        except Exception:
            logger.exception("falha ao processar mensagem; sera reprocessada")
            continue

        sqs.delete_message(
            QueueUrl=fila,
            ReceiptHandle=mensagem["ReceiptHandle"],
        )

    return processados


def _loop(fila, parar):
    sqs = _sqs_client()
    ses = _ses_client()

    while not parar.is_set():
        try:
            consumir_lote(sqs, fila, ses=ses)
        except Exception:
            logger.exception("falha ao consumir fila")
            parar.wait(5)


def iniciar_consumo(parar=None):
    fila = os.getenv("SQS_QUEUE_URL")
    if not fila:
        return None

    parar = parar or threading.Event()
    thread = threading.Thread(
        target=_loop,
        args=(fila, parar),
        daemon=True,
    )
    thread.start()
    return thread
