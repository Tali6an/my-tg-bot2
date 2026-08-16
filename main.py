import os; os.system('pip install aiogram==3.13.1')
import asyncio
import logging
import os
import random
import sys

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

MEMORY_DB = {}

def get_user_data(user_id: int):
    if user_id not in MEMORY_DB:
        MEMORY_DB[user_id] = {"balance": 1000}
    return MEMORY_DB[user_id]

def get_balance(user_id: int) -> int:
    return get_user_data(user_id)["balance"]

def add_balance(user_id: int, amount: int):
    get_user_data(user_id)["balance"] += amount

def subtract_balance(user_id: int, amount: int) -> bool:
    bal = get_balance(user_id)
    if bal < amount:
        return False
    get_user_data(user_id)["balance"] -= amount
    return True

TOKEN = "8304973464:AAGwdMB0-S2kn9Fk1NqYXHAiZ_tuLlL05G0"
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
        reply_markup=get_main_keyboard(is_admin(message.from_user.id))
    )

@router.message(F.text == "👤 Профиль")
async def profile_handler(message: Message):
    bal = get_balance(message.from_user.id)
    await message.answer(
        f"<b>👤 Ваш Профиль</b>\n\n"
        f"<b>Имя:</b> {html.quote(message.from_user.full_name)}\n"
        f"<b>ID:</b> <code>{message.from_user.id}</code>\n"
        f"<b>Баланс:</b> 💰 {bal:,} COINS"
    )

@router.message(F.text == "🎮 Играть")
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
    if not subtract_balance(user_id, bet):
        await message.answer("❌ У вас недостаточно COINS на балансе!")
        return

    roll = random.randint(1, 100)

    if roll <= 90:
        win_amount = int(bet * 1.5)
        add_balance(user_id, win_amount)
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"🎉 <b>Вы выиграли!</b>\n"
            f"Зачислено: +{win_amount:,} COINS\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )
    elif roll <= 95:
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"📉 <b>Вы проиграли!</b>\n"
            f"Потеряно: -{bet:,} COINS\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )
    else:
        add_balance(user_id, bet)
        await message.answer(
            f"🎲 Выпало число: <b>{roll}/100</b>\n"
            f"⚖️ <b>Ничья! Ставка возвращена.</b>\n"
            f"Текущий баланс: {get_balance(user_id):,} COINS"
        )

@router.message(F.text == "💳 Пополнить баланс")
async def deposit_msg(message: Message):
    tariffs_text = ""
    for data in TARRIFS.values():
        tariffs_text += f"• <b>{data['label']}</b> — {data['STARS']} ⭐️\n"

    inline_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💬 Написать администратору", url=f"https://t.me/{ADMIN_USERNAME}")]
        ]
    )

    await message.answer(
        f"<b>💳 Доступные тарифы:</b>\n\n"
        f"{tariffs_text}\n"
        f"📌 <b>Для пополнения баланса напишите администратору в личные сообщения:</b>\n"
        f"Укажите ваш ID (<code>{message.from_user.id}</code>) и выбранный пакет.",
        reply_markup=inline_kb
    )

@router.message(F.text == "⚙️ Админ панель")
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "⚙️ <b>Панель администратора</b>\n\n"
        "Начисление монет:\n"
        "<code>/topup <id> <amount></code>"
    )

@router.message(Command("topup"))
async def admin_topup(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) == 3:
        try:
            target_id = int(parts[1])
            amount = int(parts[2])
            add_balance(target_id, amount)
            await message.answer(f"✅ Пользователю <code>{target_id}</code> начислено {amount:,} COINS.")
        except ValueError:
            await message.answer("Неверный формат.")

async def main():
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
