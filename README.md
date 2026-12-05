# StructureBreak

Торговый комплекс для USDⓈ-M фьючерсов Binance (BTCUSDT, PAXGUSDT) со стратегией BOS/CHoCH, профилем объёма, детерминированным ядром, ИИ-агентом и HITL.

## Документы

- [Техническое задание](TZ_StructureBreak.md) — основная спецификация проекта.
- [Техническое задание (PDF)](TZ_StructureBreak.pdf) — версия для печати и согласования.
- [Архитектура](docs/architecture.md) — компоненты и границы сервисов.
- [Стратегия](docs/strategy.md) — формализация BOS/CHoCH, зон и профиля объёма.

Пересборка PDF:

```bash
pip install -e ".[docs]"
python scripts/build_tz_pdf.py
```

## Стек

- Python 3.12, FastAPI, SQLAlchemy 2, Alembic
- PostgreSQL 16 + pgvector
- Valkey + Taskiq
- React + Vite + TypeScript
- Lightweight Charts
- aiogram 3, vkbottle
- OpenCode inference (`deepseek-v4.1-flash`)

## Production

- Web: https://aillix.tech
- API health: https://aillix.tech/health
- Сервер: Tokyo, Ubuntu 22.04.5 LTS
- Деплой: Docker Compose + Caddy (Let's Encrypt)
- SSH: `ssh structurebreak` (ключ `~/.ssh/structurebreak_open`)

Runbook: [docs/runbooks/deploy.md](docs/runbooks/deploy.md), [docs/runbooks/server-access.md](docs/runbooks/server-access.md).

### Первый вход

1. Откройте https://aillix.tech.
2. Нажмите **«Первый запуск? Создать аккаунт»**.
3. Создайте owner-аккаунт и подключите Binance API (лучше testnet) или пропустите шаг.
4. После создания первого аккаунта публичная регистрация закрыта.
5. SSH: `ssh structurebreak` (deploy) или `ssh structurebreak-root` (root, key-only).

## Быстрый старт (Docker)

```bash
cp .env.example .env
docker compose up --build
```

- Web: http://localhost:5173
- API: http://localhost:8000
- API docs: http://localhost:8000/docs

## Локальная разработка

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
uvicorn structurebreak_api.main:app --reload
```

Frontend:

```bash
cd apps/web
npm install
npm run dev
```

## Структура

```
apps/api                 FastAPI
apps/web                 React/Vite cockpit
packages/core            структура, зоны, профиль объёма, риск
packages/data            Binance Vision downloader, Parquet
services/engine          торговый движок
services/execution       OMS + Binance connector
services/ai              ИИ-агент
services/notifier        Telegram/VK
infra                    Docker, мониторинг
tests                    unit/integration
```

## Что уже работает

- Загрузка исторических klines Binance Vision (BTCUSDT, PAXGUSDT) в Parquet.
- Расчёт зон проторговки и профиля объёма (POC/VAH/VAL/HVN/LVN) по 1m–1h данным.
- Детерминированное ядро: свинги, BOS/CHoCH, sweep, конфликт HTF/LTF, confidence, AUTO/HITL/NO_TRADE.
- Baseline-бэктест: structural stop, RR 1:2/1:3, fees, slippage, partial TP, risk halt по drawdown.
- FastAPI: demo/real candles, zones, positions, risk, backtests, AI chat, kill switch, HITL approvals.
- Auth: регистрация/логин, JWT, bcrypt, TOTP, лимит 3 tenant.
- React/Vite cockpit: график, зоны, профиль объёма, P&L/ликвидация, risk dashboard, AI-панель, approvals.
- Binance execution connector (REST, testnet/prod, trade-only).
- Notification fan-out VK + Telegram.

### Данные

```bash
python -m structurebreak_data.cli download --symbol BTCUSDT --timeframe 1h --start 2024-01 --end 2024-03 --data-dir data
python -m structurebreak_data.cli download --symbol PAXGUSDT --timeframe 1h --start 2025-06 --end 2026-11 --data-dir data
python -m structurebreak_data.cli inspect --symbol BTCUSDT --timeframe 1h --data-dir data
python -m structurebreak_data.cli download-funding --symbol BTCUSDT --start 2024-01 --end 2024-03 --data-dir data
python -m structurebreak_data.cli download-funding --symbol PAXGUSDT --start 2025-06 --end 2026-11 --data-dir data
```

### Auth / multi-tenant

```bash
curl -c cookies.txt -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"owner@example.com","password":"secret123","tenant_name":"Owner"}'

curl -b cookies.txt http://localhost:8000/api/v1/auth/me
```

При входе API устанавливает HttpOnly cookie `sb_access_token`; JWT также
возвращается в `access_token` для API-клиентов и ботов.
TOTP включается, если при регистрации передан `totp_secret`.
Первый аккаунт можно создать всегда; после этого регистрация управляется
`ALLOW_PUBLIC_REGISTRATION` и `MAX_TENANTS`.

### Production: aillix.tech

1. A-записи DNS:
   - `@` → IP токийского сервера;
   - `www` → IP токийского сервера.
2. На сервере:
   ```bash
   cp .env.example .env
   # заполнить секреты, домен, пароль БД
   # SESSION_COOKIE_SECURE=true
   # ALLOW_PUBLIC_REGISTRATION=false после создания первого аккаунта
   docker compose up -d --build
   ```
3. Открыть `https://aillix.tech` — Caddy выпустит Let's Encrypt TLS автоматически.
4. Первый пользователь регистрируется через экран входа, затем регистрация закрывается.

Порты 80/443 открыты для Caddy. Web-контейнер слушает только `127.0.0.1:5173`
и доступен снаружи только через Caddy.

### Боты

```bash
# в .env: TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS, VK_GROUP_TOKEN, VK_GROUP_ID, VK_ALLOWED_IDS
docker compose --profile bots up --build
```

Команды: `/status`, `/positions`, `/pnl`, `/approvals`, `/stop`, `/help`.
Telegram дополнительно поддерживает inline-кнопки подтверждения HITL.
VK работает через Long Poll API и текстовые команды `/approve <id>`, `/reject <id>`.

### Baseline backtest

```bash
python -m structurebreak_backtest.cli --symbol BTCUSDT --timeframe 1h --data-dir data --start 2024-01-01 --end 2024-03-31
```

Это baseline по структурным событиям, а не полная POI/MTF-стратегия. Результаты не являются гарантией доходности.

## Статус

Проект находится в активной разработке. Следующие шаги: POI/MTF-вход, funding в бэктесте, Taskiq-воркеры, auth/мультитенантность, Telegram/VK-боты, live-testnet, деплой в Токио.

## Дисклеймер

Проект не является инвестиционным советником. Торговля фьючерсами связана с риском потери средств. Все решения принимает пользователь.
