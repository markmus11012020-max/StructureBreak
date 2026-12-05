#!/usr/bin/env bash
# Post-deploy production smoke test. Run on the server from /opt/structurebreak.
set -euo pipefail
cd /opt/structurebreak

USER_ID="$(docker compose exec -T db psql -t -A -U structurebreak -d structurebreak -c 'SELECT id FROM users LIMIT 1' | tr -d '\r')"
TENANT_ID="$(docker compose exec -T db psql -t -A -U structurebreak -d structurebreak -c 'SELECT tenant_id FROM users LIMIT 1' | tr -d '\r')"
TOKEN="$(docker compose exec -T api python -c "import os,jwt,time; print(jwt.encode({'sub':'${USER_ID}','tenant_id':'${TENANT_ID}','role':'owner','exp':int(time.time())+600},os.environ['JWT_SECRET'],algorithm='HS256'))")"
AUTH="Authorization: Bearer ${TOKEN}"

echo "== services"
docker compose ps --format 'table {{.Name}}\t{{.Status}}'

echo "== paper"
docker compose exec -T api curl -sS -H "$AUTH" 'http://127.0.0.1:8000/api/v1/paper/state' \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); a=d["account"]; print("running", a["is_running"], "halted", a["halted"], "equity", a["equity"], "open_positions", len(d["positions"]), "approvals", len(d["approvals"]), "last_error", a["last_error"])'

echo "== execution"
docker compose exec -T api curl -sS -H "$AUTH" 'http://127.0.0.1:8000/api/v1/execution/state'
echo

echo "== coverage"
docker compose exec -T api curl -sS -H "$AUTH" 'http://127.0.0.1:8000/api/v1/data/coverage'

echo "== data download smoke"
docker compose exec -T api curl -sS -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"symbol":"BTCUSDT","timeframe":"1d","start":"2025-01","end":"2025-01"}' \
  'http://127.0.0.1:8000/api/v1/data/download'
echo
sleep 8
docker compose exec -T api curl -sS -H "$AUTH" 'http://127.0.0.1:8000/api/v1/data/jobs' \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); print([(j["symbol"], j["timeframe"], j["status"], j["progress"]) for j in d[:3]])'

echo "== outbox"
docker compose exec -T db psql -U structurebreak -d structurebreak -c \
  "SELECT status, count(*) FROM notification_outbox GROUP BY status;"

echo "== health"
docker compose exec -T api curl -sS 'http://127.0.0.1:8000/health'
echo
