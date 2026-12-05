# Runbook: деплой на сервер

## Предварительные условия

- DNS `aillix.tech` и `www` указывают на IP сервера.
- Порты 22, 80, 443 открыты.
- SSH-ключ `structurebreak_deploy` добавлен.
- На сервере установлены Docker, Compose, git, UFW, fail2ban.

## Фактический сервер

- IP: `38.180.147.17`
- Домен: `aillix.tech` (A/AAAA на IP, NS reg.ru)
- ОС: Ubuntu 22.04.5 LTS
- Каталог: `/opt/structurebreak`
- Бэкапы: `/opt/structurebreak-backups`, cron `03:30 UTC`
- Caddy: TLS Let's Encrypt, HTTP/2 + HTTP/3
- UFW: 22, 80, 443; PostgreSQL/Valkey наружу не опубликованы
- fail2ban: jail `sshd`

## Первый деплой

Репозиторий приватный, поэтому первичная заливка выполнена локальным tar/scp.
Для будущих изменений используйте `scripts/sync_to_server.ps1`.

```bash
ssh structurebreak

sudo mkdir -p /opt/structurebreak
sudo chown deploy:deploy /opt/structurebreak
# локально: scp tar + распаковка
cd /opt/structurebreak
cp .env.example .env
```

В `.env` на сервере:

- `APP_ENV=production`
- `SESSION_COOKIE_SECURE=true`
- `ALLOW_PUBLIC_REGISTRATION=true` только до создания первого аккаунта
- `DOMAIN=aillix.tech`
- `ACME_EMAIL=...`
- `POSTGRES_PASSWORD=...` (сгенерировать)
- `DATABASE_URL=postgresql+asyncpg://structurebreak:<пароль>@db:5432/structurebreak`
- `JWT_SECRET=...` (сгенерировать)
- `SECRETS_ENCRYPTION_KEY=...` (Fernet key, сгенерировать и сохранить)
- `BINANCE_API_KEY` / `BINANCE_API_SECRET` оставить пустыми
- `TELEGRAM_BOT_TOKEN` / `TELEGRAM_ADMIN_ID` / `VK_GROUP_TOKEN` / `VK_ADMIN_ID` заполнить для уведомлений
- `BOT_API_TOKEN=...` (internal shared secret для Telegram/VK ботов, заголовок `X-Bot-Token`)
- `PAPER_INTERVAL_SECONDS=60` (интервал paper worker)
- `LLM_PRIMARY_API_KEY` — валидный ключ, иначе AI работает в deterministic fallback

Генерация секретов:

```bash
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Запуск:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f caddy
curl -I https://aillix.tech
```

## Первый аккаунт

1. Открыть `https://aillix.tech`.
2. Зарегистрировать owner.
3. Подключить Binance API-ключ (testnet) или пропустить.
4. После создания аккаунта поставить `ALLOW_PUBLIC_REGISTRATION=false` в `.env`.
5. Перезапустить API:

```bash
docker compose up -d api
```

## Бэкапы

- PostgreSQL: ежедневный `pg_dump` в `/opt/structurebreak-backups` (cron 03:30 UTC).
- Retention: 14 дней; позже добавить S3-копию.
- `.env` и `SECRETS_ENCRYPTION_KEY`: хранить в менеджере секретов.
- Проверять восстановление раз в месяц.

Ручной запуск:

```bash
ssh structurebreak "/opt/structurebreak/scripts/backup_db.sh"
ls -lah /opt/structurebreak-backups
```

## Обновление

С локальной машины:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sync_to_server.ps1 -Services "api web paper-worker"
```

Или вручную:

```bash
# локально
tar -czf $env:TEMP\structurebreak-src.tgz ...
scp -i $env:USERPROFILE\.ssh\structurebreak_open $env:TEMP\structurebreak-src.tgz deploy@38.180.147.17:/tmp/
ssh structurebreak "tar -xzf /tmp/structurebreak-src.tgz -C /opt/structurebreak && cd /opt/structurebreak && docker compose up -d --build api web paper-worker"
```

Для `git pull` нужен read-only GitHub deploy key; пока используется tar/scp.

## Paper worker

- Сервис `paper-worker` запускает `structurebreak_api.paper_worker`.
- Работает всегда, но новые входы открывает только при `paper_accounts.is_running=true`.
- Открытые позиции продолжают обслуживаться (mark/PnL/SL/TP) даже после Stop.
- Логи: `docker compose logs -f paper-worker`.
- Состояние: таблицы `paper_accounts`, `paper_positions`, `paper_trades`,
  `paper_approvals`, `notification_outbox`.
- Чтобы остановить новые входы: cockpit **STOP TRADING** или `POST /api/v1/paper/stop`.

## LIVE execution

- Включается только в cockpit **Settings → Execution Mode**, по умолчанию PAPER.
- Требует live Binance-ключ (testnet=false), отсутствие paper-позиций, подтверждение `LIVE` и TOTP при включённом 2FA.
- `paper-worker` в LIVE-режиме создаёт только approvals; реальные ордера отправляются после approve.
- Ордера: MARKET entry + STOP_MARKET/TAKE_PROFIT_MARKET с `closePosition=true`; в hedge-mode передаётся `positionSide`.
- Лимит `max_notional_usdt` по умолчанию 100; риск 2%; мин. notional Binance проверяется.
- `STOP TRADING`/kill switch выключает LIVE; `flatten_all` закрывает позиции по рынку.
- Binance testnet — отдельный ключ и отдельный аккаунт; live-ключ для testnet не работает.

## Данные

- Каталог: `/opt/structurebreak/data` (volume `./data:/app/data`).
- Загрузка: cockpit → **Data manager** → Download, или CLI внутри API:
  ```bash
  docker compose exec -T api python -m structurebreak_data.cli download \
    --symbol BTCUSDT --timeframe 1h --start 2024-01 --end 2026-11 --data-dir data
  ```
- Задачи хранятся в `data_jobs`; прогресс виден в cockpit.
- Если API перезапустился во время загрузки, задача может остаться в `running`;
  проверьте `data_jobs` и перезапустите загрузку.
- Уже загружено: BTCUSDT 1h 2024-01…2026-11, PAXGUSDT 1h 2025-03…2026-11.

## Уведомления

- События пишутся в `events` и `notification_outbox`.
- `paper-worker` каждые 60 секунд отправляет pending-уведомления в Telegram/VK.
- Если токены не заданы, очередь остаётся pending и ничего не отправляется.
- Проверка из cockpit: **Settings → Тест TG/VK** (при настроенных токенах).
- Проверка: `docker compose exec -T db psql -U structurebreak -d structurebreak -c "SELECT status, count(*) FROM notification_outbox GROUP BY status;"`

## Откат

```bash
git log --oneline
git checkout <previous-commit>
docker compose up -d --build
```

## Диагностика

```bash
docker compose ps
docker compose logs --tail=200 api
docker compose logs --tail=100 paper-worker
docker compose logs --tail=100 caddy
curl -sS https://aillix.tech/health
ss -tulpn
```

Быстрая проверка paper:

```bash
docker compose exec -T db psql -U structurebreak -d structurebreak -c \
  "SELECT is_running, halted, last_cycle_at, last_error FROM paper_accounts;"
docker compose exec -T db psql -U structurebreak -d structurebreak -c \
  "SELECT symbol, side, status, pnl, reason, closed_at FROM paper_trades ORDER BY closed_at DESC LIMIT 10;"
docker compose exec -T db psql -U structurebreak -d structurebreak -c \
  "SELECT event, title, status FROM notification_outbox ORDER BY created_at DESC LIMIT 10;"
```

> fail2ban может временно блокировать IP при частых SSH-подключениях.
> Используйте один `ssh` на пачку команд или скрипт, не десятки подряд.
