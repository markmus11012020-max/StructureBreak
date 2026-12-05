from __future__ import annotations

import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .api_client import BotAPIClient
from .formatting import format_approvals, format_positions, format_status

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
API_TOKEN = os.getenv("BOT_API_TOKEN", "")
API_URL = os.getenv("BOT_API_BASE_URL", "http://localhost:8000")
ALLOWED = {
    int(item)
    for item in os.getenv("TELEGRAM_ALLOWED_IDS", os.getenv("TELEGRAM_ADMIN_ID", "0")).split(",")
    if item.strip().isdigit() and int(item) > 0
}

dp = Dispatcher()
api = BotAPIClient(API_URL, token=API_TOKEN)


def allowed(message: Message) -> bool:
    return bool(
        ALLOWED
        and message.from_user
        and message.from_user.id in ALLOWED
    )


def allowed_callback(callback: CallbackQuery) -> bool:
    return bool(
        ALLOWED
        and callback.from_user
        and callback.from_user.id in ALLOWED
    )


async def deny(message: Message) -> None:
    await message.answer("Доступ запрещён. Добавьте ваш Telegram ID в allowlist.")


async def deny_callback(callback: CallbackQuery) -> None:
    await callback.answer("Доступ запрещён", show_alert=True)


@dp.message(CommandStart())
async def start(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Статус", callback_data="status"),
                InlineKeyboardButton(text="Позиции", callback_data="positions"),
            ],
            [
                InlineKeyboardButton(text="HITL", callback_data="approvals"),
                InlineKeyboardButton(text="Стоп", callback_data="kill:pause"),
            ],
        ]
    )
    await message.answer(
        "StructureBreak бот на связи.\n"
        "Команды: /status /positions /pnl /approvals /stop /help\n"
        "Любой текст — вопрос AI-агенту.",
        reply_markup=keyboard,
    )


@dp.message(Command("help"))
async def help_command(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    await message.answer(
        "/status — здоровье и риск\n"
        "/positions — открытые позиции\n"
        "/pnl — дневной PnL\n"
        "/approvals — HITL-решения\n"
        "/stop — остановить новые входы\n"
        "/id — показать ваш Telegram ID\n"
        "/help — эта справка"
    )


@dp.message(Command("id"))
async def id_command(message: Message) -> None:
    if message.from_user is None:
        return
    status = "разрешён" if allowed(message) else "не в allowlist"
    await message.answer(
        f"Ваш Telegram ID: {message.from_user.id}\n"
        f"Статус доступа: {status}\n"
        "Добавьте ID в TELEGRAM_ADMIN_ID на сервере."
    )


@dp.message(Command("status"))
async def status(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    try:
        health, risk = await asyncio.gather(api.health(), api.risk())
        await message.answer(format_status(health, risk))
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"API недоступен: {type(exc).__name__}")


@dp.message(Command("positions"))
async def positions(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    try:
        await message.answer(format_positions(await api.positions()))
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"Не удалось получить позиции: {type(exc).__name__}")


@dp.message(Command("pnl"))
async def pnl(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    try:
        risk = await api.risk()
        await message.answer(
            f"Daily PnL: {risk.get('daily_pnl_pct', 0):+.2f}%\n"
            f"Drawdown: {risk.get('drawdown_pct', 0):.2f}%\n"
            f"Equity: {risk.get('equity', '?')}"
        )
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"Не удалось получить PnL: {type(exc).__name__}")


@dp.message(Command("approvals"))
async def approvals(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    try:
        items = await api.approvals()
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="Подтвердить", callback_data=f"approve:{item['id']}"),
                    InlineKeyboardButton(text="Отклонить", callback_data=f"reject:{item['id']}"),
                ]
                for item in items[:5]
            ]
        )
        await message.answer(format_approvals(items), reply_markup=keyboard)
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"Не удалось получить HITL: {type(exc).__name__}")


@dp.message(Command("stop"))
async def stop(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, остановить", callback_data="kill:pause"),
                InlineKeyboardButton(text="Отмена", callback_data="kill:cancel"),
            ]
        ]
    )
    await message.answer("Остановить новые входы? Открытые позиции останутся.", reply_markup=keyboard)


@dp.callback_query(F.data == "status")
async def status_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    health, risk = await asyncio.gather(api.health(), api.risk())
    await callback.message.answer(format_status(health, risk))
    await callback.answer()


@dp.callback_query(F.data == "positions")
async def positions_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    await callback.message.answer(format_positions(await api.positions()))
    await callback.answer()


@dp.callback_query(F.data == "approvals")
async def approvals_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    items = await api.approvals()
    await callback.message.answer(format_approvals(items))
    await callback.answer()


@dp.callback_query(F.data.startswith("approve:"))
async def approve_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    approval_id = (callback.data or "").split(":", 1)[1]
    try:
        await api.approve(approval_id, actor=f"tg:{callback.from_user.id}")
        await callback.message.answer(f"HITL {approval_id[:8]} подтверждён.")
    except Exception as exc:  # noqa: BLE001
        await callback.message.answer(
            f"Не удалось исполнить HITL {approval_id[:8]}: {type(exc).__name__}"
        )
    finally:
        await callback.answer()


@dp.callback_query(F.data.startswith("reject:"))
async def reject_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    approval_id = (callback.data or "").split(":", 1)[1]
    try:
        await api.reject(approval_id, actor=f"tg:{callback.from_user.id}")
        await callback.message.answer(f"HITL {approval_id[:8]} отклонён.")
    except Exception as exc:  # noqa: BLE001
        await callback.message.answer(
            f"Не удалось отклонить HITL {approval_id[:8]}: {type(exc).__name__}"
        )
    finally:
        await callback.answer()


@dp.callback_query(F.data == "kill:pause")
async def kill_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    result = await api.kill_switch("pause_new_entries")
    await callback.message.answer(f"Kill switch: {result.get('status')} — {result.get('message')}")
    await callback.answer()


@dp.callback_query(F.data == "kill:cancel")
async def kill_cancel_callback(callback: CallbackQuery) -> None:
    if not allowed_callback(callback):
        await deny_callback(callback)
        return
    await callback.message.answer("Отменено.")
    await callback.answer()


@dp.message(F.text & ~F.text.startswith("/"))
async def chat(message: Message) -> None:
    if not allowed(message):
        await deny(message)
        return
    try:
        response = await api.chat(message.text or "", symbol="BTCUSDT")
        await message.answer(response.get("content", "Нет ответа"))
    except Exception as exc:  # noqa: BLE001
        await message.answer(f"AI недоступен: {type(exc).__name__}")


async def main() -> None:
    if not TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is empty")
    if not API_TOKEN:
        raise SystemExit("BOT_API_TOKEN is empty")
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
