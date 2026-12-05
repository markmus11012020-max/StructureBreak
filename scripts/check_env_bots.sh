#!/usr/bin/env bash
# Inspect production integration settings without printing secrets.
set -euo pipefail
cd /opt/structurebreak

for name in LLM_PRIMARY_API_KEY TELEGRAM_BOT_TOKEN VK_GROUP_TOKEN BOT_API_TOKEN; do
  value="$(grep -E "^${name}=" .env | head -1 | cut -d= -f2- || true)"
  echo "${name}: length=${#value}"
  case "$value" in
    "") echo "  status=empty" ;;
    *CHANGE_ME*) echo "  status=placeholder" ;;
    *) echo "  status=set" ;;
  esac
done

for name in TELEGRAM_ADMIN_ID VK_ADMIN_ID TELEGRAM_ALLOWED_IDS VK_ALLOWED_IDS; do
  value="$(grep -E "^${name}=" .env | head -1 | cut -d= -f2- || true)"
  echo "${name}=${value:-<empty>}"
done

echo "== containers"
docker compose ps -a

echo "== health"
docker compose exec -T api curl -sS 'http://127.0.0.1:8000/health' || true
echo
