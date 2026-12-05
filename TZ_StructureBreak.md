# ТЕХНИЧЕСКОЕ ЗАДАНИЕ

## StructureBreak — торговый комплекс для USDⓈ-M фьючерсов Binance

**Версия:** 1.0  
**Дата:** 05.12.2026  
**Статус:** рабочая версия, согласована с Заказчиком  
**Репозиторий:** https://github.com/markmus11012020-max/StructureBreak.git

---

## 0. Глоссарий

| Термин | Определение |
|---|---|
| **BOS** | Break of Structure — пробой структуры по направлению тренда |
| **CHoCH** | Change of Character — смена характера движения, первый признак разворота |
| **HH / HL** | Higher High / Higher Low — повышающиеся максимумы/минимумы |
| **LL / LH** | Lower Low / Lower High — понижающиеся минимумы/максимумы |
| **Swing** | Значимый локальный экстремум |
| **Protected swing** | Защищённый экстремум, определяющий текущий тренд |
| **Liquidity sweep** | Вынос цены за экстремум для сбора стопов с возвратом |
| **POI** | Point of Interest — зона интереса |
| **Order Block** | Последняя противоположная свеча перед импульсом, вызвавшим пробой |
| **FVG** | Fair Value Gap — ценовой имбаланс из трёх свечей |
| **Premium / Discount** | Верхняя/нижняя половина торговой волны |
| **HTF / LTF** | Старший / младший таймфрейм |
| **MTF** | Multi-Timeframe — многотаймреймовый анализ |
| **W1** | Недельный таймфрейм, глобальный контекст |
| **Volume Profile** | Распределение объёма по ценовым уровням |
| **POC** | Point of Control — цена максимального объёма |
| **VAH / VAL** | Value Area High / Low — границы 70% value area |
| **HVN / LVN** | High/Low Volume Node — зоны высокого/низкого объёма |
| **Consolidation Zone** | Зона проторговки, автоматически определяемая область |
| **RR / R** | Risk/Reward и единица риска |
| **SL / TP / BE** | Stop-Loss / Take-Profit / Breakeven |
| **Leverage** | Плечо |
| **Isolated / Cross** | Изолированная / кросс-маржа |
| **Liquidation** | Принудительное закрытие позиции |
| **Maintenance margin** | Поддерживающая маржа |
| **Funding** | Периодический платёж между лонгами и шортами |
| **Mark / Index price** | Цена маркировки / индексная цена |
| **Maker / Taker** | Лимитная / рыночная сторона сделки |
| **Slippage / Spread** | Проскальзывание / спред |
| **OMS** | Order Management System |
| **HITL** | Human-in-the-Loop |
| **LLM** | Большая языковая модель |
| **RAG** | Retrieval-Augmented Generation |
| **Tool calling** | Вызов инструментов агентом |
| **Prompt injection** | Вредоносная инструкция, спрятанная в данных/новостях |
| **Kill switch** | Аварийная остановка торговли |
| **Paper trading** | Торговля на реальных данных без реальных ордеров |
| **Backtest** | Проверка стратегии на исторических данных |
| **Walk-forward** | Последовательная оптимизация на прошлом и проверка на будущем |
| **Monte Carlo** | Статистическое моделирование устойчивости результатов |
| **MAE / MFE** | Максимальное неблагоприятное / благоприятное движение до закрытия |
| **Idempotency** | Повторная операция не создаёт дубль |
| **Reconciliation** | Сверка состояния бота с биржей |
| **Tenant** | Изолированный пользователь платформы со своим аккаунтом и данными |

---

## 1. Общие сведения

### 1.1. Наименование

Полное наименование: **«StructureBreak — автоматизированная торговая система для USDⓈ-M фьючерсов Binance с ИИ-ассистентом и HITL»**.

Условное обозначение: **StructureBreak**.

### 1.2. Юридические аспекты

- Передача прав осуществляется на основании лицензионного договора / договора разработки. Реквизиты сторон заполняются Заказчиком.
- Исключительные права на код, созданный по настоящему ТЗ, передаются Заказчику после полной оплаты, если иное не согласовано.
- Исполнитель передаёт список сторонних библиотек и их лицензий. Запрещено использовать компоненты с лицензиями, несовместимыми с коммерческим использованием, без согласования.
- Данные Binance используются в соответствии с Terms of Use Binance. Заказчик обеспечивает законность их использования.
- Система **не является инвестиционным советником**. ИИ-агент даёт аналитическую поддержку и рекомендации, а не гарантию доходности. Все торговые решения принимает Заказчик.
- Заказчик подтверждает, что использование Binance API соответствует законодательству его юрисдикции. Расположение сервера в Японии не меняет юрисдикцию аккаунта и не обходит ограничения Binance.
- Все пользователи платформы имеют собственные верифицированные аккаунты Binance и самостоятельно отвечают за соблюдение правил биржи и налогового законодательства.
- Платформа не выполняет KYC, не открывает аккаунты Binance, не хранит seed-фразы и не имеет права вывода средств.
- Персональные данные обрабатываются минимально, шифруются и хранятся ограниченное время. Политика конфиденциальности — отдельный документ.

### 1.3. Сведения о заказчике и участниках

Заполняется Заказчиком:

- наименование / ФИО;
- адрес;
- контактные лица;
- реквизиты;
- ответственный за приёмку.

### 1.4. Сроки

Календарные сроки не фиксируются. Разработка ведётся итеративно, по факту, с приоритетами из раздела 8. Каждый инкремент должен быть рабочим, протестированным и задокументированным.

### 1.5. Условия передачи

В поставку входят:

- исходный код в репозитории GitHub;
- Docker-образы / Docker Compose;
- миграции БД;
- конфигурационные файлы `.env.example` (без секретов);
- документация;
- тесты и CI/CD-пайплайны;
- инструкция по развёртыванию в Токио;
- доступ к staging/testnet-среде на период приёмки.

Не передаются и не хранятся:

- seed-фразы;
- право вывода средств;
- чужие API-ключи;
- персональные данные третьих лиц.

Гарантия: 90 дней с момента приёмки — исправление критических дефектов. Дальнейшая поддержка — отдельным соглашением.

---

## 2. Цели и назначение ПО

### 2.1. Назначение

Автоматизация торговли по стратегии **BOS / CHoCH** на USDⓈ-M фьючерсах Binance (BTCUSDT, PAXGUSDT) с:

- загрузкой и хранением исторических данных;
- событийным бэктестингом;
- автоматическим определением зон проторговки и профиля объёма;
- исполнением сделок через Binance API;
- управлением рисками и ликвидацией;
- ИИ-агентом, который интерпретирует рыночный контекст, новости и конфликты таймфреймов;
- HITL-подтверждениями;
- веб-интерфейсом, Telegram- и VK-ботами;
- мультитенантностью до трёх пользователей;
- развёртыванием в Токио рядом с Binance.

### 2.2. Цели

1. Формализовать стратегию и убрать ручные ошибки.
2. Дать трейдеру воспроизводимую исследовательскую среду.
3. Обеспечить дисциплину риска: лимиты, стопы, плечо, ликвидация.
4. Снизить время реакции на новости и критические события.
5. Сохранить контроль человека над неопределёнными ситуациями.
6. Обеспечить работу 24/7 с мониторингом и восстановлением.
7. Сделать интерфейс профессиональным торговым терминалом.

### 2.3. Границы проекта

**Входит в MVP:**

- BTCUSDT и PAXGUSDT (USDⓈ-M perpetual).
- Загрузка истории Binance Vision + REST.
- Профиль объёма по 1m klines (приближённый режим).
- Автоматические зоны проторговки.
- Бэктест, paper trading, live trading.
- Стратегия BOS/CHoCH с MTF, POI, ликвидностью.
- W1/D1/H4/H1/M15/M5-матрица.
- OMS, риск-менеджмент, kill switch.
- Веб-терминал.
- ИИ-агент: чат, проактивные события, интерпретация конфликтов.
- HITL: подтверждения из web / TG / VK.
- Telegram- и VK-боты, уведомления о всех действиях сделки.
- Мультитенантность до 3 пользователей.
- Развёртывание в Токио, мониторинг, бэкапы.
- Документация и приёмка.

**Не входит в MVP:**

- гарантия прибыли;
- открытие/верификация аккаунта Binance;
- вывод средств;
- налоговый и юридический консалтинг;
- мультибиржевой арбитраж;
- HFT/колокация;
- нативные мобильные приложения (используется PWA);
- копитрейдинг и публичные сигналы;
- мультипользовательский SaaS сверх трёх пользователей.

### 2.4. Роли и мультитенантность

Платформа поддерживает **до трёх активных пользователей**. У каждого пользователя:

- собственный верифицированный аккаунт Binance;
- собственные API-ключи (только торговля фьючерсами, без вывода);
- собственные стратегии, позиции, сделки, уведомления и AI-контекст;
- отдельный tenant в базе данных.

| Роль | Права |
|---|---|
| **Owner** | Всё в рамках своего tenant: API-ключи, live-режим, риск, approvals |
| **Trader** | Просмотр, пауза, закрытие позиций, approvals в рамках лимитов |
| **Viewer** | Только чтение |
| **Admin платформы** | Управление пользователями, квотами, мониторинг; не торгует за пользователей |
| **AI-агент** | Чтение данных tenant, интерпретация, предложение действий; не утверждает и не исполняет |
| **System** | Автоматические риск-действия по утверждённым правилам |

Изоляция:

- `tenant_id` во всех сущностях;
- Row-Level Security в PostgreSQL;
- отдельный execution worker на аккаунт;
- лидер-лок в Valkey: `execution:{account_id}`;
- AI не видит данные другого tenant;
- уведомления маршрутизируются владельцу аккаунта.

### 2.5. Режимы работы

1. **Backtest** — исторические данные, симуляция.
2. **Paper** — live-данные, виртуальные ордера.
3. **Live-Auto** — автоматическое исполнение при высокой уверенности.
4. **Live-Approval** — неопределённые входы создают заявку на подтверждение.
5. **Paused** — новые входы запрещены; позиции управляются.
6. **Maintenance** — сервисный режим, торговля остановлена.

Переход между режимами — только через подтверждение и чек-лист. Переход в Live — с 2FA и проверкой API-ключей.

### 2.6. Допущения

- USDⓈ-M perpetual futures Binance.
- Один аккаунт на пользователя.
- По умолчанию: isolated margin, one-way mode.
- 24/7, UTC в БД, локальное время в UI.
- Основной язык интерфейса — русский; код и логи — английский.
- LLM — OpenAI-совместимый endpoint OpenCode inference, модель `deepseek-v4.1-flash`.
- Embeddings — `qwen3-embedding-8b`, 1024 dims.
- Fallback LLM — GigaChat.
- API-ключи Binance — только торговля фьючерсами, без вывода, с IP-whitelist.
- Сервер — Токио (AWS ap-northeast-1 или Linode Tokyo).
- Разработка ведётся OpenCode-агентом итеративно.

---

## 3. Стратегия

### 3.1. Теоретический каркас

Стратегия основана на рыночной структуре:

- **BOS** — пробой структуры по направлению тренда, подтверждение силы.
- **CHoCH** — пробой защищённого экстремума против тренда, первый признак разворота.
- **Liquidity sweep** — ложный вынос за экстремум для сбора стопов; не считается BOS.
- **POI** — ордер-блок, FVG, зона проторговки.
- **Premium/Discount** — покупки в дисконте, продажи в премиуме.
- **MTF** — старший таймфрейм задаёт контекст, младший — точку входа.
- **Volume Profile** — подтверждение зон и целей.

### 3.2. Практические правила из видео

Видео с практикующим трейдером подтверждает и дополняет теорию:

1. Первый слом часто является сбором ликвидности. Не входить на первый BOS/CHoCH без подтверждения.
2. Переключаться на 1H/4H и ждать подтверждения структуры.
3. Если структура противоречива — не торговать. Отсутствие сделки — валидный результат.
4. Стоп — за абсолютный экстремум движения; если стоп слишком широкий, переключиться на младший ТФ и поставить короткий стоп после LTF-слома.
5. Зеркальные уровни: поддержка после пробоя становится сопротивлением.
6. Счётчик касаний уровня: 1-е и 2-е подтверждение, 3-е касание — потенциальная точка входа; не жёсткое правило.
7. Проторговка 1-2-3-4 может быть продолжением или сломом; уход свечой за зону — опасный сценарий.
8. Частичная фиксация на первой ликвидности, остаток — к следующей.
9. W1 может показать глобальную смену тренда; использовать как контекст для ИИ.
10. Профиль объёма важен внутри зон проторговки; скользящие средние не используются.
11. Сделки могут длиться от нескольких часов до нескольких недель; учитывать funding и маржу.

### 3.3. Матрица таймфреймов

| Уровень | Роль |
|---|---|
| W1 | Глобальный контекст, смена макро-тренда |
| D1 / H4 | Основной тренд |
| H1 | Промежуточный контекст |
| M15 / M5 | Структура входа |

Правило:

- AUTO — только если W1/D1/H4/H1 и M15/M5 согласованы, профиль объёма подтверждает, риск проходит.
- HITL — если есть конфликт, слабый профиль, пограничный confidence или новостное окно.
- NO_TRADE — если структура противоречива или нет подтверждённого слома.

### 3.4. Конфликт «старший показал — малый опроверг»

Детерминированное ядро формирует структурированный конфликт-пакет:

```json
{
  "htf_state": "bullish_bos",
  "ltf_state": "bearish_choch",
  "conflict_type": "htf_bull_vs_ltf_bear",
  "severity": "medium",
  "evidence": {
    "htf_level": 90500,
    "ltf_level": 89200,
    "volume_profile": {"poc": 89800, "vah": 90100, "val": 89400},
    "liquidity": "sweep_below_89000"
  }
}
```

ИИ-агент интерпретирует конфликт и объясняет его человеку. Он не считает уровни и не повышает confidence. Решение AUTO/HITL/NO_TRADE принимает детерминированное ядро.

### 3.5. Профиль объёма

Профиль объёма считается внутри каждой автоматически определённой зоны проторговки.

Для MVP:

- источник — 1m klines;
- диапазон зоны делится на 100–200 ценовых бинов;
- объём каждой свечи распределяется по её high–low (равномерно или с весом к close);
- POC — бин с максимальным объёмом;
- VAH/VAL — границы 70% value area;
- HVN/LVN — зоны высокого/низкого объёма;
- кэширование профиля зоны;
- та же функция используется в бэктесте.

Точный режим через aggTrades — phase 2.

### 3.6. Зоны проторговки

Зоны определяются автоматически:

- диапазон цены;
- длительность;
- сжатие ATR;
- количество касаний;
- объём;
- отсутствие выраженного тренда.

UI отображает зоны как автоматические области с горизонтальной гистограммой профиля объёма. Ручные прямоугольники не используются.

---

## 4. Функциональные требования

Приоритеты: **M** — must (MVP), **S** — should, **C** — could (phase 2).

### 4.1. Данные и историческая загрузка

| ID | Требование | Приоритет |
|---|---|---|
| FR-DATA-01 | Загрузка historical data из Binance Vision для USDⓈ-M: klines, markPriceKlines, indexPriceKlines, premiumIndexKlines, fundingRate | M |
| FR-DATA-02 | Символы MVP: `BTCUSDT`, `PAXGUSDT` | M |
| FR-DATA-03 | Таймфреймы: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 1w | M |
| FR-DATA-04 | Проверка checksum, распаковка, нормализация в Parquet, каталог файлов | M |
| FR-DATA-05 | Догрузка последних данных через REST API, обнаружение пропусков, retry/resume/cancel | M |
| FR-DATA-06 | Отчёт качества: пропуски, дубли, нарушения OHLC, нулевой объём, выбросы | M |
| FR-DATA-07 | UI-менеджер данных: выбор символа/ТФ/диапазона, прогресс, покрытие, размер, удаление | M |
| FR-DATA-08 | Версия и hash данных, привязка к запуску бэктеста | M |
| FR-DATA-09 | Хранение в UTC, запрет look-ahead, использование только закрытых свечей | M |
| FR-DATA-10 | Регулярное обновление и хранение; retention-политика; бэкап | M |
| FR-DATA-11 | API и очередь заданий загрузки; идемпотентность | S |
| FR-DATA-12 | Опциональная загрузка aggTrades/trades для точной модели исполнения | C |
| FR-DATA-13 | Атрибуция источника данных Binance и соблюдение Terms of Use | M |
| FR-DATA-14 | Данные для профиля объёма: 1m klines в MVP, aggTrades — phase 2 | M |

### 4.2. Движок стратегии

| ID | Требование | Приоритет |
|---|---|---|
| FR-STRAT-01 | Детекция свингов с настраиваемыми left/right барами и ATR-фильтром; только подтверждённые свинги | M |
| FR-STRAT-02 | Машина состояний тренда: BULL / BEAR / RANGE / REVERSAL_PENDING | M |
| FR-STRAT-03 | BOS: пробой последнего свинга по направлению тренда, закрытие телом, буфер, ATR/volume-фильтры | M |
| FR-STRAT-04 | CHoCH: пробой защищённого экстремума против тренда; режим «CHoCH + откат + первый BOS» | M |
| FR-STRAT-05 | Детекция liquidity sweep: прокол экстремума фитилём с возвратом; запрет входа на ложном BOS | M |
| FR-STRAT-06 | Обновление protected swing после BOS | M |
| FR-STRAT-07 | HTF-волна, зоны premium/discount, опционально OTE 0.62–0.79 | M |
| FR-STRAT-08 | POI: order block, FVG, breaker block; свежесть, ширина, инвалидация, confluence score | M |
| FR-STRAT-09 | MTF-синхронизация: HTF-тренд + LTF-CHoCH в сторону HTF | M |
| FR-STRAT-10 | Вход: лимит на откате к LTF OB/FVG/50% импульса или market-on-confirmation; expiry и отмена | M |
| FR-STRAT-11 | SL за структурный экстремум + буфер; TP к противоположной ликвидности; partial TP; BE; trailing; time stop | M |
| FR-STRAT-12 | Расчёт размера позиции, плеча, маржи, буфера до ликвидации | M |
| FR-STRAT-13 | Lifecycle сделки: IDLE → ARMED → PENDING_ENTRY → OPEN → PARTIAL → BE → CLOSED / CANCELLED / ERROR | M |
| FR-STRAT-14 | Полная конфигурируемость без хардкода символов/ТФ/параметров | M |
| FR-STRAT-15 | Один и тот же код стратегии для backtest / paper / live | M |
| FR-STRAT-16 | Снимок сигнала: фичи, зоны, аннотации для графика, reason codes, confidence | M |
| FR-STRAT-17 | Unit-тесты и golden-тесты на синтетических и исторических данных | M |
| FR-STRAT-18 | Зеркальные уровни: смена роли поддержки/сопротивления, вход после ретеста и LTF-подтверждения | M |
| FR-STRAT-19 | Счётчик касаний уровня (1/2/3+), настраиваемый, без жёсткого правила | S |
| FR-STRAT-20 | Режимы стопа: `absolute_swing` / `local_swing` / `ltf_after_confirmation` | M |
| FR-STRAT-21 | Фильтр неоднозначности: `NO_TRADE`, если структура противоречива | M |
| FR-STRAT-22 | Паттерн проторговки 1-2-3-4 / скрытый слом | C |
| FR-STRAT-23 | Дополнительные фильтры: RSI, volume profile, flags/triangle; без MA/EMA | S |
| FR-STRAT-24 | Partial TP на первой ликвидности + runner к следующей | M |
| FR-STRAT-25 | Профиль объёма внутри зон: POC, VAH, VAL, HVN, LVN | M |
| FR-STRAT-26 | Автоматическая детекция зон проторговки без ручных прямоугольников | M |
| FR-STRAT-27 | Матрица подтверждения W1/D1/H4/H1 ↔ M15/M5 | M |
| FR-STRAT-28 | W1 — глобальный контекст для ИИ, не триггер входа | M |
| FR-STRAT-29 | Конфликт-детектор HTF/LTF с severity и evidence | M |
| FR-STRAT-30 | Confidence score и режимы AUTO / HITL / NO_TRADE | M |
| FR-STRAT-31 | Запрет MA/EMA в стратегии и дефолтных фильтрах | M |
| FR-STRAT-32 | Liquidation buffer при плече 10–15x | M |

### 4.3. Бэктестинг

| ID | Требование | Приоритет |
|---|---|---|
| FR-BT-01 | Событийный движок, multi-symbol, multi-timeframe | M |
| FR-BT-02 | Параметры: диапазон, капитал, комиссии, funding, slippage, latency, модель исполнения, плечо, margin mode | M |
| FR-BT-03 | Реалистичное исполнение лимиток: касание, очередь, частичное заполнение; worst-case при intrabar SL/TP; ликвидация | M |
| FR-BT-04 | Метрики: net PnL, ROI, CAGR, max DD, Sharpe, Sortino, Calmar, win rate, profit factor, expectancy, avg R, MAE/MFE, exposure, liquidation count | M |
| FR-BT-05 | Walk-forward, Monte Carlo, parameter sweep, out-of-sample | S |
| FR-BT-06 | Сравнение запусков, экспорт CSV/PDF, reproducibility hash | M |
| FR-BT-07 | Replay сделок на графике с маркерами входа/выхода/SL/TP | S |
| FR-BT-08 | Paper trading на live-данных с теми же правилами | M |
| FR-BT-09 | Parity-тесты backtest vs paper vs live на одинаковых данных | M |
| FR-BT-10 | Предупреждения: look-ahead, пропуски данных, малая выборка, переоптимизация | M |
| FR-BT-11 | Производительность: 2 символа × 3 года × 1m — не более 10 минут на 8 vCPU | S |
| FR-BT-12 | Отчёт по сделкам и причинам входа/выхода | M |
| FR-BT-13 | Multi-week holds: funding, маржа, leverage brackets, длительная просадка | M |
| FR-BT-14 | Стресс-тест «широкий стоп vs короткий LTF-стоп» | S |
| FR-BT-15 | Бэктест профиля объёма и конфликт-логики | M |

### 4.4. Коннектор Binance

| ID | Требование | Приоритет |
|---|---|---|
| FR-EX-01 | USDⓈ-M Futures REST + WebSocket; testnet и production | M |
| FR-EX-02 | HMAC-подпись, timestamp, recvWindow, rate limits, retry/backoff, обработка 429/418 | M |
| FR-EX-03 | Потоки: kline, markPrice, depth, aggTrade, user data | M |
| FR-EX-04 | Ордера: LIMIT, MARKET, STOP_MARKET, TAKE_PROFIT_MARKET, TRAILING_STOP_MARKET, reduce-only, post-only, closePosition | M |
| FR-EX-05 | Cancel/replace, открытые ордера, история ордеров | M |
| FR-EX-06 | Позиции, баланс, leverage, margin mode, exchangeInfo, leverage brackets | M |
| FR-EX-07 | listenKey keepalive, reconnect, обнаружение gap, resync снапшотом | M |
| FR-EX-08 | Идемпотентный `clientOrderId`, сверка с биржей, защита от дублей | M |
| FR-EX-09 | Точность: tickSize, stepSize, minNotional, округление | M |
| FR-EX-10 | Понятная карта ошибок Binance → сообщения UI | M |
| FR-EX-11 | Адаптерный интерфейс для будущих бирж | S |
| FR-EX-12 | Запрет withdrawal-эндпоинтов и любых операций вывода | M |

### 4.5. OMS, P&L и ликвидация

| ID | Требование | Приоритет |
|---|---|---|
| FR-OMS-01 | Единый источник истины по ордерам и позициям; конечный автомат | M |
| FR-OMS-02 | Учёт средней цены, реализованного/нереализованного PnL, комиссий, funding | M |
| FR-OMS-03 | Счётчик текущей сделки: PnL в USDT, %, ROE, mark price, обновление в реальном времени | M |
| FR-OMS-04 | Цена ликвидации: из Binance positionRisk + предварительный расчёт; расстояние в % и ATR | M |
| FR-OMS-05 | Margin ratio, available margin, maintenance margin | M |
| FR-OMS-06 | История сделок, fills, частичные закрытия | M |
| FR-OMS-07 | Сверка с биржей; расхождение → алерт и safe mode | M |
| FR-OMS-08 | Ручные действия: close, partial close, cancel, move SL, BE | M |
| FR-OMS-09 | Trade ticket с preview: размер, маржа, плечо, liq, RR, комиссии | M |
| FR-OMS-10 | Аудит каждого действия | M |
| FR-OMS-11 | Портфельная агрегация по символам | S |
| FR-OMS-12 | Все метрики — в % от депозита и в USDT | M |

### 4.6. Риск-менеджмент и kill switch

| ID | Требование | Приоритет |
|---|---|---|
| FR-RISK-01 | Pre-trade проверки: риск, portfolio heat, max positions, leverage, margin, spread, liquidity, data freshness, news blackout, exchange health, correlation, daily loss, drawdown, cooldown | M |
| FR-RISK-02 | Расчёт размера позиции от риска; cap по плечу и brackets; буфер до ликвидации | M |
| FR-RISK-03 | Лимиты: daily loss, max drawdown, max exposure, max orders/min | M |
| FR-RISK-04 | Kill switch: pause new entries, cancel all, flatten all; доступен из web/TG/VK/CLI; не зависит от AI | M |
| FR-RISK-05 | Автоматические риск-действия по утверждённым правилам; по умолчанию — безопасный вариант | M |
| FR-RISK-06 | Risk events и алерты с severity | M |
| FR-RISK-07 | Stress test / what-if: гэп, slippage, funding, плечо | S |
| FR-RISK-08 | Лимиты на символ и аккаунт | M |
| FR-RISK-09 | Ручной override только с подтверждением и аудитом | M |
| FR-RISK-10 | Невозможность отключить критические лимиты без 2FA | M |

### 4.7. ИИ-агент

| ID | Требование | Приоритет |
|---|---|---|
| FR-AI-01 | Чат в реальном времени, streaming, русский язык | M |
| FR-AI-02 | Контекст: позиции, ордера, PnL, риск, конфиг, рынок, сигналы, новости, календарь, бэктесты | M |
| FR-AI-03 | Проактивные сообщения о значимых событиях: сигнал, fill, SL/TP, drawdown, funding spike, volatility, news, calendar, system | M |
| FR-AI-04 | Классификация severity, дедупликация, cooldown, настраиваемая политика уведомлений | M |
| FR-AI-05 | Объяснимость: причина, доказательства, источники, timestamp, confidence | M |
| FR-AI-06 | Рекомендации: pause, close, reduce, change params; никогда не исполняет напрямую | M |
| FR-AI-07 | RAG по стратегии, журналу сделок, новостям, бэктестам, расшифровкам видео (pgvector) | S |
| FR-AI-08 | Абстракция провайдера: OpenCode inference по умолчанию, fallback GigaChat, смена модели | M |
| FR-AI-09 | Guardrails: tool-first, запрет выдуманных цен, защита от prompt injection, дисклеймер | M |
| FR-AI-10 | Контроль стоимости и latency: лимиты токенов, кэш, routing моделей | M |
| FR-AI-11 | История диалога, предпочтения, обратная связь | M |
| FR-AI-12 | Оценка качества: golden set, precision/recall критических событий, tool accuracy | S |
| FR-AI-13 | Деградация: при недоступности LLM торговля и риск-правила работают | M |
| FR-AI-14 | Аудит сообщений, tool calls и предложенных действий | M |
| FR-AI-15 | Дисклеймер «ИИ может ошибаться, не является инвестрекомендацией» | M |
| FR-AI-16 | ИИ интерпретирует конфликт HTF/LTF, не считает индикаторы | M |
| FR-AI-17 | Facts pack от ядра: структура, объём, конфликт, риск, confidence | M |
| FR-AI-18 | ИИ не может повысить confidence или обойти риск-лимиты | M |

### 4.8. HITL

| ID | Требование | Приоритет |
|---|---|---|
| FR-HITL-01 | Матрица действий: pause, resume, cancel all, close position, flatten all, change leverage/risk, change params, rotate keys, enable live | M |
| FR-HITL-02 | Заявка на действие: тип, payload, причина, доказательства, риск, expiry, статус | M |
| FR-HITL-03 | Подтверждение из web, Telegram, VK; deep links | M |
| FR-HITL-04 | 2FA для критических действий; typed confirmation для flatten all | M |
| FR-HITL-05 | Timeout → безопасное действие по умолчанию (reject / pause new entries) | M |
| FR-HITL-06 | AI не может утверждать свои предложения | M |
| FR-HITL-07 | Dashboard pending approvals | M |
| FR-HITL-08 | Чёткая семантика: «Остановить торговлю» = pause new entries; «Закрыть всё» = flatten | M |
| FR-HITL-09 | Идемпотентное исполнение, результат, обработка ошибок | M |
| FR-HITL-10 | Опционально four-eyes для критических действий | C |
| FR-HITL-11 | Break-glass с аудитом и 2FA | S |
| FR-HITL-12 | Тесты всех сценариев approvals | M |
| FR-HITL-13 | HITL для неопределённых входов: Подтвердить / Отклонить | M |

### 4.9. Веб-интерфейс

| ID | Требование | Приоритет |
|---|---|---|
| FR-UI-01 | Торговый cockpit: watchlist, chart, positions, orders, risk, AI | M |
| FR-UI-02 | График с overlays: swings, BOS/CHoCH, POI, FVG, entry/SL/TP, liq, funding, news markers | M |
| FR-UI-03 | Карточка позиции: PnL, ROE, liq, distance, margin ratio, funding | M |
| FR-UI-04 | Risk dashboard: heat, exposure, daily loss, drawdown, correlation | M |
| FR-UI-05 | AI chat + event feed + action cards + кнопки Stop/Close | M |
| FR-UI-06 | Backtest lab: конфиг, прогресс, equity, DD, метрики, trades, replay, compare | M |
| FR-UI-07 | Data manager: загрузка, покрытие, качество, storage | M |
| FR-UI-08 | Settings: формы, валидация, diff, версии, apply/rollback, backtest gate | M |
| FR-UI-09 | Journal, reports, audit | M |
| FR-UI-10 | Admin: users, API keys, accounts, health, logs, feature flags | M |
| FR-UI-11 | Real-time WebSocket/SSE, reconnect, stale indicator | M |
| FR-UI-12 | PWA: мониторинг и approvals на мобильном | S |
| FR-UI-13 | Accessibility, RU/EN, dark theme | S |
| FR-UI-14 | Keyboard shortcuts, command palette | S |
| FR-UI-15 | Понятные ошибки, confirmations, undo где безопасно | M |
| FR-UI-16 | Performance: initial <2s, chart 60fps, update <1s | S |
| FR-UI-17 | Onboarding и go-live checklist | M |
| FR-UI-18 | Авто-зоны + профиль объёма внутри; без ручных прямоугольников | M |
| FR-UI-19 | Панель W1-контекста и конфликт-бейдж | S |

### 4.10. Telegram- и VK-боты

| ID | Требование | Приоритет |
|---|---|---|
| FR-BOT-01 | Привязка аккаунта, allowlist, роли | M |
| FR-BOT-02 | Команды: status, positions, pnl, risk, signals, news, pause, resume, stop, close, report, help | M |
| FR-BOT-03 | Push-уведомления по severity | M |
| FR-BOT-04 | Inline approvals + 2FA | M |
| FR-BOT-05 | Чат с AI-агентом | S |
| FR-BOT-06 | Daily/weekly reports | S |
| FR-BOT-07 | Rate limits, форматирование, retry, idempotency | M |
| FR-BOT-08 | Deep links в web | M |
| FR-BOT-09 | Общий notification/approval service, без дублирования логики | M |
| FR-BOT-10 | Не отправлять секреты и лишние персональные данные | M |
| FR-BOT-11 | Все действия сделки — одновременно в VK и TG | M |

### 4.11. События и уведомления

| ID | Требование | Приоритет |
|---|---|---|
| FR-EVT-01 | Единая схема события: id, timestamp, severity, category, symbol, title, summary, evidence, action, expiry | M |
| FR-EVT-02 | Producers: engine, OMS, risk, data, AI, system; consumers: UI, TG, VK, audit, AI | M |
| FR-EVT-03 | Дедупликация, порядок, at-least-once, idempotency | M |
| FR-EVT-04 | Настройки каналов, quiet hours, агрегация | M |
| FR-EVT-05 | Critical alerts требуют acknowledge | M |
| FR-EVT-06 | История и фильтры | M |
| FR-EVT-07 | WebSocket/SSE для UI | M |
| FR-EVT-08 | Fallback при недоступности канала | M |

### 4.12. Настройки и версионирование

| ID | Требование | Приоритет |
|---|---|---|
| FR-CFG-01 | Схема параметров: типы, диапазоны, единицы, defaults, описания | M |
| FR-CFG-02 | Draft/published, версии, diff, rollback | M |
| FR-CFG-03 | Overrides на символ/ТФ | M |
| FR-CFG-04 | Валидация против exchangeInfo и риск-лимитов | M |
| FR-CFG-05 | Preview: размер, маржа, liq, RR, комиссии | M |
| FR-CFG-06 | Backtest-before-apply для risk-параметров | S |
| FR-CFG-07 | Аудит изменений | M |
| FR-CFG-08 | Export/import JSON | S |
| FR-CFG-09 | Разделение paper/live и секретов | M |
| FR-CFG-10 | Feature flags | S |

### 4.13. Журнал, отчёты, аудит

| ID | Требование | Приоритет |
|---|---|---|
| FR-AUD-01 | Trade journal: сигнал, аннотации, вход/выход, MAE/MFE, AI-комментарий, заметки, теги | M |
| FR-AUD-02 | Daily/weekly/monthly отчёты, CSV/PDF | S |
| FR-AUD-03 | Append-only audit log с hash chain | M |
| FR-AUD-04 | Поиск, фильтры, экспорт | M |
| FR-AUD-05 | Retention не менее 1 года | M |
| FR-AUD-06 | Отчёт для приёмки и комплаенса | M |

### 4.14. Администрирование и безопасность

| ID | Требование | Приоритет |
|---|---|---|
| FR-ADM-01 | Пользователи, роли, 2FA, сессии, lockout | M |
| FR-ADM-02 | API-ключи: добавление, ротация, отзыв, шифрование, проверка прав, IP-whitelist, test connection | M |
| FR-ADM-03 | Аккаунты testnet/live, переключение с чек-листом | M |
| FR-ADM-04 | Health, logs, metrics, feature flags | M |
| FR-ADM-05 | Backup/restore | M |
| FR-ADM-06 | Security settings | M |
| FR-ADM-07 | Onboarding/go-live checklist | M |
| FR-ADM-08 | Никаких withdrawal-операций | M |
| FR-ADM-09 | Мультитенантность до 3 пользователей, изоляция данных | M |

### 4.15. Интеграции

| ID | Требование | Приоритет |
|---|---|---|
| FR-INT-01 | Binance USDⓈ-M REST/WS/testnet | M |
| FR-INT-02 | LLM через OpenCode inference (OpenAI-compatible) | M |
| FR-INT-03 | Новости и экономический календарь | M |
| FR-INT-04 | Telegram Bot API, VK API | M |
| FR-INT-05 | Prometheus/Grafana/Loki/Sentry | M |
| FR-INT-06 | Таймауты, retry, circuit breaker, keys | M |
| FR-INT-07 | Contract tests и версионирование | M |
| FR-INT-08 | Лицензии данных и API | M |

---

## 5. Нефункциональные требования

### 5.1. Надёжность

| ID | Требование |
|---|---|
| NFR-REL-01 | Круглосуточная работа 24/7; MVP — 99,5%, цель — 99,9% |
| NFR-REL-02 | MTTR ≤ 15 мин; RTO ≤ 15 мин; RPO ≤ 5 мин |
| NFR-REL-03 | Автоперезапуск, health checks, watchdog, reconnect, reconciliation |
| NFR-REL-04 | Graceful degradation: AI/новости/БД недоступны — торговля не теряет контроль |
| NFR-REL-05 | Ежедневные бэкапы; тест восстановления ежемесячно |
| NFR-REL-06 | Плановые работы с остановкой новых входов; zero-downtime deploy где возможно |
| NFR-REL-07 | Отсутствие дублей ордеров при рестарте |

### 5.2. Масштабируемость

| ID | Требование |
|---|---|
| NFR-SCL-01 | Модульная архитектура; горизонтальное масштабирование API/UI |
| NFR-SCL-02 | Single-writer execution engine на аккаунт |
| NFR-SCL-03 | Добавление символов/аккаунтов без переписывания |
| NFR-SCL-04 | 10 000 событий/с burst; 100 одновременных пользователей; 1000 — с балансировщиком |
| NFR-SCL-05 | Горизонтальное масштабирование backtest workers |
| NFR-SCL-06 | Рост хранилища данных без деградации UI |
| NFR-SCL-07 | До 3 активных tenant без деградации |

### 5.3. Производительность

| ID | Метрика | Цель |
|---|---|---|
| NFR-PERF-01 | WS → решение стратегии | p95 ≤ 100 мс |
| NFR-PERF-02 | Решение → ордер на Binance (из Токио) | p95 ≤ 300 мс |
| NFR-PERF-03 | UI update | ≤ 1 с |
| NFR-PERF-04 | API response | p95 ≤ 200 мс |
| NFR-PERF-05 | AI first token | ≤ 3 с |
| NFR-PERF-06 | AI full response | ≤ 20 с |
| NFR-PERF-07 | Проактивный алерт после события | ≤ 30 с |
| NFR-PERF-08 | Backtest 2 символа × 3 года × 1m | ≤ 10 мин на 8 vCPU |

### 5.4. Показатели назначения

- Уровень автоматизации routine-операций: ≥ 95%.
- Поддерживаемые темы диалога: позиции, PnL, риск, сигналы, новости, календарь, бэктест, настройки, инциденты.
- Объём данных: 2 символа, 1m–1w, ≥ 5 лет истории.
- Пользователи: до 3 tenant.
- Символы: 2 в MVP, расширяемо.
- Заказы: до 1000/день на аккаунт без деградации.

### 5.5. Показатели качества

- Точность PnL и ликвидации vs Binance: ≤ 0,1% или 1 тик.
- AI: recall критических событий ≥ 90%, false positive ≤ 15% на тестовом наборе.
- 100% tool calls валидируются; 0 несанкционированных действий.
- Воспроизводимость бэктеста: одинаковый результат при одинаковых данных/конфиге (≤ 0,01%).
- Данные: 100% checksum; пропуски явно отражены.
- UAT: все Must-сценарии пройдены; нет blocker/critical дефектов.

### 5.6. Требования к ПО

- ОС: Ubuntu 24.04 LTS (или Debian 12), контейнеры Docker.
- БД: PostgreSQL 16+ с pgvector.
- Кэш/очередь: Valkey 8+ (Redis-совместимый), Taskiq.
- Runtime: Python 3.12+, Node.js 22 LTS.
- Web: Chrome/Edge/Firefox/Safari последние 2 версии.
- Frontend: React + Vite + TypeScript.
- Exchange: Binance USDⓈ-M Futures REST/WS, testnet.
- LLM: OpenAI-compatible OpenCode inference.
- Messengers: Telegram Bot API, VK API.
- Monitoring: Prometheus, Grafana, Loki, Sentry, Uptime Kuma.
- CI/CD: GitHub Actions, GHCR.
- Лицензии: совместимые с коммерческим использованием; AGPL — только по согласованию.

### 5.7. Требования к аппаратному обеспечению

- Production VPS: 4–8 vCPU, 16 ГБ RAM, 200–500 ГБ NVMe, 1 Гбит/с, Токио.
- Backtest worker: 8 vCPU, 32 ГБ RAM, 1 ТБ NVMe.
- GPU не требуется: LLM через API.
- Сеть: статический IPv4, IPv6, NTP, DDoS-защита.
- Клиент: современный браузер, 1920×1080+; мобильный — PWA.

### 5.8. Лингвистическое обеспечение

- UI: русский основной, английский опционально.
- AI: русский; новости переводятся с указанием источника.
- Код и логи: английский; документация — русский.
- UTF-8; БД в UTC; отображение в Europe/Moscow или настройке пользователя.
- Числа/валюты: USDT, форматирование с разделителями.
- Ошибки: понятные человеку, с correlation ID.

### 5.9. Безопасность

| ID | Требование |
|---|---|
| NFR-SEC-01 | API-ключи Binance: только trade, без withdraw; IP-whitelist; шифрование at rest |
| NFR-SEC-02 | Auth: email/пароль + TOTP 2FA; HttpOnly/Secure/SameSite cookies; CSRF |
| NFR-SEC-03 | RBAC, least privilege, session timeout, lockout |
| NFR-SEC-04 | TLS everywhere; firewall; no public DB/Valkey; SSH-ключи |
| NFR-SEC-05 | Secrets в Docker secrets/SOPS/Vault; никогда в git/логах |
| NFR-SEC-06 | Аудит критических действий; hash chain |
| NFR-SEC-07 | Dependency/container scanning, secret scanning, SAST |
| NFR-SEC-08 | Защита от prompt injection в новостях |
| NFR-SEC-09 | Pen-test checklist перед live |
| NFR-SEC-10 | Incident response runbook; ротация ключей при компрометации |

### 5.10. Наблюдаемость

- Метрики: WS lag, order latency, reject rate, reconciliation mismatch, PnL, exposure, margin ratio, data freshness, AI latency/cost, error rate.
- Логи: structured JSON, correlation ID, redaction.
- Дашборды Grafana; алерты в Telegram.
- Health endpoints; status page.

### 5.11. Бэкапы и DR

- PostgreSQL: ежедневный dump + WAL/PITR; retention 30 дней.
- Parquet/данные: бэкап в S3-совместимое хранилище.
- Конфиги и секреты: зашифрованный экспорт.
- Тест восстановления ежемесячно.
- RTO 15 мин, RPO 5 мин.

### 5.12. Комплаенс

- Дисклеймер о рисках и отсутствии гарантий доходности.
- Соблюдение Binance Terms of Use.
- Законность использования API в юрисдикции Заказчика.
- Политика конфиденциальности и retention персональных данных.
- Соблюдение правил Telegram/VK.
- Налоги и отчётность — ответственность Заказчика.
- Пользователи имеют верифицированные аккаунты Binance; платформа не выполняет KYC.

---

## 6. Архитектура и технологический стек

### 6.1. Принципы

- Модульный монолит + отдельный execution worker.
- Событийная архитектура; единая шина событий.
- Один и тот же strategy core для backtest/paper/live.
- Single-writer на торговый аккаунт; идемпотентность.
- AI изолирован от исполнения: только чтение, интерпретация и предложения.
- Все критические действия — через HITL и аудит.
- Наблюдаемость и безопасность с первого дня.
- Мультитенантность через `tenant_id` и RLS.

### 6.2. Компоненты

```
Web UI (React/Vite)   Telegram        VK
        │                │             │
        └──────────── API Gateway / FastAPI ────────────┐
                                                          │
                     Event Bus (Valkey Streams)           │
        ┌──────────────┬──────────────┬──────────────┐    │
        │              │              │              │    │
  Strategy Engine   Risk Engine   OMS/Execution   AI Agent
        │              │              │              │
  Data Platform    PostgreSQL      Binance REST/WS  OpenCode inference
  Parquet/DuckDB   + pgvector      (Tokyo)          (deepseek-v4.1-flash)
```

### 6.3. Рекомендуемый стек

| Слой | Технология | Почему |
|---|---|---|
| Backend API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic | Быстрая разработка, async, OpenAPI |
| Strategy/Backtest | Python, Polars, NumPy, DuckDB | Скорость research, MTF, Parquet |
| Execution | Python asyncio, httpx, websockets | Единый язык, достаточно для 1m/5m |
| Event bus | Valkey Streams | Просто, надёжно для трёх аккаунтов |
| DB | PostgreSQL 16 + pgvector | Транзакции, JSONB, RAG |
| Cache/locks | Valkey 8 | Streams, locks, rate limits |
| Data | Parquet + DuckDB + S3/MinIO | Дешёвое хранение, быстрые бэктесты |
| Frontend | React + Vite + TypeScript, TanStack, Lightweight Charts | Профессиональный терминал |
| AI | OpenAI Python SDK → OpenCode inference; tool calling; pgvector | Совместимость, смена провайдера |
| Bots | aiogram 3, VK Long Poll (httpx) | Зрелые библиотеки / прямой API |
| Deploy | Docker Compose, Caddy/Nginx, GitHub Actions, GHCR | Просто и надёжно |
| Monitoring | Prometheus, Grafana, Loki, Sentry, Uptime Kuma | Стандарт |

### 6.4. Структура репозитория

```
structurebreak/
  apps/
    web/                 # React/Vite terminal
    api/                 # FastAPI
  services/
    engine/              # strategy engine
    execution/           # OMS + Binance connector
    ai/                  # AI agent
    notifier/            # TG/VK/email
  packages/
    core/                # domain, strategy, risk, volume profile
    data/                # downloaders, Parquet, DuckDB
    shared/              # schemas, events, utils
  infra/
    docker/
    compose/
    monitoring/
  docs/
  tests/
```

### 6.5. Мультитенантность

- `tenant_id` во всех бизнес-сущностях.
- Row-Level Security в PostgreSQL.
- Отдельный execution worker на аккаунт.
- Лидер-лок в Valkey: `execution:{account_id}`.
- API-ключи шифруются; ключ шифрования — вне БД.
- AI-контекст и уведомления изолированы по tenant.
- Админ платформы видит агрегированный health, но не торговые секреты.

---

## 7. Данные и интеграции

### 7.1. Binance data

- USDⓈ-M Futures: `https://fapi.binance.com`, testnet `https://testnet.binancefuture.com`.
- Historical: `https://data.binance.vision/data/futures/um/monthly/...` и `daily/...`.
- Klines 1m–1w; mark/index/premium; fundingRate.
- Для MVP достаточно 1m klines + funding + mark price.
- Профиль объёма — приближённо по 1m klines; aggTrades — phase 2.
- Оценка объёма: 1m klines за 5 лет по 2 символам — единицы ГБ.

### 7.2. Новости и календарь (бесплатные источники)

| Источник | API | Назначение | Ограничение |
|---|---|---|---|
| Binance Announcements | RSS/HTML | Листинги, делистинги, maintenance | Неофициальный парсинг |
| CryptoPanic | Free API | Новости крипты | Лимит запросов |
| CoinDesk RSS | RSS | Макро/крипта | Без ключа |
| Cointelegraph RSS | RSS | Крипта | Без ключа |
| Forex Factory Calendar | XML `nfs.faireconomy.media` | Экономический календарь | Неофициальный |
| Finnhub | Free tier | Календарь/новости | Ключ, лимит |
| FRED | Free API | Макро-данные США | Ключ |
| Alternative.me | Free API | Fear & Greed | Без ключа |

Все источники подключаются через адаптеры: можно заменить без изменения ядра.

### 7.3. LLM

- Primary: OpenCode inference, `LLM_PRIMARY_BASE_URL=https://opencode.ai/inference`.
- Model: `deepseek-v4.1-flash`.
- Embeddings: `qwen3-embedding-8b`, 1024 dims.
- Fallback: GigaChat.
- Ключи только в env/secrets.
- Лимиты токенов и стоимости на tenant/день.
- Модель для классификации новостей — дешёвая/быстрая; для анализа — сильная.

### 7.4. Telegram/VK

- Telegram: bot token, webhook, allowlist user IDs, inline keyboards.
- VK: community token, Long Poll API, текстовые команды/keyboard, allowlist.
- Общий `NotificationService` и `ApprovalService`.
- Deep links в web.
- 2FA для критических действий.
- Все действия сделки — одновременно в оба канала.

---

## 8. Приоритетный план разработки

Календарные сроки не фиксируются. Порядок инкрементов:

1. **Каркас проекта**
   - репозиторий, monorepo, Docker Compose, `.env.example`;
   - PostgreSQL + pgvector, Valkey, Taskiq, FastAPI, React/Vite;
   - auth, tenants, RBAC, миграции, health, observability.

2. **Данные**
   - загрузчик Binance Vision;
   - Parquet-каталог, DuckDB;
   - BTCUSDT/PAXGUSDT, 1m–1w;
   - качество данных, UI data manager.

3. **Профиль объёма и зоны**
   - детекция зон проторговки;
   - профиль по 1m klines;
   - POC/VAH/VAL/HVN/LVN;
   - кэш и API.

4. **Детерминированное ядро**
   - свинги, BOS/CHoCH, sweep;
   - W1/D1/H4/H1/M15/M5;
   - конфликт-детектор;
   - confidence score, AUTO/HITL/NO_TRADE;
   - unit/golden tests.

5. **Бэктест**
   - событийный движок;
   - fees/funding/slippage/latency;
   - multi-week holds;
   - метрики, отчёты, reproducibility;
   - CLI/UI запуска.

6. **График и cockpit**
   - Lightweight Charts;
   - overlays структуры, зон, профиля объёма;
   - positions/PnL/liq;
   - risk dashboard.

7. **Binance connector + OMS + risk**
   - REST/WS/testnet;
   - ордера, позиции, reconciliation;
   - risk checks, kill switch;
   - testnet E2E.

8. **HITL + уведомления**
   - approvals web/TG/VK;
   - 2FA;
   - все действия сделки в оба канала;
   - audit.

9. **AI-агент**
   - OpenCode inference;
   - facts pack, tool calling;
   - конфликт-интерпретация;
   - новости/календарь;
   - RAG;
   - guardrails;
   - evaluation.

10. **Мультитенантность**
    - до 3 пользователей;
    - изоляция, квоты, admin;
    - E2E.

11. **Production**
    - Токио;
    - мониторинг, бэкапы, CI/CD;
    - paper trading;
    - приёмка.

---

## 9. Порядок контроля и приёмки

### 9.1. Виды испытаний

- Unit, integration, E2E, contract tests.
- Backtest validation и reproducibility.
- Testnet order lifecycle.
- Paper trading.
- Performance/load.
- Security: dependency scan, secret scan, OWASP checklist, pen-test.
- UAT с Заказчиком.
- Recovery/chaos: WS disconnect, API timeout, 429/418, DB restart, clock drift.

### 9.2. Приёмочные сценарии

| ID | Сценарий | Ожидание |
|---|---|---|
| AC-01 | Загрузка BTCUSDT/PAXGUSDT 1m за 5 лет | Checksum OK, покрытие, отчёт |
| AC-02 | Бэктест с одинаковым конфигом/данными | Идентичный результат |
| AC-03 | Testnet: лимит, частичное заполнение, отмена, SL/TP | Корректный lifecycle |
| AC-04 | Live PnL/liq vs Binance | Расхождение ≤ 0,1% / 1 тик |
| AC-05 | Изменение плеча/риска | Diff, preview, approval, audit, rollback |
| AC-06 | Kill switch из web/TG/VK | Pause/cancel/flatten работают |
| AC-07 | Критическая новость | AI-алерт, кнопка Stop, approval, pause |
| AC-08 | AI пытается выполнить ордер | Запрещено, создаётся proposal |
| AC-09 | Разрыв WS/рестарт | Reconnect, reconciliation, нет дублей |
| AC-10 | Просроченный approval | Безопасное действие по умолчанию |
| AC-11 | Paper trading | Uptime ≥ 99,5%, нет критических инцидентов |
| AC-12 | Security checklist | Нет critical/high, секретов в git |
| AC-13 | Performance | Метрики NFR-PERF достигнуты |
| AC-14 | Документация | Полный комплект |
| AC-15 | Профиль объёма | POC/VAH/VAL совпадают с эталоном |
| AC-16 | Конфликт HTF/LTF | Автовход отключён, AI объясняет |
| AC-17 | Мультитенантность | 3 tenant, данные изолированы |
| AC-18 | Уведомления | Все действия сделки в VK и TG |
| AC-19 | AUTO/HITL/NO_TRADE | Решения соответствуют confidence/конфликту |
| AC-20 | MA/EMA | Не используются в стратегии и UI |

### 9.3. Дефекты

- Blocker/Critical — приёмка невозможна.
- Major — должны быть исправлены или явно приняты Заказчиком с планом.
- Minor — допускаются со списком.

### 9.4. Важно

Приёмка **не означает гарантию доходности**. Она подтверждает корректность реализации, воспроизводимость, устойчивость и безопасность. Стратегия может быть убыточной после комиссий, funding и проскальзывания.

---

## 10. Риски и меры

| Риск | Мера |
|---|---|
| Стратегия убыточна после costs | Walk-forward, OOS, stress costs, paper trading, малый live-пилот |
| Переоптимизация | Ограничение параметров, Monte Carlo, out-of-sample |
| PAXG менее ликвиден, weekend gaps | Отдельные лимиты, spread/liquidity-фильтр, уменьшенный размер |
| Binance API меняется | Адаптер, contract tests, feature flags |
| Binance ограничивает юрисдикцию | Юридическая проверка, IP-whitelist, без обхода ограничений |
| AI галлюцинирует | Tool-first, цитаты, валидация чисел, HITL |
| Prompt injection из новостей | Изоляция данных, системные инструкции, фильтры |
| Ключи API украдены | Без withdraw, IP-whitelist, шифрование, ротация |
| Сервер упал | Watchdog, автоперезапуск, бэкапы, RTO/RPO, standby |
| Ошибка человека | Confirmations, 2FA, audit, лимиты |
| Новостной шум | Severity, dedup, cooldown, настройки |
| 5% риск + 15x плечо | Liquidation buffer, max portfolio heat, предупреждения |

---

## 11. Открытые вопросы

Все ключевые решения согласованы. Остались эксплуатационные детали, которые уточняются по мере разработки:

1. Домен и провайдер в Токио.
2. Ключи OpenCode inference для production.
3. Ключи новостных API (CryptoPanic, Finnhub, FRED).
4. Реквизиты для юридических документов.
5. Финальная схема частичных фиксаций (50% на 1:2, 25% на 1:3, 25% runner) — подтверждена.

---

## Приложение A. Стартовые параметры стратегии

| Параметр | Значение по умолчанию | Диапазон |
|---|---|---|
| Symbols | BTCUSDT, PAXGUSDT | — |
| Market | USDⓈ-M perpetual | — |
| Margin mode | Isolated | Isolated/Cross |
| Position mode | One-way | One-way/Hedge |
| Global TF | 1w | — |
| HTF | 1d, 4h, 1h | — |
| LTF | 15m, 5m | — |
| Execution TF | 1m/5m | — |
| Swing left/right | 2/2 | 1–5 |
| Swing ATR filter | 0.5 ATR | 0–2 |
| BOS body close | true | — |
| BOS buffer | 0.1 ATR | 0–1 |
| Impulse ATR mult | 1.2 | 0.5–3 |
| Volume mult | 1.5 | 1–3 |
| CHoCH confirmation | body close | body/CHoCH+BOS |
| POI types | OB, FVG, consolidation zone | — |
| Entry mode | limit retracement | limit/market |
| Entry retracement | 50% | 30–79% |
| SL mode | absolute_swing | absolute/local/ltf |
| SL buffer | 0.3 ATR | 0.1–1 |
| Partial TP | 50% at RR 2 | — |
| Runner | 25% at RR 3 + 25% to next liquidity | — |
| BE after | new LTF BOS | — |
| Risk per trade | 2% | 2–5% |
| Max portfolio heat | 10% | 1–15% |
| Leverage default | 10x | 10–15x |
| Max positions | 3 | 1–5 |
| Max daily loss | 10% | 1–20% |
| Max drawdown | 20% | 5–30% |
| News blackout | 30 min | 0–120 |
| Cooldown after loss | 60 min | 0–24h |
| Volume profile bins | 150 | 50–300 |
| Value area | 70% | 50–90% |
| MA/EMA | disabled | — |

Значения — стартовые, требуют бэктеста и согласования. Не являются рекомендацией.

---

## Приложение B. Формулы

**Размер позиции:**

```
risk_amount = equity * risk_pct
stop_distance = abs(entry - stop)
qty_raw = risk_amount / stop_distance
qty = floor(qty_raw / stepSize) * stepSize
notional = qty * entry
margin = notional / leverage
```

**PnL long/short:**

```
PnL_long  = (mark - entry) * qty - fees + funding
PnL_short = (entry - mark) * qty - fees + funding
ROE = PnL / initial_margin
PnL_pct = PnL / equity
```

**RR:**

```
RR = abs(TP - entry) / abs(entry - SL)
```

**Оценка ликвидации (isolated, упрощённо):**

```
long_liq  ≈ entry * (1 - 1/leverage + MMR)
short_liq ≈ entry * (1 + 1/leverage - MMR)
```

Точная цена ликвидации берётся из Binance `positionRisk`; для предварительного расчёта учитываются leverage brackets, maintenance amount, комиссии и funding. В бэктесте — та же модель.

**Профиль объёма (приближение по 1m):**

```
для каждой свечи:
  распределить volume по [low, high] в bin-сетку
POC = bin с max volume
VAH/VAL = расширение от POC до 70% total volume
```

---

## Приложение C. Карта экранов

1. Login / 2FA.
2. Cockpit.
3. Chart & analysis.
4. Positions / orders.
5. Trade journal.
6. Backtest lab.
7. Data manager.
8. Strategy settings.
9. Risk settings.
10. AI chat / event feed.
11. Approvals.
12. Reports / audit.
13. Admin / users / API keys.
14. System health.
15. Onboarding / go-live checklist.

---

## Приложение D. Переменные окружения (ориентир)

```dotenv
APP_ENV=dev
APP_NAME=StructureBreak
APP_BASE_URL=http://localhost:8000
PUBLIC_BASE_URL=
TIMEZONE=Europe/Moscow
LOG_LEVEL=INFO

POSTGRES_DB=structurebreak
POSTGRES_USER=structurebreak
POSTGRES_PASSWORD=CHANGE_ME
DATABASE_URL=postgresql+asyncpg://structurebreak:CHANGE_ME@db:5432/structurebreak
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

VALKEY_URL=valkey://valkey:6379/0
TASKIQ_BROKER_URL=valkey://valkey:6379/1

JWT_SECRET=CHANGE_ME_LONG_RANDOM_SECRET
JWT_ALGORITHM=HS256
JWT_EXPIRES_MINUTES=60
SESSION_COOKIE_SECURE=true
CORS_ORIGINS=http://localhost:5173

BINANCE_API_KEY=CHANGE_ME
BINANCE_API_SECRET=CHANGE_ME
BINANCE_TESTNET=true
BINANCE_FAPI_BASE_URL=https://fapi.binance.com
BINANCE_FAPI_TESTNET_URL=https://testnet.binancefuture.com
BINANCE_WS_BASE_URL=wss://fstream.binance.com

LLM_PRIMARY_BASE_URL=https://opencode.ai/inference
LLM_PRIMARY_API_KEY=CHANGE_ME
LLM_PRIMARY_MODEL=deepseek-v4.1-flash
LLM_PRIMARY_TIMEOUT_SECONDS=60
LLM_PRIMARY_MAX_TOKENS=2000
LLM_FALLBACK_ENABLED=true
LLM_FALLBACK_MODEL=GigaChat-2

EMBEDDING_BASE_URL=https://opencode.ai/inference
EMBEDDING_API_KEY=CHANGE_ME
EMBEDDING_MODEL=qwen3-embedding-8b
EMBEDDING_DIMENSIONS=1024

TELEGRAM_BOT_TOKEN=CHANGE_ME
TELEGRAM_WEBHOOK_SECRET=CHANGE_ME
TELEGRAM_ADMIN_ID=0

VK_GROUP_TOKEN=CHANGE_ME
VK_CONFIRMATION_TOKEN=CHANGE_ME
VK_ADMIN_ID=0

CRYPTOPANIC_TOKEN=
FINNHUB_API_KEY=
FRED_API_KEY=

RISK_DEFAULT_PCT=2.0
RISK_MAX_PCT=5.0
LEVERAGE_DEFAULT=10
LEVERAGE_MAX=15
MAX_PORTFOLIO_HEAT_PCT=10.0
MAX_DAILY_LOSS_PCT=10.0
MAX_DRAWDOWN_PCT=20.0

SENTRY_DSN=
METRICS_ENABLED=true
BACKUP_ENABLED=true
BACKUP_S3_ENABLED=false
```

---

## Приложение E. Источники и происхождение требований

- `bos_choch_strategy.txt` — теоретический каркас стратегии.
- Видео 1 (портрет) — практический разбор золота: зоны, ликвидность, профиль объёма, HTF/LTF.
- Видео 2 (ландшафт) — практический разбор BTCUSDT: ложный BOS, ликвидность, зеркальные уровни, счётчик касаний, свинг-удержание.
- Решения Заказчика от 05.12.2026 — фьючерсы, BTC+PAXG, авто/HITL, риск 2–5%, плечо 10–15x, RR 1:2/1:3, мультитенантность до 3, OpenCode inference, профиль объёма, отсутствие MA/EMA, W1-контекст.
