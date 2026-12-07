import json
from unittest.mock import MagicMock

import pytest
from app.worker import consumir_lote, processar_evento


def _evento(tipo="MATCH_CREATED", **alteracoes):
    dados = {
        "id": "match_1",
        "match_id": "match_1",
        "title": "Pelada Teste",
        "date": "2030-01-01",
        "start_time": "20:00",
        "end_time": "21:30",
        "court_name": "Arena Central",
        "establishment_name": "Arena Esportiva",
        "organizer_email": "ana@teste.com",
        "organizer_name": "Ana",
        "player_email": "bia@teste.com",
        "player_name": "Bia",
    }
    dados.update(alteracoes)
    return {
        "event_id": "event_1",
        "type": tipo,
        "timestamp": "2030-01-01T10:00:00+00:00",
        "logical_clock": 1,
        "service": "match-service",
        "data": dados,
    }


@pytest.fixture(autouse=True)
def ambiente(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://joga-facil.app.br")


def test_processar_evento_envia_email_para_organizador_e_jogador(
    monkeypatch,
):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    enviados = processar_evento(
        json.dumps(_evento("PLAYER_JOINED")),
        ses=ses,
    )

    assert enviados == 2
    assert ses.send_email.call_count == 2

    destinos = {
        chamada.kwargs["Destination"]["ToAddresses"][0]
        for chamada in ses.send_email.call_args_list
    }
    assert destinos == {"ana@teste.com", "bia@teste.com"}

    for chamada in ses.send_email.call_args_list:
        assert (
            chamada.kwargs["Source"]
            == "JogaFácil <no-reply@jogafacil.com>"
        )
        corpo = chamada.kwargs["Message"]["Body"]["Text"]["Data"]
        html = chamada.kwargs["Message"]["Body"]["Html"]["Data"]
        assert "Pelada Teste" in corpo
        assert "Arena Central" in corpo
        assert "Pelada Teste" in html
        assert "Arena Central" in html
        assert (
            "https://joga-facil.app.br/brand/jogafacil-email.png"
            in html
        )
        assert "https://joga-facil.app.br/partidas/match_1" in html


def test_personaliza_saudacao_e_texto_por_papel(monkeypatch):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    processar_evento(
        json.dumps(_evento("PLAYER_JOINED")),
        ses=ses,
    )

    htmls = {
        chamada.kwargs["Destination"]["ToAddresses"][0]: chamada.kwargs[
            "Message"
        ]["Body"]["Html"]["Data"]
        for chamada in ses.send_email.call_args_list
    }
    assert "Olá, Ana!" in htmls["ana@teste.com"]
    assert "Um jogador entrou na sua partida" in htmls["ana@teste.com"]
    assert "Olá, Bia!" in htmls["bia@teste.com"]
    assert "Sua vaga está confirmada" in htmls["bia@teste.com"]


def test_assunto_de_partida_cancelada(monkeypatch):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    processar_evento(
        json.dumps(_evento("MATCH_CANCELLED")),
        ses=ses,
    )

    assunto = ses.send_email.call_args.kwargs["Message"]["Subject"]["Data"]
    assert assunto == "Partida cancelada — JogaFácil"


def test_processar_evento_nao_duplica_email(monkeypatch):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    enviados = processar_evento(
        json.dumps(
            _evento(
                "MATCH_CREATED",
                player_email="ana@teste.com",
            )
        ),
        ses=ses,
    )

    assert enviados == 1
    assert ses.send_email.call_count == 1


def test_processar_evento_com_falha_parcial_envia_os_validos(monkeypatch):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    def enviar(**kwargs):
        if kwargs["Destination"]["ToAddresses"][0] == "bia@teste.com":
            raise RuntimeError("destinatario nao verificado")

    ses.send_email.side_effect = enviar

    enviados = processar_evento(
        json.dumps(_evento("PLAYER_JOINED")),
        ses=ses,
    )

    assert enviados == 1


def test_processar_evento_sem_emails_nao_envia(monkeypatch):
    monkeypatch.setenv("SES_SENDER", "no-reply@jogafacil.com")
    ses = MagicMock()

    enviados = processar_evento(
        json.dumps(
            _evento(
                "MATCH_CANCELLED",
                organizer_email=None,
                player_email=None,
            )
        ),
        ses=ses,
    )

    assert enviados == 0
    ses.send_email.assert_not_called()


def test_processar_evento_invalido_levanta_erro():
    with pytest.raises(ValueError):
        processar_evento("nao e json")


def test_consumir_lote_deleta_mensagem_processada():
    sqs = MagicMock()
    sqs.receive_message.return_value = {
        "Messages": [
            {
                "Body": json.dumps(_evento()),
                "ReceiptHandle": "recibo-1",
            }
        ]
    }
    ses = MagicMock()

    processados = consumir_lote(sqs, "http://fila", ses=ses)

    assert processados == 2
    sqs.delete_message.assert_called_once_with(
        QueueUrl="http://fila",
        ReceiptHandle="recibo-1",
    )


def test_consumir_lote_mantem_mensagem_com_erro():
    sqs = MagicMock()
    sqs.receive_message.return_value = {
        "Messages": [
            {
                "Body": json.dumps(_evento()),
                "ReceiptHandle": "recibo-1",
            }
        ]
    }
    ses = MagicMock()
    ses.send_email.side_effect = RuntimeError("ses indisponivel")

    processados = consumir_lote(sqs, "http://fila", ses=ses)

    assert processados == 0
    sqs.delete_message.assert_not_called()


def test_consumir_lote_sem_mensagens_nao_deleta():
    sqs = MagicMock()
    sqs.receive_message.return_value = {}
    ses = MagicMock()

    assert consumir_lote(sqs, "http://fila", ses=ses) == 0
    sqs.delete_message.assert_not_called()


def test_emails_do_evento_ignora_dominios_de_demonstracao():
    from app.worker import emails_do_evento

    assert (
        emails_do_evento(
            {
                "organizer_email": "owner@jogafacil.com",
                "player_email": "teste@example.com",
            }
        )
        == []
    )
    assert emails_do_evento(
        {"organizer_email": "real@gmail.com"}
    ) == ["real@gmail.com"]
