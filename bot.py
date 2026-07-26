import asyncio
import logging
import os
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery, FSInputFile, LabeledPrice
)
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

from config import (
    BOT_TOKEN, ADMIN_IDS, TON_CENTER_API_KEY, TON_WALLET_ADDRESS,
    EMOJI_STARS, EMOJI_PREMIUM, EMOJI_USER, EMOJI_PHONE
)
from telegram_service import TelegramService
from ton_service import TONService
from fragment_service import FragmentService

# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PHOTO_PATH = os.path.join(BASE_DIR, "welcome.jpg")

ton_service = TONService(TON_CENTER_API_KEY) if TON_CENTER_API_KEY else None

# ============================================================
# ХРАНИЛИЩЕ (в памяти)
# ============================================================
users_db = {}
orders_db = []

# ============================================================
# ПОМОЩНИКИ
# ============================================================
def ce(emoji_id, fallback):
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


def is_admin(user_id):
    return user_id in ADMIN_IDS


def get_user(user_id):
    if user_id not in users_db:
        users_db[user_id] = {"username": "", "balance": 0, "orders": []}
    return users_db[user_id]


def add_order(user_id, order_type, data, status="pending"):
    order = {
        "id": len(orders_db) + 1,
        "user_id": user_id,
        "type": order_type,
        "data": data,
        "status": status,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    orders_db.append(order)
    get_user(user_id)["orders"].append(order["id"])
    return order["id"]


# ============================================================
# FSM СОСТОЯНИЯ
# ============================================================
class BuyUsernameState(StatesGroup):
    waiting_username = State()
    waiting_tx_hash = State()


class AdminStates(StatesGroup):
    waiting_broadcast = State()
    waiting_balance_user_id = State()
    waiting_balance_amount = State()


# ============================================================
# КЛАВИАТУРЫ
# ============================================================
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⭐ Звёзды", callback_data="buy_stars"),
            InlineKeyboardButton(text="💎 Премиум", callback_data="buy_premium"),
        ],
        [
            InlineKeyboardButton(text="👤 Юзернеймы", callback_data="buy_usernames"),
            InlineKeyboardButton(text="📱 Номера", callback_data="buy_numbers"),
        ],
        [
            InlineKeyboardButton(text="🏦 Профиль", callback_data="profile"),
        ]
    ])


def back_button():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]
    ])


def profile_menu(balance=0):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Пополнить баланс звёздами", callback_data="topup_stars")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]
    ])


# ============================================================
# АДМИН КЛАВИАТУРЫ
# ============================================================
def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats"),
            InlineKeyboardButton(text="📋 Заказы", callback_data="admin_orders"),
        ],
        [
            InlineKeyboardButton(text="💰 Балансы", callback_data="admin_balances"),
            InlineKeyboardButton(text="📢 Рассылка", callback_data="admin_broadcast"),
        ],
        [
            InlineKeyboardButton(text="⛓ TON Транзакции", callback_data="admin_ton_tx"),
        ],
        [
            InlineKeyboardButton(text="🔙 В меню", callback_data="back_main"),
        ]
    ])


def admin_orders_menu():
    kb = []
    recent = orders_db[-10:][::-1] if orders_db else []
    for o in recent:
        status_emoji = "🟡" if o["status"] == "pending" else "🟢" if o["status"] == "done" else "🔴"
        kb.append([InlineKeyboardButton(
            text=f'{status_emoji} #{o["id"]} | {o["type"]} | {o["data"][:20]}',
            callback_data=f'admin_order_{o["id"]}'
        )])
    kb.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def admin_order_detail(order_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Выполнен", callback_data=f"admin_order_done_{order_id}")],
        [InlineKeyboardButton(text="❌ Отменён", callback_data=f"admin_order_cancel_{order_id}")],
        [InlineKeyboardButton(text="🔙 Назад к заказам", callback_data="admin_orders")],
    ])


# ============================================================
# ТЕКСТЫ
# ============================================================
WELCOME_CAPTION = (
    'Приветствую тебя в магазине <b>EstonGram</b>!\n\n'
    'Тут можно купить:\n'
    + ce(EMOJI_STARS, "⭐") + ' <b>Звёзды</b>\n'
    + ce(EMOJI_PREMIUM, "💎") + ' <b>Telegram Premium</b>\n'
    + ce(EMOJI_USER, "👤") + ' <b>Юзернеймы</b>\n'
    + ce(EMOJI_PHONE, "📱") + ' <b>Виртуальные номера</b>\n\n'
    'Выбери нужный раздел ниже 👇'
)

BUY_TEXTS = {
    "stars": (
        '<b>' + ce(EMOJI_STARS, "⭐") + ' Звёзды Telegram</b>\n\n'
        'Выбери количество:\n'
        '• 50 ⭐ — 100₽\n'
        '• 100 ⭐ — 180₽\n'
        '• 250 ⭐ — 400₽\n\n'
        'Нажми «Назад» чтобы вернуться.'
    ),
    "premium": (
        '<b>' + ce(EMOJI_PREMIUM, "💎") + ' Telegram Premium</b>\n\n'
        'Выбери срок подписки:\n'
        '• 1 месяц\n'
        '• 3 месяца\n'
        '• 12 месяцев\n\n'
        'Нажми «Назад» чтобы вернуться.'
    ),
    "usernames": (
        '<b>' + ce(EMOJI_USER, "👤") + ' Юзернеймы</b>\n\n'
        'Отправь желаемый <b>@username</b> в чат,\n'
        'и мы проверим его доступность через Telegram + Fragment.\n\n'
        'Нажми «Назад» чтобы вернуться.'
    ),
    "numbers": (
        '<b>' + ce(EMOJI_PHONE, "📱") + ' Виртуальные номера</b>\n\n'
        'Доступные страны:\n'
        '• 🇷🇺 Россия\n'
        '• 🇰🇿 Казахстан\n'
        '• 🇺🇦 Украина\n\n'
        'Нажми «Назад» чтобы вернуться.'
    ),
}


# ============================================================
# КОМАНДЫ
# ============================================================
@dp.message(Command("start"))
async def cmd_start(message: Message):
    user = get_user(message.from_user.id)
    user["username"] = message.from_user.username or ""
    photo = FSInputFile(PHOTO_PATH)
    await message.answer_photo(photo=photo, caption=WELCOME_CAPTION, reply_markup=main_menu())


@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ У тебя нет доступа к админ-панели.")
        return
    await message.answer(
        "<b>🛠 Админ-панель EstonGram</b>\n\nВыбери раздел:",
        reply_markup=admin_menu()
    )


# ============================================================
# КАТЕГОРИИ ПОКУПОК
# ============================================================
@dp.callback_query(F.data.startswith("buy_"))
async def buy_handler(callback: CallbackQuery, state: FSMContext):
    category = callback.data.replace("buy_", "")
    if category == "usernames":
        await state.set_state(BuyUsernameState.waiting_username)
        await callback.message.edit_caption(caption=BUY_TEXTS["usernames"], reply_markup=back_button())
        await callback.answer("Введи @username в чат")
        return
    text = BUY_TEXTS.get(category, "Раздел в разработке ⚙️")
    await callback.message.edit_caption(caption=text, reply_markup=back_button())
    await callback.answer()


# ============================================================
# ПОКУПКА ЮЗЕРНЕЙМА
# ============================================================
@dp.message(BuyUsernameState.waiting_username)
async def process_username(message: Message, state: FSMContext):
    username = message.text.strip().lstrip("@").lower()
    if len(username) < 5:
        await message.answer("❌ Username слишком короткий. Минимум 5 символов.")
        return

    tg_check = TelegramService.check_username(username)
    if not tg_check["available"]:
        reason = tg_check.get("reason", "занят")
        await message.answer(
            '❌ Username <b>@' + username + '</b> недоступен.\nПричина: <i>' + reason + '</i>',
            reply_markup=back_button()
        )
        await state.clear()
        return

    frag_info = FragmentService.get_username_info(username)
    price_ton = frag_info.get("price_ton") or FragmentService.estimate_price(username)
    await state.update_data(username=username, price_ton=price_ton)

    if not TON_WALLET_ADDRESS or TON_WALLET_ADDRESS == "ВСТАВЬ_СЮДА_TON_АДРЕС":
        await message.answer(
            "⚠️ <b>TON-кошелёк магазина не настроен.</b>\nОбратись к администратору.",
            reply_markup=back_button()
        )
        await state.clear()
        return

    order_id = add_order(message.from_user.id, "username", "@" + username)

    caption = (
        '<b>' + ce(EMOJI_USER, "👤") + ' Покупка username #' + str(order_id) + '</b>\n\n'
        'Username: <code>@' + username + '</code>\n'
        'Цена: <b>' + f"{price_ton:.2f}" + ' TON</b>\n\n'
        'Для оплаты отправь <b>' + f"{price_ton:.2f}" + ' TON</b> на адрес:\n'
        '<code>' + TON_WALLET_ADDRESS + '</code>\n\n'
        '⚠️ <b>Обязательно добавь комментарий:</b>\n'
        '<code>estongram_' + username + '</code>\n\n'
        'После отправки напиши хеш транзакции (64 символа) в этот чат.'
    )
    await message.answer(caption, reply_markup=back_button())
    await state.set_state(BuyUsernameState.waiting_tx_hash)

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                '🛒 <b>Новый заказ #' + str(order_id) + '</b>\n\n'
                'Покупатель: ' + message.from_user.full_name + ' (@' + (message.from_user.username or "нет") + ')\n'
                'ID: <code>' + str(message.from_user.id) + '</code>\n'
                'Username: <code>@' + username + '</code>\n'
                'Цена: ' + f"{price_ton:.2f}" + ' TON'
            )
        except:
            pass


@dp.message(BuyUsernameState.waiting_tx_hash)
async def process_tx_hash(message: Message, state: FSMContext):
    tx_hash = message.text.strip()
    data = await state.get_data()
    username = data.get("username")
    price_ton = data.get("price_ton", 0)

    if not username:
        await message.answer("❌ Ошибка сессии. Начни заново через /start")
        await state.clear()
        return

    if not ton_service:
        await message.answer(
            "⚠️ <b>TON API не настроен.</b> Админ проверит платёж вручную.",
            reply_markup=back_button()
        )
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    '🛒 <b>Заявка на username</b>\n'
                    'Покупатель: ' + message.from_user.full_name + '\n'
                    'Username: <code>@' + username + '</code>\n'
                    'TX Hash: <code>' + tx_hash + '</code>\n'
                    'Проверь вручную: https://tonscan.org/tx/' + tx_hash
                )
            except:
                pass
        await state.clear()
        return

    expected_nano = int(price_ton * 1_000_000_000)
    comment = "estongram_" + username
    result = ton_service.verify_payment(TON_WALLET_ADDRESS, expected_nano, comment=comment, lookback_minutes=60)

    if result.get("paid"):
        await message.answer(
            '✅ <b>Платёж подтверждён!</b>\n\n'
            'Username: <code>@' + username + '</code>\n'
            'Сумма: <b>' + f"{result['amount_ton']:.2f}" + ' TON</b>\n\n'
            'Админ скоро свяжется для передачи username.',
            reply_markup=main_menu()
        )
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    '✅ <b>Оплачен заказ!</b>\n'
                    'Покупатель: ' + message.from_user.full_name + '\n'
                    'Username: <code>@' + username + '</code>\n'
                    'Сумма: ' + f"{result['amount_ton']:.2f}" + ' TON\n'
                    'TX: <code>' + result["tx_hash"] + '</code>'
                )
            except:
                pass
    else:
        await message.answer(
            '⏳ <b>Платёж не найден.</b>\n\n'
            'Возможные причины:\n'
            '• Транзакция ещё не подтверждена (подожди 1-2 минуты)\n'
            '• Неверная сумма или комментарий\n'
            '• Неправильный адрес\n\n'
            'Попробуй отправить хеш ещё раз или обратись к админу.',
            reply_markup=back_button()
        )
    await state.clear()


# ============================================================
# ПРОФИЛЬ
# ============================================================
@dp.callback_query(F.data == "profile")
async def show_profile(callback: CallbackQuery):
    user = get_user(callback.from_user.id)
    balance = user["balance"]
    orders_count = len(user["orders"])
    caption = (
        '<b>🏦 Твой профиль</b>\n\n'
        'Баланс: ' + ce(EMOJI_STARS, "⭐") + ' <b>' + str(balance) + '</b> звёзд\n'
        'Заказов: <b>' + str(orders_count) + '</b>\n'
        'Статус: <b>Покупатель</b>\n\n'
        'Нажми кнопку ниже, чтобы пополнить баланс.'
    )
    await callback.message.edit_caption(caption=caption, reply_markup=profile_menu(balance))
    await callback.answer()


@dp.callback_query(F.data == "topup_stars")
async def topup_stars(callback: CallbackQuery):
    await bot.send_invoice(
        chat_id=callback.message.chat.id,
        title="Пополнение баланса EstonGram",
        description="Пополни баланс звёздами для покупок в магазине",
        payload="estongram_topup_100",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="100 Stars", amount=100)],
    )
    await callback.answer("💰 Инвойс отправлен! Оплати в диалоге выше.")


# ============================================================
# НАЗАД
# ============================================================
@dp.callback_query(F.data == "back_main")
async def back_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_caption(caption=WELCOME_CAPTION, reply_markup=main_menu())
    await callback.answer()


# ============================================================
# ПРЕДПЛАТЕЖНЫЕ ОБРАБОТЧИКИ (Stars)
# ============================================================
@dp.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    amount = message.successful_payment.total_amount
    user = get_user(message.from_user.id)
    user["balance"] += amount
    await message.answer(
        '✅ <b>Оплата прошла успешно!</b>\n\n'
        'Зачислено: <b>' + str(amount) + '</b> ⭐\n'
        'Баланс: <b>' + str(user["balance"]) + '</b> ⭐\n\n'
        'Теперь можешь делать покупки в магазине!',
        reply_markup=main_menu()
    )


# ============================================================
# АДМИН-ПАНЕЛЬ
# ============================================================
@dp.callback_query(F.data == "admin_back")
async def admin_back(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    await callback.message.edit_text(
        "<b>🛠 Админ-панель EstonGram</b>\n\nВыбери раздел:",
        reply_markup=admin_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    total_users = len(users_db)
    total_orders = len(orders_db)
    pending = sum(1 for o in orders_db if o["status"] == "pending")
    done = sum(1 for o in orders_db if o["status"] == "done")
    total_balance = sum(u["balance"] for u in users_db.values())
    text = (
        '<b>📊 Статистика EstonGram</b>\n\n'
        '👤 Пользователей: <b>' + str(total_users) + '</b>\n'
        '📋 Всего заказов: <b>' + str(total_orders) + '</b>\n'
        '🟡 В ожидании: <b>' + str(pending) + '</b>\n'
        '🟢 Выполнено: <b>' + str(done) + '</b>\n'
        '⭐ Всего звёзд на балансах: <b>' + str(total_balance) + '</b>\n'
    )
    await callback.message.edit_text(text, reply_markup=admin_menu())
    await callback.answer()


@dp.callback_query(F.data == "admin_orders")
async def admin_orders(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    if not orders_db:
        await callback.message.edit_text("📋 Заказов пока нет.", reply_markup=admin_menu())
        await callback.answer()
        return
    await callback.message.edit_text(
        "<b>📋 Последние заказы</b> (кликни для управления):",
        reply_markup=admin_orders_menu()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("admin_order_"))
async def admin_order_detail_handler(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return

    parts = callback.data.split("_")
    if len(parts) == 3 and parts[2].isdigit():
        order_id = int(parts[2])
        order = next((o for o in orders_db if o["id"] == order_id), None)
        if not order:
            await callback.answer("Заказ не найден")
            return
        user = users_db.get(order["user_id"], {})
        text = (
            '<b>📋 Заказ #' + str(order["id"]) + '</b>\n\n'
            'Тип: <b>' + order["type"] + '</b>\n'
            'Данные: <code>' + order["data"] + '</code>\n'
            'Статус: <b>' + order["status"] + '</b>\n'
            'Время: ' + order["time"] + '\n\n'
            'Покупатель: <code>' + str(order["user_id"]) + '</code>\n'
            '@' + user.get("username", "нет")
        )
        await callback.message.edit_text(text, reply_markup=admin_order_detail(order_id))
        await callback.answer()

    elif len(parts) == 4 and parts[2] in ("done", "cancel") and parts[3].isdigit():
        order_id = int(parts[3])
        new_status = "done" if parts[2] == "done" else "cancelled"
        for o in orders_db:
            if o["id"] == order_id:
                o["status"] = new_status
                break
        await callback.answer("Статус обновлён: " + new_status)
        await admin_orders(callback)


@dp.callback_query(F.data == "admin_balances")
async def admin_balances(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    sorted_users = sorted(users_db.items(), key=lambda x: x[1]["balance"], reverse=True)[:10]
    lines = ['<b>💰 Топ-10 по балансу</b>\n']
    for uid, u in sorted_users:
        lines.append('<code>' + str(uid) + '</code> | @' + u.get("username", "?") + ' | ⭐ ' + str(u["balance"]))
    if not sorted_users:
        lines.append("Пока нет данных.")
    text = "\n".join(lines)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Изменить баланс", callback_data="admin_balance_edit")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_back")]
    ])
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data == "admin_balance_edit")
async def admin_balance_edit(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    await state.set_state(AdminStates.waiting_balance_user_id)
    await callback.message.edit_text(
        "<b>➕ Изменение баланса</b>\n\nВведи ID пользователя (цифрами):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Отмена", callback_data="admin_back")]
        ])
    )
    await callback.answer()


@dp.message(AdminStates.waiting_balance_user_id)
async def admin_balance_user_id(message: Message, state: FSMContext):
    try:
        uid = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введи числовой ID пользователя.")
        return
    await state.update_data(target_user_id=uid)
    await state.set_state(AdminStates.waiting_balance_amount)
    await message.answer(
        "Пользователь: <code>" + str(uid) + "</code>\n"
        "Текущий баланс: ⭐ " + str(get_user(uid)["balance"]) + "\n\n"
        "Введи новый баланс (число):"
    )


@dp.message(AdminStates.waiting_balance_amount)
async def admin_balance_amount(message: Message, state: FSMContext):
    try:
        amount = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введи число.")
        return
    data = await state.get_data()
    uid = data.get("target_user_id")
    if uid:
        get_user(uid)["balance"] = amount
        await message.answer(
            '✅ Баланс пользователя <code>' + str(uid) + '</code> обновлён: <b>⭐ ' + str(amount) + '</b>',
            reply_markup=admin_menu()
        )
    await state.clear()


@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    await state.set_state(AdminStates.waiting_broadcast)
    await callback.message.edit_text(
        "<b>📢 Рассылка</b>\n\n"
        "Всего пользователей: <b>" + str(len(users_db)) + "</b>\n\n"
        "Введи текст сообщения для рассылки:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Отмена", callback_data="admin_back")]
        ])
    )
    await callback.answer()


@dp.message(AdminStates.waiting_broadcast)
async def admin_broadcast_send(message: Message, state: FSMContext):
    text = message.text
    sent = 0
    failed = 0
    for uid in list(users_db.keys()):
        try:
            await bot.send_message(uid, text)
            sent += 1
        except:
            failed += 1
    await message.answer(
        '✅ <b>Рассылка завершена!</b>\n\n'
        'Доставлено: <b>' + str(sent) + '</b>\n'
        'Не доставлено: <b>' + str(failed) + '</b>',
        reply_markup=admin_menu()
    )
    await state.clear()


@dp.callback_query(F.data == "admin_ton_tx")
async def admin_ton_tx(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа")
        return
    if not ton_service:
        await callback.message.edit_text("⚠️ TON API не настроен.", reply_markup=admin_menu())
        await callback.answer()
        return
    if not TON_WALLET_ADDRESS or TON_WALLET_ADDRESS == "ВСТАВЬ_СЮДА_TON_АДРЕС":
        await callback.message.edit_text("⚠️ TON-адрес не настроен.", reply_markup=admin_menu())
        await callback.answer()
        return

    data = ton_service.get_transactions(TON_WALLET_ADDRESS, limit=5)
    if not data.get("ok"):
        await callback.message.edit_text(
            '❌ Ошибка TON API:\n<code>' + data.get("error", "Unknown") + '</code>',
            reply_markup=admin_menu()
        )
        await callback.answer()
        return

    txs = data.get("result", [])
    if not txs:
        await callback.message.edit_text("⛓ Транзакций не найдено.", reply_markup=admin_menu())
        await callback.answer()
        return

    lines = ["<b>⛓ Последние TON-транзакции</b>\n"]
    for tx in txs[:5]:
        in_msg = tx.get("in_msg", {})
        value = int(in_msg.get("value", 0)) / 1e9
        comment = in_msg.get("message", "")[:50] or "(без комментария)"
        tx_hash = tx.get("transaction_id", {}).get("hash", "")[:20] + "..."
        lines.append(
            '<code>' + tx_hash + '</code>\n'
            '💎 ' + f"{value:.3f}" + ' TON | 📝 ' + comment + '\n'
        )
    await callback.message.edit_text("\n".join(lines), reply_markup=admin_menu())
    await callback.answer()


# ============================================================
# ЗАПУСК
# ============================================================
async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
