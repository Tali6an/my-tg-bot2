import asyncio
import logging
import os
import random
import sys
import json
from typing import Dict

from aiogram import Bot, Dispatcher, F, Router, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

# Простая файловая БД для сохранения балансов между перезапусками
DB_PATH = "db.json"
MEMORY_DB: Dict[str, Dict] = {}


def load_db():
    global MEMORY_DB
    try:
        if os.path.exists(DB_PATH):
            with open(DB_PATH, "r", encoding="utf-8") as f:
                MEMORY_DB = json.load(f)
                # keys come as strings from JSON; convert as needed on access
    except Exception as e:
        logging.exception("Failed to load DB: %s", e)


def save_db():
    try:
        with open(DB_PATH, "w", encoding="utf-8") as f:
            json.dump(MEMORY_DB, f, ensure_ascii=False, indent=2)
    except Exception:
        logging.exception("Failed to save DB")


def get_user_data(user_id: int):
    key = str(user_id)
    if key not in MEMORY_DB:
        MEMORY_DB[key] = {"balance": 1000}
        save_db()
    return MEMORY_DB[key]


def get_balance(user_id: int) -> int:
    return int(get_user_data(user_id).get("balance", 0))


def add_balance(user_id: int, amount: int):
    if amount == 0:
        return
    data = get_user_data(user_id)
    data["balance"] = get_balance(user_id) + int(amount)
    save_db()


def subtract_balance(user_id: int, amount: int) -> bool:
    bal = get_balance(user_id)
    if bal < amount:
        return False
    data = get_user_data(user_id)
    data["balance"] = bal - int(amount)
    save_db()
    return True


# Конфигурация
TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    logging.warning("BOT_TOKEN not set in environment. Please set BOT_TOKEN. Exiting.")
    # Не храним токен в репозитории — требуем переменную окружения
    # Прекращаем запуск, чтобы не запустить бота с пустым токеном
    # (если вы хотите временно использовать старый токен, задайте его в env BOT_TOKEN)

ADMINS_FULL = [6101005448]
ADMIN_USERNAME = "dvestl"

TARRIFS = {
    "pack_1": {"COINS": 100_000, "STARS": 25, "label": "100.000 COINS"},
    "pack_2": {"COINS": 250_000, "STARS": 100, "label": "250.000 COINS"},
    "pack_3": {"COINS": 750_000, "STARS": 350, "label": "750.000 COINS"},
    "pack_4": {"COINS": 2_000_000, "STARS": 800, "label": "2.000.000 COINS"},
    "pack_5": {"COINS": 6_000_000, "STARS": 1200, "label": "6.000.000 COINS"},
}

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMINS_FULL


def normalize_text(text: str) -> str:
    return text.strip().lower()


def get_main_keyboard(admin: bool = False) -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton(text="🎮 Играть")],
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💳 Пополнить баланс")],
    ]
    if admin:
        kb.append([KeyboardButton(text="⚙️ Админ панель")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        f"Добро пожаловать, {html.bold(message.from_user.full_name)}!\nВыберите действие в меню ниже:",
        reply_markup=get_main_keyboard(is_admin(message.from_user.id)),
    )


@router.message(lambda message: isinstance(message.text, str) and "профил" in normalize_text(message.text))
async def profile_handler(message: Message):
    bal = get_balance(message.from_user.id)
    await message.answer(
        f"<b>👤 Ваш Профиль</b>\n\n"
        f"<b>Имя:</b> {html.quote(message.from_user.full_name)}\n"
        f"<b>ID:</b> <code>{message.from_user.id}</code>\n"
        f"<b>Баланс:</b> 💰 {bal:,} COINS"
    )


@router.message(lambda message: isinstance(message.text, str) and "игра" in normalize_text(message.text))
async def play_info(message: Message):
    await message.answer(
        "🎰 <b>Игра против бота:</b>\n\n"
        "Отправьте команду <code>/play сумма</code> чтобы сделать ставку.\n"
        "Пример: <code>/play 500</code>"
    )


@router.message(Command("play"))
async def play_game(message: Message):
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("⚠️ Укажите сумму ставки! Пример: <code>/play 500</code>")
        return

    try:
        bet = int(parts[1])
    except ValueError:
        await message.answer("⚠️ Ставка должна быть числом!")
        return

    if bet <= 0:
        await message.answer("⚠️ Ставка должна быть больше 0!")
        return

    user_id = message.from_user.id
    # Сначала проверим, достаточно ли средств
    if not subtract_balance(user_id, bet):
        await message.answer("❌ У вас недостаточно COINS на балансе!")
        return

    # Рулетка: 45% проигрыш, 45% выигрыш, 10% ничья (пример)
    roll = random.randint(1, 100)

    if roll <= 45:
        # проигрыш — ставка уже списана
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"📉 <b>Вы проиграли!</b>\n"
            f"Потеряно: -{bet:,} COINS\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )
    elif roll <= 90:
        # выигрыш — выплата 2x ставки (чистая прибыль = ставка)
        win_amount = bet * 2
        add_balance(user_id, win_amount)
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"🎉 <b>Вы выиграли!</b>\n"
            f"Зачислено: +{win_amount:,} COINS\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )
    else:
        # ничья — вернуть ставку
        add_balance(user_id, bet)
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"⚖️ <b>Ничья! Ставка возвращена.</b>\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )


@router.message(lambda message: isinstance(message.text, str) and "пополн" in normalize_text(message.text))
async def deposit_msg(message: Message):
    tariffs_text = ""
    for data in TARRIFS.values():
        tariffs_text += f"• <b>{data['label']}</b> — {data['STARS']} ⭐️\n"

    inline_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 Написать администратору",
                    url=f"https://t.me/{ADMIN_USERNAME}",
                )
            ]
        ]
    )

    await message.answer(
        f"<b>💳 Доступные тарифы:</b>\n\n"
        f"{tariffs_text}\n"
        f"📌 <b>Для пополнения баланса напишите администратору в личные сообщения:</b>\n"
        f"Укажите ваш ID (<code>{message.from_user.id}</code>) и выбранный пакет.",
        reply_markup=inline_kb,
    )


@router.message(lambda message: isinstance(message.text, str) and "админ" in normalize_text(message.text))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав администратора.")
        return
    await message.answer(
        "⚙️ <b>Панель администратора</b>\n\n"
        "Начисление монет:\n"
        "<code>/topup <id> <amount></code>\n\n"
        "Также доступны команды:\n"
        "<code>/balance</code> — показать баланс пользователя (себя)\n"
    )


@router.message(Command("topup"))
async def admin_topup(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав администратора.")
        return
    parts = message.text.split()
    if len(parts) == 3:
        try:
            target_id = int(parts[1])
            amount = int(parts[2])
            add_balance(target_id, amount)
            await message.answer(f"✅ Пользователю <code>{target_id}</code> начислено {amount:,} COINS.")
        except ValueError:
            await message.answer("Неверный формат. Пример: /topup 123456 1000")
    else:
        await message.answer("Неверное количество аргументов. Пример: /topup 123456 1000")


@router.message(Command("balance"))
async def cmd_balance(message: Message):
    bal = get_balance(message.from_user.id)
    await message.answer(f"<b>💰 Ваш баланс:</b> {bal:,} COINS")


async def main():
    load_db()
    if not TOKEN:
        return

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    # Логирование входящих сообщений — с помощью логгера aiogram
    logging.info("Bot starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot stopped")
