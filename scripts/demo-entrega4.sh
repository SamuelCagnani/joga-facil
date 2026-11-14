#!/usr/bin/env bash
set -euo pipefail

BASE="${BASE:-http://localhost}"
cd "$(dirname "$0")/.."

if docker info >/dev/null 2>&1; then
  DOCKER="docker"
else
  DOCKER="sudo docker"
fi

login() {
  local email="$1"
  local senha="$2"
  curl -s -X POST "$BASE/auth/login" \
    -H 'Content-Type: application/json' \
    -d "{\"email\":\"$email\",\"password\":\"$senha\"}" \
    | python3 -c 'import sys,json; print(json.load(sys.stdin).get("token",""))'
}

status_http() {
  curl -s -o /tmp/jogafacil_resposta -w "%{http_code}" "$@"
}

campo_json() {
  python3 -c "import sys,json; print(json.load(sys.stdin).get('$1',''))"
}

echo "== 1. containers e healthchecks =="
$DOCKER compose ps

echo
echo "== 2. autenticacao e autorizacao =="
ADMIN_TOKEN=$(login admin@jogafacil.com admin1234)
OWNER_TOKEN=$(login owner@jogafacil.com owner1234)
ORGANIZER_TOKEN=$(login organizer@jogafacil.com organizer1234)

if [ -z "$ADMIN_TOKEN" ] || [ -z "$OWNER_TOKEN" ] || [ -z "$ORGANIZER_TOKEN" ]; then
  echo "Falha ao autenticar. Confira os usuarios de demonstracao." >&2
  exit 1
fi

AUTH_ADMIN="Authorization: Bearer $ADMIN_TOKEN"
AUTH_OWNER="Authorization: Bearer $OWNER_TOKEN"
AUTH_ORGANIZER="Authorization: Bearer $ORGANIZER_TOKEN"

echo "login admin/owner/organizer: ok"

EMAIL="demo$RANDOM@jogafacil.com"
REGISTRO=$(curl -s -X POST "$BASE/auth/register" \
  -H 'Content-Type: application/json' \
  -d "{\"name\":\"Demo\",\"email\":\"$EMAIL\",\"password\":\"demo1234\"}")
echo "registro: $REGISTRO"

PLAYER_TOKEN=$(echo "$REGISTRO" | campo_json token)
echo "GET /auth/me com token: HTTP $(status_http "$BASE/auth/me" -H "Authorization: Bearer $PLAYER_TOKEN")"
echo "GET /auth/me sem token: HTTP $(status_http "$BASE/auth/me")"
echo "POST /courts como PLAYER: HTTP $(status_http -X POST "$BASE/courts" \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $PLAYER_TOKEN" \
  -d '{"name":"Sem Permissao","address":"Rua X","price_per_hour":10}')"

echo
echo "== 3. HTTPS =="
if [[ "$BASE" == https://* ]]; then
  curl -sI "$BASE" | head -n 1
else
  echo "BASE=$BASE (HTTP). Use BASE=https://SEU_DOMINIO para validar o TLS."
fi

echo
echo "== 4. escrita com idempotencia =="
CID=$(curl -s -X POST "$BASE/courts" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_OWNER" \
  -d "{\"name\":\"Arena Demo $RANDOM\",\"address\":\"Rua Demo $RANDOM\",\"price_per_hour\":100}" \
  | campo_json id)
echo "quadra: $CID"

CHAVE="entrega4-$RANDOM"
PRIMEIRA=$(curl -s -w '\n%{http_code}' -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -H "Idempotency-Key: $CHAVE" \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada E4\",\"date\":\"2030-03-01\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}")
SEGUNDA=$(curl -s -w '\n%{http_code}' -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -H "Idempotency-Key: $CHAVE" \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada E4\",\"date\":\"2030-03-01\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}")
echo "primeira escrita: HTTP $(echo "$PRIMEIRA" | tail -n 1)"
echo "replay: HTTP $(echo "$SEGUNDA" | tail -n 1)"

echo
echo "== 5. concorrencia =="
rm -f /tmp/jogafacil_e4_status_*
for i in 1 2 3 4 5; do
  (
    curl -s -o "/tmp/jogafacil_e4_resp_$i" -w "%{http_code}" \
      -X POST "$BASE/matches" \
      -H 'Content-Type: application/json' \
      -H "$AUTH_ORGANIZER" \
      -H "Idempotency-Key: e4-concorrente-$i" \
      -d "{\"court_id\":\"$CID\",\"title\":\"Concorrente $i\",\"date\":\"2030-03-02\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}" \
      > "/tmp/jogafacil_e4_status_$i"
  ) &
done
wait
for i in 1 2 3 4 5; do
  echo "POST $i -> HTTP $(cat /tmp/jogafacil_e4_status_$i)"
done

echo
echo "== 6. consistencia eventual =="
LEADER=$(curl -s "$BASE/replica1/cluster/status" | campo_json leader_id)
FOLLOWER=$(( LEADER % 3 + 1 ))
curl -s -X POST "$BASE/replica$FOLLOWER/admin/lag" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ADMIN" \
  -d '{"enabled":true}' >/dev/null
curl -s -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -H "Idempotency-Key: e4-atrasada-$RANDOM" \
  -d "{\"court_id\":\"$CID\",\"title\":\"Atrasada\",\"date\":\"2030-03-03\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}" >/dev/null
echo "replica $FOLLOWER pausada:"
curl -s "$BASE/replica$FOLLOWER/cluster/status"
echo
curl -s -X POST "$BASE/replica$FOLLOWER/admin/lag" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ADMIN" \
  -d '{"enabled":false}' >/dev/null
sleep 4
echo "depois de retomar:"
curl -s "$BASE/replica$FOLLOWER/cluster/status"
echo

echo
echo "== 7. eleicao e recuperacao do lider =="
LEADER=$(curl -s "$BASE/replica1/cluster/status" | campo_json leader_id)
echo "lider atual: match-$LEADER"
$DOCKER compose stop "match-$LEADER" >/dev/null 2>&1
sleep 5
for n in 1 2 3; do
  if [ "$n" != "$LEADER" ]; then
    curl -s "$BASE/replica$n/cluster/status"
    echo
  fi
done
$DOCKER compose start "match-$LEADER" >/dev/null 2>&1
sleep 7
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

echo
echo "== 8. persistencia do estado =="
echo "antes do restart:"
curl -s "$BASE/replica1/cluster/status"
echo
$DOCKER compose restart match-1 >/dev/null 2>&1
sleep 6
echo "depois do restart:"
curl -s "$BASE/replica1/cluster/status"
echo

echo
echo "== 9. court-service fora do ar =="
$DOCKER compose stop court-service >/dev/null 2>&1
echo "POST /matches sem court-service: HTTP $(status_http -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -d "{\"court_id\":\"$CID\",\"title\":\"Sem Court\",\"date\":\"2030-03-04\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}")"
echo "resposta: $(cat /tmp/jogafacil_resposta)"
echo "segundo POST com circuito aberto: HTTP $(status_http -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -d "{\"court_id\":\"$CID\",\"title\":\"Sem Court 2\",\"date\":\"2030-03-05\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}")"
echo "resposta: $(cat /tmp/jogafacil_resposta)"
$DOCKER compose start court-service >/dev/null 2>&1
sleep 6
echo "court-service: $(curl -s -o /dev/null -w '%{http_code}' "$BASE/courts")"

echo
echo "== 10. metricas =="
curl -s localhost:8002/metrics | grep -E 'jogafacil_(is_leader|state_version)' | head -n 4
echo "targets do Prometheus:"
curl -s localhost:9090/api/v1/targets \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); [print(t["labels"]["job"], t["health"]) for t in d["data"]["activeTargets"]]'

echo
echo "== 11. logs estruturados =="
$DOCKER compose logs --tail=5 match-3 | tail -n 5

echo
echo "== fim da demonstracao da entrega 4 =="
