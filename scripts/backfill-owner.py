#!/usr/bin/env python3
"""Preenche owner_id nas quadras e court_owner_id nas partidas antigas."""

import os

import boto3

TABELA = os.getenv("DYNAMODB_TABLE", "jogafacil-dev-data")
REGIAO = os.getenv("AWS_REGION", "us-east-1")


def tabela():
    return boto3.resource("dynamodb", region_name=REGIAO).Table(TABELA)


def varrer(tabela_dynamo, prefixo):
    itens = []
    inicio = None

    while True:
        argumentos = {
            "FilterExpression": "begins_with(PK, :prefixo) AND SK = :perfil",
            "ExpressionAttributeValues": {
                ":prefixo": prefixo,
                ":perfil": "PROFILE",
            },
        }
        if inicio:
            argumentos["ExclusiveStartKey"] = inicio

        resposta = tabela_dynamo.scan(**argumentos)
        itens.extend(resposta.get("Items", []))
        inicio = resposta.get("LastEvaluatedKey")
        if not inicio:
            return itens


def buscar(tabela_dynamo, pk):
    return tabela_dynamo.get_item(
        Key={"PK": pk, "SK": "PROFILE"}
    ).get("Item")


def main():
    tabela_dynamo = tabela()
    quadras = varrer(tabela_dynamo, "COURT#")
    partidas = varrer(tabela_dynamo, "MATCH#")

    quadras_atualizadas = 0
    for quadra in quadras:
        if quadra.get("owner_id"):
            continue

        estabelecimento = buscar(
            tabela_dynamo,
            f"EST#{quadra.get('establishment_id')}",
        )
        if not estabelecimento or not estabelecimento.get("owner_id"):
            print("sem dono:", quadra.get("id"))
            continue

        tabela_dynamo.update_item(
            Key={"PK": quadra["PK"], "SK": "PROFILE"},
            UpdateExpression="SET owner_id = :owner",
            ExpressionAttributeValues={
                ":owner": estabelecimento["owner_id"],
            },
        )
        quadras_atualizadas += 1

    partidas_atualizadas = 0
    for partida in partidas:
        if partida.get("court_owner_id"):
            continue

        quadra = buscar(tabela_dynamo, f"COURT#{partida.get('court_id')}")
        if not quadra:
            print("sem quadra:", partida.get("id"))
            continue

        owner_id = quadra.get("owner_id")
        if not owner_id:
            estabelecimento = buscar(
                tabela_dynamo,
                f"EST#{quadra.get('establishment_id')}",
            )
            owner_id = (
                estabelecimento.get("owner_id") if estabelecimento else None
            )

        if not owner_id:
            print("sem dono para a partida:", partida.get("id"))
            continue

        tabela_dynamo.update_item(
            Key={"PK": partida["PK"], "SK": "PROFILE"},
            UpdateExpression="SET court_owner_id = :owner",
            ExpressionAttributeValues={":owner": owner_id},
        )
        partidas_atualizadas += 1

    print("quadras atualizadas:", quadras_atualizadas)
    print("partidas atualizadas:", partidas_atualizadas)


if __name__ == "__main__":
    main()
