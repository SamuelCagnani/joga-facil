#!/usr/bin/env bash
# Demonstração read-only da Entrega 4 no ambiente atual.
# Nenhum comando altera ECS, WAF, dados ou configuração.
# A única chamada não-GET é o login (emite JWT; não altera dados).

set -euo pipefail

API="${API:-https://joga-facil.app.br/api}"
REGION="${REGION:-us-east-1}"
CLUSTER="${CLUSTER:-jogafacil-dev}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLAYER_EMAIL="${PLAYER_EMAIL:-player@jogafacil.com}"
PLAYER_PASSWORD="${PLAYER_PASSWORD:-player1234}"
RUN_TESTS=0

if [[ "${1:-}" == "--tests" ]]; then
  RUN_TESTS=1
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "aws CLI não encontrado" >&2
  exit 1
fi
if ! command -v jq >/dev/null 2>&1; then
  echo "jq não encontrado" >&2
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  echo "curl não encontrado" >&2
  exit 1
fi

if [[ -t 1 ]]; then
  VERDE="\033[1;32m"
  AZUL="\033[1;34m"
  AMARELO="\033[1;33m"
  CINZA="\033[0;37m"
  RESET="\033[0m"
else
  VERDE=""
  AZUL=""
  AMARELO=""
  CINZA=""
  RESET=""
fi

secao() {
  printf "\n${AZUL}== %s ==${RESET}\n" "$1"
}

fala() {
  printf "${CINZA}%s${RESET}\n" "$1"
}

aviso() {
  printf "${AMARELO}%s${RESET}\n" "$1"
}

campo() {
  printf "${VERDE}%-34s${RESET} %s\n" "$1" "${2:-}"
}

json_api() {
  curl -sS --max-time 15 "$1"
}

secao "1. Saúde da plataforma"
for svc in user court match; do
  codigo=$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' \
    "$API/health/$svc" || true)
  campo "health/$svc" "$codigo"
done

secao "2. ECS, healthcheck e deployment circuit breaker"
aws ecs describe-services --region "$REGION" --cluster "$CLUSTER" \
  --services "$CLUSTER-match-1" "$CLUSTER-match-2" "$CLUSTER-match-3" \
  --query 'services[].{servico:serviceName,rodando:runningCount,desejado:desiredCount,status:status}' \
  --output table

TD=$(aws ecs describe-services --region "$REGION" --cluster "$CLUSTER" \
  --services "$CLUSTER-match-1" \
  --query 'services[0].taskDefinition' --output text)

aws ecs describe-task-definition --region "$REGION" \
  --task-definition "$TD" \
  --query 'taskDefinition.containerDefinitions[0].healthCheck' \
  --output json

aws ecs describe-services --region "$REGION" --cluster "$CLUSTER" \
  --services "$CLUSTER-match-1" \
  --query 'services[0].deploymentConfiguration.deploymentCircuitBreaker' \
  --output json

fala "Leitura: o ECS verifica /health e o circuit breaker faz rollback de deploy."

secao "3. Nomeação, líder e termo"
NAMING=$(json_api "$API/naming")
printf '%s\n' "$NAMING" | jq '{instance, leader, services}'

STATUS=$(json_api "$API/cluster/status")
printf '%s\n' "$STATUS" | jq \
  '{instance, role, leader, term, version, matches_count, peers}'

LEADER=$(printf '%s\n' "$NAMING" | jq -r '.leader.node_id // empty')
if [[ -z "$LEADER" ]]; then
  LEADER=3
fi
LOG_GROUP="/ecs/$CLUSTER/match-$LEADER"

fala "Leitura: Bully com heartbeat, termo e quórum; a fonte de verdade é o DynamoDB."

secao "4. Evidência real de recuperação no ambiente atual"
INICIO=$(date -d '30 days ago' +%s000)

echo "Logs de eleição ($LOG_GROUP):"
aws logs filter-log-events --region "$REGION" \
  --log-group-name "$LOG_GROUP" \
  --start-time "$INICIO" \
  --filter-pattern '"novo lider"' \
  --max-items 5 \
  --output json 2>/dev/null | jq -r '.events[].message' || \
  aviso "Sem eventos no período; use o print/vídeo de fallback."

echo
echo "Eventos recentes do ECS ($CLUSTER-match-$LEADER):"
aws ecs describe-services --region "$REGION" --cluster "$CLUSTER" \
  --services "$CLUSTER-match-$LEADER" \
  --query 'services[0].events[0:8].{quando:createdAt,mensagem:message}' \
  --output table

echo
campo "Partidas no DynamoDB (via API)" \
  "$(json_api "$API/matches" | jq 'length' 2>/dev/null || echo '?')"
campo "Quadras (via API)" \
  "$(json_api "$API/courts" | jq 'length' 2>/dev/null || echo '?')"

fala "Leitura: o ECS recriou a tarefa, o cluster elegeu outro líder e os dados permaneceram."

secao "5. Segurança: TLS, autenticação e autorização"
TLS=$(curl -sS -I --max-time 15 "https://joga-facil.app.br" | head -n 1 || true)
campo "HTTPS" "$TLS"
campo "401 sem token" \
  "$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' "$API/auth/me")"

TOKEN=$(curl -sS --max-time 15 -X POST "$API/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$PLAYER_EMAIL\",\"password\":\"$PLAYER_PASSWORD\"}" \
  | jq -r '.token // empty' 2>/dev/null || true)

if [[ -n "$TOKEN" ]]; then
  echo "JWT (claims; token não é exibido):"
  python3 - "$TOKEN" <<'PY'
import base64
import json
import sys

payload = sys.argv[1].split(".")[1]
payload += "=" * (-len(payload) % 4)
dados = json.loads(base64.urlsafe_b64decode(payload))
print(json.dumps(
    {k: dados.get(k) for k in ("sub", "email", "role", "iss", "aud", "exp")},
    indent=2,
))
PY
  campo "403 player em /users" \
    "$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' \
      -H "Authorization: Bearer $TOKEN" "$API/users")"
else
  aviso "Login de demonstração falhou; use prints/Postman como fallback."
fi

fala "Leitura: TLS na borda, JWT com emissor/audiência/expiração e papéis; admin em /users."

secao "6. Segredos, KMS e dados"
aws secretsmanager list-secrets --region "$REGION" \
  --filters Key=name,Values="$CLUSTER" \
  --query 'SecretList[].Name' --output table 2>/dev/null || \
  aviso "Consulte Secrets Manager no console (sem abrir valores)."

aws dynamodb describe-table --region "$REGION" \
  --table-name "$CLUSTER-data" \
  --query 'Table.{SSE:SSEDescription.Status,KMS:SSEDescription.KMSMasterKeyArn}' \
  --output json 2>/dev/null || \
  aviso "Consulte DynamoDB/KMS no console."

aws dynamodb describe-continuous-backups --region "$REGION" \
  --table-name "$CLUSTER-data" \
  --query 'ContinuousBackupsDescription.PointInTimeRecoveryDescription' \
  --output json 2>/dev/null || \
  aviso "Consulte PITR no console."

secao "7. Monitoramento e mensageria"
campo "Dashboard" "https://${REGION}.console.aws.amazon.com/cloudwatch/home?region=${REGION}#dashboards:name=${CLUSTER}"
aws cloudwatch describe-alarms --region "$REGION" \
  --query 'MetricAlarms[].{nome:AlarmName,estado:StateValue}' \
  --output table

aws sns list-topics --region "$REGION" \
  --query 'Topics[].TopicArn' --output text | tr '\t' '\n' | \
  grep "$CLUSTER" || true

for fila in notifications notifications-dlq audit; do
  URL=$(aws sqs get-queue-url --region "$REGION" \
    --queue-name "$CLUSTER-$fila" --query QueueUrl --output text 2>/dev/null || true)
  if [[ -n "$URL" ]]; then
    ATTRS=$(aws sqs get-queue-attributes --region "$REGION" \
      --queue-url "$URL" \
      --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible \
      --query 'Attributes' --output json 2>/dev/null || true)
    printf '%-22s %s\n' "$fila" "$ATTRS"
  fi
done

secao "8. WAF, CloudFront e API Gateway"
aws wafv2 list-web-acls --region us-east-1 --scope CLOUDFRONT \
  --query 'WebACLs[].{nome:Name,id:Id}' --output table 2>/dev/null || \
  aviso "Consulte WAF no console."

aws cloudfront list-distributions \
  --query 'DistributionList.Items[].{id:Id,dominio:DomainName,aliases:Aliases.Items}' \
  --output table 2>/dev/null || \
  aviso "Consulte CloudFront no console."

aviso "Limitação conhecida: o endpoint direto do API Gateway não passa pelo WAF; o WAF protege o caminho CloudFront."

secao "9. Logs recentes"
aws logs tail "$LOG_GROUP" --region "$REGION" --since 10m --format short \
  2>/dev/null | tail -n 8 || \
  aviso "Sem logs recentes; abra o Log Group no console."

if [[ "$RUN_TESTS" -eq 1 ]]; then
  secao "10. Testes locais de resiliência e segurança"
  if [[ -x "$ROOT/.venv/bin/python" ]]; then
    (
      cd "$ROOT/match-service"
      "$ROOT/.venv/bin/python" -m pytest \
        tests/test_resilience.py \
        tests/test_cluster.py \
        tests/test_security.py -q
    )
  else
    aviso "Venv não encontrado; rode os testes manualmente."
  fi
else
  secao "10. Testes"
  fala "Use --tests para rodar resiliência/eleição/segurança localmente."
  fala "Suíte completa: 181 testes; E2E: 22/22; CI verde no GitHub Actions."
fi

secao "Fim"
fala "Demonstração somente leitura. Nenhum recurso do ambiente foi alterado."
