import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar

from fastapi import Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)
from starlette.middleware.base import BaseHTTPMiddleware

_request_id = ContextVar("request_id", default="")

HTTP_REQUESTS = Counter(
    "jogafacil_http_requests_total",
    "Requisicoes HTTP",
    ["service", "node", "method", "path", "status"],
)
HTTP_DURATION = Histogram(
    "jogafacil_http_request_duration_seconds",
    "Duracao das requisicoes HTTP",
    ["service", "node", "method", "path"],
)


class ContextFilter(logging.Filter):
    def __init__(self, service, node):
        super().__init__()
        self.service = service
        self.node = node

    def filter(self, record):
        record.service = self.service
        record.node = self.node
        record.request_id = _request_id.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record):
        dados = {
            "timestamp": self.formatTime(
                record, "%Y-%m-%dT%H:%M:%S%z"
            ),
            "level": record.levelname,
            "service": getattr(record, "service", ""),
            "node": getattr(record, "node", ""),
            "logger": record.name,
            "message": record.getMessage(),
        }
        for campo in (
            "request_id",
            "method",
            "path",
            "status",
            "latency_ms",
            "event",
        ):
            valor = getattr(record, campo, None)
            if valor not in (None, ""):
                dados[campo] = valor
        return json.dumps(dados, ensure_ascii=False)


def configurar_logs(servico, no):
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    for handler in list(logger.handlers):
        logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(ContextFilter(servico, no))
    logger.addHandler(handler)

    return logging.getLogger(servico)


class MetricsMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, service, node):
        super().__init__(app)
        self.service = service
        self.node = node
        self.logger = logging.getLogger(service)

    async def dispatch(self, request, call_next):
        inicio = time.perf_counter()
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = _request_id.set(request_id)
        status = 500

        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            duracao = time.perf_counter() - inicio
            rota = request.scope.get("route")
            path = rota.path if rota is not None else "unmatched"

            HTTP_REQUESTS.labels(
                self.service,
                self.node,
                request.method,
                path,
                str(status),
            ).inc()
            HTTP_DURATION.labels(
                self.service,
                self.node,
                request.method,
                path,
            ).observe(duracao)
            self.logger.info(
                "requisicao http",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "status": status,
                    "latency_ms": round(duracao * 1000, 2),
                },
            )

            if "response" in locals():
                response.headers["X-Request-ID"] = request_id
            _request_id.reset(token)

        return response


def resposta_metricas():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
