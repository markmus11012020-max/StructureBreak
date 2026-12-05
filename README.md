# StructureBreak

Торговый комплекс для USDⓈ-M фьючерсов Binance (BTCUSDT, PAXGUSDT) со стратегией BOS/CHoCH, профилем объёма, детерминированным ядром, ИИ-агентом и HITL.

## Документы

- [Техническое задание](TZ_StructureBreak.md) — основная спецификация проекта.
- [Техническое задание (PDF)](TZ_StructureBreak.pdf) — версия для печати и согласования.
- [Архитектура](docs/architecture.md) — компоненты и границы сервисов.
- [Стратегия](docs/strategy.md) — формализация BOS/CHoCH, зон и профиля объёма.
- [Инструкция пользователя](docs/user-guide.md) — простой порядок работы с панелью.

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
2. Войдите под owner-аккаунтом (регистрация закрыта, `ALLOW_PUBLIC_REGISTRATION=false`).
3. В **Settings** включите 2FA (TOTP).
4. Binance API уже подключён; ключ хранится зашифрованным в PostgreSQL.
5. SSH: `ssh structurebreak` (deploy) или `ssh structurebreak-root` (root, key-only).

> Доступ ограничен владельцем: `MAX_TENANTS=1`, чужие регистрации возвращают 403.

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

- Живые данные Binance USDⓈ-M: тикер, klines, зоны, профиль объёма, контекст W1/D1/H4/H1/M15/M5.
- Детерминированное ядро: свинги, BOS/CHoCH, sweep, конфликт HTF/LTF, confidence, AUTO/HITL/NO_TRADE.
- **Execution mode PAPER/LIVE**: по умолчанию PAPER; LIVE отправляет реальные ордера на Binance только после approve каждой сделки, требует confirm `LIVE` и TOTP (если включён).
- **Paper trading worker**: каждые 60 секунд оценивает BTCUSDT и PAXGUSDT, открывает виртуальные сделки по AUTO или создаёт HITL-запрос, ведёт mark/PnL/ликвидацию, закрывает по SL/TP.
- Paper risk: 2–5% на сделку, плечо 10–15x, RR 1:2/1:3, max 3 позиции, heat 10%, daily loss 10%, drawdown 20%.
- Cockpit: live BTC/PAXG цена, POC/VAH/VAL, ENTRY/SL/TP/LIQ на графике, paper equity/PnL, HITL approve/reject, kill switch, journal.
- TOTP 2FA, закрытая регистрация, rate limit логина, HttpOnly cookie, API-only за Caddy.
- AI assistant: живой контекст ядра; при валидном `LLM_PRIMARY_API_KEY` — интерпретация, иначе детерминированный fallback.
- Notification outbox для Telegram/VK: события бумаются в БД и отправляются при заданных токенах.
- Загрузка исторических klines Binance Vision (BTCUSDT, PAXGUSDT) в Parquet.
- Baseline-бэктест: structural stop, RR 1:2/1:3, fees, slippage, partial TP, risk halt по drawdown.

### Данные

```bash
python -m structurebreak_data.cli download --symbol BTCUSDT --timeframe 1h --start 2024-01 --end 2024-03 --data-dir data
python -m structurebreak_data.cli download --symbol PAXGUSDT --timeframe 1h --start 2025-06 --end 2026-11 --data-dir data
python -m structurebreak_data.cli inspect --symbol BTCUSDT --timeframe 1h --data-dir data
python -m structurebreak_data.cli download-funding --symbol BTCUSDT --start 2024-01 --end 2024-03 --data-dir data
python -m structurebreak_data.cli download-funding --symbol PAXGUSDT --start 2025-06 --end 2026-11 --data-dir data
```

В cockpit **Data manager** есть форма загрузки Binance Vision:
symbol, timeframe, start/end (YYYY-MM). Задача создаёт `DataJob` и качает
monthly Parquet в фоне; прогресс виден в UI. На production уже загружены
BTCUSDT 1h (2024-01 → 2026-11) и PAXGUSDT 1h (2025-03 → 2026-11).

### Auth / multi-tenant

```bash
curl -c cookies.txt -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"owner@example.com","password":"secret123","tenant_name":"Owner"}'

curl -b cookies.txt http://localhost:8000/api/v1/auth/me
```

При входе API устанавливает HttpOnly cookie `sb_access_token`; JWT также
возвращается в `access_token` для API-клиентов и ботов.
TOTP включается в **Settings** cockpit: `/api/v1/auth/totp/setup`, затем
`/api/v1/auth/totp/enable`. После включения логин требует `totp_code`.
Первый аккаунт можно создать только при пустой БД; после этого регистрация
управляется `ALLOW_PUBLIC_REGISTRATION` и `MAX_TENANTS` (на production — 1 и false).

### Paper trading

Paper worker запускается сервисом `paper-worker` и работает без Binance trade API:

- вход по направлению детерминированного ядра;
- AUTO — автоматический виртуальный вход при confidence ≥ 0.80;
- HITL — запрос в cockpit при 0.50 ≤ confidence < 0.80 или конфликте HTF/LTF;
- SL — recent swing ± 0.5 ATR, TP — 2R/3R;
- позиция закрывается по SL/TP, вручную или kill switch;
- все события пишутся в `events` и `notification_outbox`.

Основные endpoints: `GET /api/v1/paper/state`, `POST /api/v1/paper/start`,
`POST /api/v1/paper/stop`, `POST /api/v1/paper/settings`,
`POST /api/v1/paper/approvals/{id}/approve`, `POST /api/v1/paper/positions/{id}/close`.

### LIVE execution (manual approval)

- Переключатель в **Settings → Execution Mode**; по умолчанию PAPER.
- Для включения LIVE нужен подключённый **live** Binance-ключ, отсутствие открытых paper-позиций, фраза `LIVE` и TOTP-код, если 2FA включён.
- В LIVE worker не открывает сделки сам: он создаёт live-approval, который уходит в cockpit и Telegram.
- Только после approve отправляется реальный MARKET-ордер, затем биржевые STOP_MARKET и TAKE_PROFIT_MARKET (`closePosition=true`).
- `max_notional_usdt` (по умолчанию 100) ограничивает notional; риск 2%, плечо из paper-настроек; проверяется Binance MIN_NOTIONAL.
- `STOP TRADING` выключает LIVE и paper-входы; `Flatten all` закрывает и paper, и live-позиции.
- Binance testnet требует отдельный ключ; текущий live-ключ для testnet не подходит.

Порядок включения LIVE:

1. Остановить paper engine и закрыть открытые paper-позиции.
2. Settings → Execution Mode → указать max notional (например, 100) → ввести `LIVE` → TOTP, если 2FA включён → «Включить LIVE».
3. Дождаться live-approval в cockpit или Telegram; approve отправляет реальный ордер.
4. `STOP TRADING` выключает LIVE, `Flatten all` закрывает позиции.

Учитывайте биржевые минимумы: BTCUSDT MIN_NOTIONAL = 50 USDT, PAXGUSDT = 5 USDT.
При малом депозите и широком BTC-стопе live-approval по BTC может быть отклонён
с сообщением «notional below Binance minimum»; PAXG обычно проходит.

Endpoints: `GET /api/v1/execution/state`, `POST /api/v1/execution/mode`,
`POST /api/v1/execution/close`, а approve/reject — через paper approvals.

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

### Боты и уведомления

```bash
# в .env: TELEGRAM_BOT_TOKEN, TELEGRAM_ADMIN_ID, VK_GROUP_TOKEN, VK_ADMIN_ID, BOT_API_TOKEN
docker compose --profile bots up --build
```

`BOT_API_TOKEN` — внутренний shared secret для запросов бота к API
(заголовок `X-Bot-Token`). Сгенерировать: `openssl rand -hex 32`.

Команды: `/status`, `/positions`, `/pnl`, `/approvals`, `/stop`, `/help`.
Telegram дополнительно поддерживает inline-кнопки подтверждения HITL.
VK работает через Long Poll API и текстовые команды `/approve <id>`, `/reject <id>`.

Уведомления о paper-событиях складываются в `notification_outbox`. Пока токены
пусты, сообщения остаются в очереди; после заполнения токенов и перезапуска
`paper-worker` новые события уходят в Telegram и VK.

### Baseline backtest

```bash
python -m structurebreak_backtest.cli --symbol BTCUSDT --timeframe 1h --data-dir data --start 2024-01-01 --end 2024-03-31
```

Это baseline по структурным событиям, а не полная POI/MTF-стратегия. Результаты не являются гарантией доходности.

## Статус

Paper-trading milestone завершён и задеплоен: live Binance data, детерминированный
сигнал, HITL, risk controls, paper worker, 2FA, notification outbox. Live execution
намеренно выключен. Следующие шаги: валидный LLM-ключ, токены Telegram/VK,
исторические данные на сервере, расширенный POI/MTF-бэктест, затем testnet execution.

## Дисклеймер

Проект не является инвестиционным советником. Торговля фьючерсами связана с риском потери средств. Все решения принимает пользователь.
