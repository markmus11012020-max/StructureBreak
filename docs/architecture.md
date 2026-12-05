# Архитектура StructureBreak

## 1. Принципы

- **Детерминированное ядро** считает структуру, зоны, профиль объёма, риск, PnL и ликвидацию.
- **ИИ-агент** получает facts pack и интерпретирует его. Он не считает индикаторы и не исполняет ордера.
- **Single-writer** на каждый Binance-аккаунт.
- **Мультитенантность** до трёх пользователей, у каждого свой аккаунт и API-ключи.
- **HITL** для неопределённых входов и критических действий.
- **Один strategy core** для backtest, paper и live.

## 2. Компоненты

```
apps/web (React/Vite)
        │
apps/api (FastAPI) ── auth, REST, SSE/WS
        │
Valkey Streams ── events, locks, queue (Taskiq)
        │
┌───────┼────────────┬──────────────┐
│       │            │              │
engine  execution    ai             notifier
│       │            │              │
core    Binance      OpenCode       Telegram
data    REST/WS      inference      VK
```

### apps/api

- REST API, OpenAPI, health, auth, tenants.
- Отдаёт UI данные, принимает approvals, запускает backtests.
- Не исполняет ордера напрямую.

### services/engine

- Читает конфиг стратегии из БД.
- Строит структуру, зоны, профиль объёма.
- Формирует сигнал, confidence, конфликт-флаги.
- Пишет события в Valkey Streams.
- Не отправляет ордера.

### services/execution

- OMS: ордера, позиции, PnL, ликвидация, reconciliation.
- Binance USDⓈ-M REST/WS.
- Risk pre-trade checks.
- Kill switch.
- Один процесс на аккаунт, лидер-лок в Valkey.

### services/ai

- OpenCode inference, `deepseek-v4.1-flash`.
- Facts pack от engine/execution.
- Интерпретация конфликтов, новостей, риска.
- Предложения действий; HITL.
- RAG по стратегии, журналу, новостям.

### services/notifier

- Telegram (aiogram 3), VK (vkbottle).
- Все действия сделки — в оба канала.
- Approvals с 2FA.

## 3. Данные

- Binance Vision → Parquet (partitioned by symbol/timeframe/year/month).
- DuckDB/Polars для research и агрегаций.
- PostgreSQL для транзакционного состояния.
- pgvector для RAG.
- Valkey для streams, locks, rate limits.

## 4. Мультитенантность

- `tenant_id` во всех бизнес-сущностях.
- PostgreSQL Row-Level Security.
- Отдельные API-ключи и execution worker на аккаунт.
- Уведомления и AI-контекст изолированы.
- Админ видит health и квоты, но не секреты.

## 5. Решение AUTO / HITL / NO_TRADE

1. Ядро считает `confidence`.
2. Ядро определяет `conflict` (HTF vs LTF, W1 vs D1/H4).
3. Ядро проверяет риск.
4. Если всё согласовано и confidence ≥ auto_threshold → AUTO.
5. Если конфликт/новости/пограничный confidence → HITL.
6. Если структура противоречива/риск не проходит → NO_TRADE.
7. ИИ объясняет решение человеку, но не меняет его.

## 6. Развёртывание

- Токио, Docker Compose.
- PostgreSQL + pgvector, Valkey.
- Caddy/Nginx, TLS.
- Prometheus/Grafana/Loki/Sentry.
- Бэкапы в S3-совместимое хранилище.
