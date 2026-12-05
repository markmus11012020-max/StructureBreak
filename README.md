# StructureBreak

Торговый комплекс для USDⓈ-M фьючерсов Binance (BTCUSDT, PAXGUSDT) со стратегией BOS/CHoCH, профилем объёма, детерминированным ядром, ИИ-агентом и HITL.

## Документы

- [Техническое задание](TZ_StructureBreak.md) — основная спецификация проекта.
- [Архитектура](docs/architecture.md) — компоненты и границы сервисов.
- [Стратегия](docs/strategy.md) — формализация BOS/CHoCH, зон и профиля объёма.

## Стек

- Python 3.12, FastAPI, SQLAlchemy 2, Alembic
- PostgreSQL 16 + pgvector
- Valkey + Taskiq
- React + Vite + TypeScript
- Lightweight Charts
- aiogram 3, vkbottle
- OpenCode inference (`deepseek-v4.1-flash`)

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

## Статус

Проект находится в активной разработке. Первый вертикальный срез: данные Binance → зоны проторговки → профиль объёма → API → график.

## Дисклеймер

Проект не является инвестиционным советником. Торговля фьючерсами связана с риском потери средств. Все решения принимает пользователь.
