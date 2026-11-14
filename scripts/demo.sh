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

echo "== containers =="
$DOCKER compose ps

echo
echo "== autenticacao =="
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

echo "admin, owner e organizer autenticados"

echo
echo "== status inicial das replicas =="
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

echo
echo "== criando uma quadra nova para o teste =="
CID=$(curl -s -X POST "$BASE/courts" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_OWNER" \
  -d "{\"name\":\"Quadra Demo $RANDOM\",\"address\":\"Rua Demo $RANDOM\",\"price_per_hour\":100}" \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
echo "quadra: $CID"

echo
echo "== criando partida =="
curl -s -w "\nHTTP %{http_code}\n" -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -H 'Idempotency-Key: demo-principal' \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada Demo\",\"date\":\"2030-01-01\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}"

echo
echo "== status depois da escrita =="
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

LEADER=$(curl -s "$BASE/replica1/cluster/status" \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["leader_id"])')
FOLLOWER=$(( LEADER % 3 + 1 ))

echo
echo "== pausando replicacao da replica $FOLLOWER =="
curl -s -X POST "$BASE/replica$FOLLOWER/admin/lag" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ADMIN" \
  -d '{"enabled":true}'
echo

echo
echo "== criando segunda partida com a replica $FOLLOWER atrasada =="
curl -s -w "\nHTTP %{http_code}\n" -X POST "$BASE/matches" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ORGANIZER" \
  -H 'Idempotency-Key: demo-atrasada' \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada Atrasada\",\"date\":\"2030-01-02\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}"

echo
echo "== versoes (esperado: replica $FOLLOWER atrasada) =="
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

echo
echo "== retomando replicacao da replica $FOLLOWER =="
curl -s -X POST "$BASE/replica$FOLLOWER/admin/lag" \
  -H 'Content-Type: application/json' \
  -H "$AUTH_ADMIN" \
  -d '{"enabled":false}'
echo
sleep 3

echo
echo "== versoes depois de retomar (esperado: iguais) =="
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

echo
echo "== concorrencia: 5 POSTs no mesmo horario =="
rm -f /tmp/jogafacil_status_*
for i in 1 2 3 4 5; do
  (
    curl -s -o "/tmp/jogafacil_resp_$i" -w "%{http_code}" \
      -X POST "$BASE/matches" \
      -H 'Content-Type: application/json' \
      -H "$AUTH_ORGANIZER" \
      -H "Idempotency-Key: concorrente-$i" \
      -d "{\"court_id\":\"$CID\",\"title\":\"Concorrente $i\",\"date\":\"2030-01-03\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}" \
      > "/tmp/jogafacil_status_$i"
  ) &
done
wait
for i in 1 2 3 4 5; do
  echo "POST $i -> HTTP $(cat /tmp/jogafacil_status_$i)"
done

echo
echo "== eleicao: derrubando o lider match-$LEADER =="
$DOCKER compose stop "match-$LEADER" >/dev/null 2>&1
sleep 5

for n in 1 2 3; do
  if [ "$n" != "$LEADER" ]; then
    curl -s "$BASE/replica$n/cluster/status" || true
    echo
  fi
done

echo
echo "== religando o antigo lider match-$LEADER =="
$DOCKER compose start "match-$LEADER" >/dev/null 2>&1
sleep 7

echo
echo "== status final =="
for n in 1 2 3; do
  curl -s "$BASE/replica$n/cluster/status"
  echo
done

echo
echo "== fim da demonstracao =="
