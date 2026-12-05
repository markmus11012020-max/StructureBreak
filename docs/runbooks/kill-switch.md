# Runbook: kill switch

## Уровни

1. `pause_new_entries` — запрет новых входов; открытые позиции управляются.
2. `cancel_all` — отменить все открытые ордера.
3. `flatten_all` — закрыть все позиции (требует confirm + 2FA в production).

## Web

Кнопка **STOP TRADING** в верхней панели. Для `flatten_all` — отдельное подтверждение.

## Telegram

`/stop` — pause new entries.
`/close` — flatten all (2FA).
Inline-кнопки в critical alert.

## VK

Аналогично Telegram, клавиатура бота.

## Проверка

- В API: `POST /api/v1/kill-switch`.
- В логах: audit event с actor, scope, временем.
- В execution worker: флаг блокирует новые ордера, но не управление позициями.

## Восстановление

1. Убедиться, что причина остановки устранена.
2. Проверить reconciliation с Binance.
3. Включить `pause_new_entries` → `resume`.
4. Зафиксировать в audit log.
