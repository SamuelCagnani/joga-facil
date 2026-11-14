import time

import requests


def _sempre_tentar(erro):
    return True


class CircuitoAberto(Exception):
    pass


class CircuitBreaker:
    def __init__(self, falhas_limite=3, tempo_recuperacao=10.0, relogio=None):
        self.falhas_limite = falhas_limite
        self.tempo_recuperacao = tempo_recuperacao
        self.relogio = relogio or time.monotonic
        self.falhas = 0
        self._estado = "closed"
        self.aberto_em = None

    @property
    def estado(self):
        return self._estado

    def permite_tentativa(self):
        if self._estado == "closed":
            return True

        if self._estado == "open":
            if self.relogio() - self.aberto_em >= self.tempo_recuperacao:
                self._estado = "half-open"
                return True
            return False

        return True

    def registrar_sucesso(self):
        self.falhas = 0
        self._estado = "closed"
        self.aberto_em = None

    def registrar_falha(self):
        self.falhas += 1
        if self._estado == "half-open" or self.falhas >= self.falhas_limite:
            self._estado = "open"
            self.aberto_em = self.relogio()


def executar_com_retry(
    operacao,
    tentativas=3,
    espera=0.1,
    deve_tentar=None,
    breaker=None,
):
    if tentativas < 1:
        raise ValueError("tentativas deve ser maior que zero")

    deve_tentar = deve_tentar or _sempre_tentar
    ultimo_erro = None

    for tentativa in range(1, tentativas + 1):
        if breaker is not None and not breaker.permite_tentativa():
            raise CircuitoAberto("Circuito aberto")

        try:
            resultado = operacao()
        except Exception as erro:
            ultimo_erro = erro
            if breaker is not None and deve_tentar(erro):
                breaker.registrar_falha()
            if tentativa >= tentativas or not deve_tentar(erro):
                raise
            time.sleep(espera * (2 ** (tentativa - 1)))
        else:
            if breaker is not None:
                breaker.registrar_sucesso()
            return resultado

    raise ultimo_erro


def requisicao_com_retry(
    metodo,
    url,
    tentativas=3,
    timeout=1.0,
    espera=0.1,
    breaker=None,
    **kwargs,
):
    def operacao():
        resposta = requests.request(metodo, url, timeout=timeout, **kwargs)
        if resposta.status_code >= 500:
            resposta.raise_for_status()
        return resposta

    return executar_com_retry(
        operacao,
        tentativas=tentativas,
        espera=espera,
        deve_tentar=lambda erro: isinstance(erro, requests.RequestException),
        breaker=breaker,
    )
