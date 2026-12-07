import os

import boto3

REMETENTE_PADRAO = "no-reply@joga-facil.app.br"


def _remetente_com_nome(remetente):
    if "<" in remetente:
        return remetente
    return f"JogaFácil <{remetente}>"


def enviar_email(destinatario, assunto, texto, html=None):
    remetente = os.getenv("SES_SENDER", REMETENTE_PADRAO)
    regiao = os.getenv("AWS_REGION", "us-east-1")
    cliente = boto3.client("ses", region_name=regiao)

    corpo = {"Text": {"Data": texto, "Charset": "UTF-8"}}
    if html:
        corpo["Html"] = {"Data": html, "Charset": "UTF-8"}

    cliente.send_email(
        Source=_remetente_com_nome(remetente),
        Destination={"ToAddresses": [destinatario]},
        Message={
            "Subject": {"Data": assunto, "Charset": "UTF-8"},
            "Body": corpo,
        },
    )
