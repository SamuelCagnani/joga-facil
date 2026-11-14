import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.resilience import (
    CircuitBreaker,
    CircuitoAberto,
    executar_com_retry,
    requisicao_com_retry,
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.chamadas += 1
        status = self.server.status_por_chamada(self.server.chamadas)
        self.send_response(status)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, formato, *args):
        pass


@contextmanager
def servidor_http(status_por_chamada):
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    servidor.chamadas = 0
    servidor.status_por_chamada = status_por_chamada

    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    try:
        yield servidor
    finally:
        servidor.shutdown()
        servidor.server_close()


def test_executar_com_retry_repete_ate_sucesso():
    tentativas = []

    def operacao():
        tentativas.append(1)
        if len(tentativas) < 3:
            raise requests.ConnectionError("falhou")
        return "ok"

    resultado = executar_com_retry(operacao, tentativas=3, espera=0)

    assert resultado == "ok"
    assert len(tentativas) == 3


def test_executar_com_retry_desiste_apos_limite():
    tentativas = []

    def operacao():
        tentativas.append(1)
        raise requests.ConnectionError("falhou")

    with pytest.raises(requests.ConnectionError):
        executar_com_retry(operacao, tentativas=3, espera=0)

    assert len(tentativas) == 3


def test_executar_com_retry_nao_repete_erro_nao_temporario():
    tentativas = []

    def operacao():
        tentativas.append(1)
        raise ValueError("entrada invalida")

    with pytest.raises(ValueError):
        executar_com_retry(
            operacao,
            tentativas=3,
            espera=0,
            deve_tentar=lambda erro: isinstance(erro, requests.RequestException),
        )

    assert len(tentativas) == 1


def test_circuit_breaker_abre_apos_limite_de_falhas():
    breaker = CircuitBreaker(falhas_limite=2)

    breaker.registrar_falha()
    assert breaker.estado == "closed"

    breaker.registrar_falha()
    assert breaker.estado == "open"
    assert breaker.permite_tentativa() is False


def test_circuit_breaker_vai_para_meio_aberto_apos_tempo():
    agora = [100.0]
    breaker = CircuitBreaker(
        falhas_limite=1,
        tempo_recuperacao=10,
        relogio=lambda: agora[0],
    )

    breaker.registrar_falha()
    assert breaker.estado == "open"

    agora[0] = 111.0

    assert breaker.permite_tentativa() is True
    assert breaker.estado == "half-open"


def test_circuit_breaker_meio_aberto_reabre_ao_falhar():
    agora = [100.0]
    breaker = CircuitBreaker(
        falhas_limite=1,
        tempo_recuperacao=10,
        relogio=lambda: agora[0],
    )

    breaker.registrar_falha()
    agora[0] = 111.0
    assert breaker.permite_tentativa() is True

    breaker.registrar_falha()

    assert breaker.estado == "open"


def test_circuit_breaker_fecha_apos_sucesso():
    breaker = CircuitBreaker(falhas_limite=1)

    breaker.registrar_falha()
    breaker.registrar_sucesso()

    assert breaker.estado == "closed"
    assert breaker.permite_tentativa() is True


def test_requisicao_com_retry_repete_5xx():
    with servidor_http(lambda chamada: 500 if chamada < 3 else 200) as servidor:
        resposta = requisicao_com_retry(
            "GET",
            f"http://127.0.0.1:{servidor.server_port}/",
            tentativas=3,
            espera=0,
        )

        assert resposta.status_code == 200
        assert servidor.chamadas == 3


def test_requisicao_com_retry_nao_repete_4xx():
    with servidor_http(lambda chamada: 404) as servidor:
        resposta = requisicao_com_retry(
            "GET",
            f"http://127.0.0.1:{servidor.server_port}/",
            tentativas=3,
            espera=0,
        )

        assert resposta.status_code == 404
        assert servidor.chamadas == 1


def test_requisicao_com_retry_abre_circuito_apos_falhas():
    with servidor_http(lambda chamada: 500) as servidor:
        breaker = CircuitBreaker(falhas_limite=1)
        url = f"http://127.0.0.1:{servidor.server_port}/"

        with pytest.raises(requests.HTTPError):
            requisicao_com_retry(
                "GET",
                url,
                tentativas=1,
                espera=0,
                breaker=breaker,
            )

        assert breaker.estado == "open"

        with pytest.raises(CircuitoAberto):
            requisicao_com_retry(
                "GET",
                url,
                tentativas=1,
                espera=0,
                breaker=breaker,
            )

        assert servidor.chamadas == 1
