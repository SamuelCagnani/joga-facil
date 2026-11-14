#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

DOMAIN="${DOMAIN:-}"
EMAIL="${EMAIL:-}"
STAGING="${STAGING:-0}"

if [ -z "$DOMAIN" ] || [ -z "$EMAIL" ]; then
  echo "Uso: DOMAIN=jogafacil.duckdns.org EMAIL=voce@exemplo.com $0" >&2
  echo "Para testar: STAGING=1 DOMAIN=... EMAIL=... $0" >&2
  exit 1
fi

if docker info >/dev/null 2>&1; then
  DOCKER="docker"
else
  DOCKER="sudo docker"
fi

mkdir -p certbot/conf certbot/www

python3 - "$DOMAIN" <<'PY'
import sys
from pathlib import Path

dominio = sys.argv[1]
template = Path("frontend/nginx-ssl.conf.template").read_text(encoding="utf-8")
Path("frontend/nginx-ssl.conf").write_text(
    template.replace("${DOMAIN}", dominio),
    encoding="utf-8",
)
PY

echo "subindo o nginx em HTTP para o desafio ACME"
$DOCKER compose up -d

echo "aguardando o nginx responder"
for _ in $(seq 1 30); do
  if curl -s -o /dev/null "http://127.0.0.1/.well-known/acme-challenge/ping"; then
    break
  fi
  sleep 2
done

EXTRA=""
if [ "$STAGING" = "1" ]; then
  EXTRA="--staging --cert-name ${DOMAIN}-staging"
else
  EXTRA="--cert-name ${DOMAIN}"
fi

$DOCKER run --rm \
  -v "$PWD/certbot/conf:/etc/letsencrypt" \
  -v "$PWD/certbot/www:/var/www/certbot" \
  certbot/certbot certonly --webroot -w /var/www/certbot \
  -d "$DOMAIN" --email "$EMAIL" --agree-tos --no-eff-email $EXTRA

if [ "$STAGING" = "0" ]; then
  $DOCKER compose -f docker-compose.yml -f docker-compose.tls.yml up -d frontend
  echo "TLS ativado para https://$DOMAIN"
else
  echo "Certificado de staging emitido. Rode sem STAGING=1 para producao."
fi
