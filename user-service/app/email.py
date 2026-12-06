import os

import boto3

REMETENTE_PADRAO = "no-reply@joga-facil.app.br"


def enviar_email(destinatario, assunto, corpo):
    remetente = os.getenv("SES_SENDER", REMETENTE_PADRAO)
    regiao = os.getenv("AWS_REGION", "us-east-1")
    cliente = boto3.client("ses", region_name=regiao)

    cliente.send_email(
        Source=remetente,
        Destination={"ToAddresses": [destinatario]},
        Message={
            "Subject": {"Data": assunto, "Charset": "UTF-8"},
            "Body": {
                "Text": {"Data": corpo, "Charset": "UTF-8"},
            },
        },
    )
