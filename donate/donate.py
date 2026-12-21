import json
import os
from aiogram import Router, F, Bot
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, \
    InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.filters import Command
from aiogram import types

router = Router()

# Твой ID для уведомлений
MY_ID = 1172550236
PROGRESS_FILE = "donate_progress.json"
LIMIT_STARS = 960
LIMIT_RUB = 1700
# Курс для пересчета прогресса
RATE = LIMIT_RUB / LIMIT_STARS 

class DonateState(StatesGroup):
    waiting_for_amount = State()

def get_progress():
    if not os.path.exists(PROGRESS_FILE):
        return {"rub": 0}
    with open(PROGRESS_FILE, "r") as f:
        return json.load(f)

def add_to_progress(amount_rub):
    data = get_progress()
    data["rub"] += amount_rub
    with open(PROGRESS_FILE, "w") as f:
        json.dump(data, f)
    return data["rub"]

def get_status_kb():
    prog = get_progress()
    cur_rub = min(round(prog["rub"]), LIMIT_RUB)
    cur_stars = min(round(prog["rub"] / RATE), LIMIT_STARS)
    text = f"📊 Собрано: {cur_stars}/{LIMIT_STARS} ⭐ ({cur_rub}/{LIMIT_RUB}₽)"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, callback_data="none")]])

# --- КОМАНДА /support (БЕЗ УПОМИНАНИЯ СКАМА) ---
# --- КОМАНДА /support (ВЫЗОВ КНОПОК) ---
@router.message(Command("support"))
async def cmd_support(message: Message):
    # Список сумм для кнопок
    amounts = [1, 5, 10, 25, 50, 100, 150, 200, 228, 300, 333, 444, 500, 666, 777, 999, 1000]
    
    keyboard = []
    row = []
    for amt in amounts:
        # callback_data будет содержать сумму, например "stars_50"
        row.append(InlineKeyboardButton(text=f"{amt} ⭐", callback_data=f"stars_{amt}"))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row: keyboard.append(row)

    await message.answer(
        "<b>🌟 Поддержка разработки</b>\n\n"
        "Выберите количество звезд для пожертвования. "
        "Окно оплаты можно будет открыть сразу после нажатия на один из вариантов:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
        parse_mode="HTML"
    )

# --- ОБРАБОТЧИК НАЖАТИЯ (ВЫСТАВЛЕНИЕ СЧЕТА) ---
@router.callback_query(F.data.startswith("stars_"))
async def process_stars_payment(callback: types.CallbackQuery):
    # Извлекаем число из callback_data
    amount = int(callback.data.split("_")[1])
    
    # Сразу предлагаем перевести n-звезд
    await callback.message.answer_invoice(
        title="Поддержка проекта",
        description=f"Добровольное пожертвование: {amount} звезд",
        prices=[LabeledPrice(label="XTR", amount=amount)],
        provider_token="", # ОСТАВЛЯЕМ ПУСТЫМ ДЛЯ ЗВЕЗД
        currency="XTR",
        payload=f"donate_{amount}" # Полезная нагрузка для обработки после оплаты
    )
    
    # Убираем состояние загрузки с кнопки
    await callback.answer()

# Обработчик нажатия на инлайн-кнопки со звездами
@router.callback_query(F.data.startswith("stars_"))
async def process_stars_callback(callback: CallbackQuery):
    amount = int(callback.data.split("_")[1])
    
    # Выставляем счет сразу при нажатии кнопки
    await callback.message.answer_invoice(
        title="Поддержка проекта",
        description=f"Добровольное пожертвование: {amount} звезд",
        prices=[LabeledPrice(label="XTR", amount=amount)],
        provider_token="", 
        currency="XTR",
        payload=f"donate_{amount}"
    )
    # Убираем "часики" на кнопке
    await callback.answer()

@router.message(Command("donate"))
async def start_donate(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="💎 Звезды")], [KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True, one_time_keyboard=True
    )
    await message.answer(
        "<b>🆘 Поддержка проекта</b>\n\n"
        "Звезды принимаются автоматически.", 
        reply_markup=kb, parse_mode="HTML"
    )

@router.message(F.text.in_(["💎 Звезды", "💳 Рубли"]))
async def ask_amount(message: Message, state: FSMContext):
    is_stars = "Звезды" in message.text
    await state.update_data(is_stars=is_stars)
    await state.set_state(DonateState.waiting_for_amount)
    await message.answer(
        f"Введите количество <b>{'звезд' if is_stars else 'рублей'}</b>:", 
        reply_markup=ReplyKeyboardRemove(), parse_mode="HTML"
    )

@router.message(DonateState.waiting_for_amount)
async def process_donation(message: Message, state: FSMContext):
    if not message.text.isdigit():
        return await message.reply("Напиши только число!")
    
    amount = int(message.text)
    data = await state.get_data()
    await state.clear()

    if data.get("is_stars"):
        # ВЫСТАВЛЯЕМ СЧЕТ В TG STARS
        await message.answer_invoice(
            title="Поддержка разраба",
            description=f"Донат на {amount} звезд",
            prices=[LabeledPrice(label="XTR", amount=amount)],
            provider_token="", # Для звезд пусто
            currency="XTR",
            payload=f"donate_{amount}"
        )
    else:
        # РУЧНОЙ ВВОД РУБЛЕЙ
        total = add_to_progress(amount)
        await message.answer(
            f"✅ Прогресс +{amount}₽.\nКарта: <code>0000 0000 0000 0000</code>", # Впиши свою
            reply_markup=get_status_kb(), parse_mode="HTML"
        )
        # Уведомление в ЛС
        await message.bot.send_message(MY_ID, f"💰 <b>Обещание доната!</b>\nОт: {message.from_user.full_name}\nСумма: {amount}₽")

# Подтверждение готовности принять оплату
@router.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

# Обработка успешного платежа
@router.message(F.successful_payment)
async def success_payment_handler(message: Message):
    amount = message.successful_payment.total_amount
    total_rub = add_to_progress(amount * RATE)
    
    await message.answer(
        f"💎 <b>Оплата прошла!</b>\nСпасибо! Счётчик обновлен на {amount} ⭐", 
        reply_markup=get_status_kb(), parse_mode="HTML"
    )

    # Уведомление тебе в ЛС
    try:
        await message.bot.send_message(
            MY_ID,
            f"✨ <b>ПРИШЛИ ЗВЕЗДЫ!</b>\n"
            f"От: {message.from_user.full_name} (@{message.from_user.username})\n"
            f"Количество: <b>{amount} XTR</b>\n"
            f"Всего собрано: {round(total_rub)}₽",
            parse_mode="HTML"
        )
    except: pass

@router.message(F.text == "❌ Отмена")
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    # Добавляем удаление клавиатуры
    await message.answer( 
        reply_markup=ReplyKeyboardRemove()
    )

# --- КОМАНДА /balance (РЕАЛЬНЫЙ БАЛАНС ИЗ API) ---
@router.message(Command("balance"))
async def cmd_balance(message: Message, bot: Bot):
    # Проверяем, что команду пишет админ (ты)
    if message.from_user.id != MY_ID:
        return await message.answer("Эту команду может использовать только администратор.")

    try:
        # Получаем историю транзакций (лимит 1, чтобы просто увидеть общую инфу)
        # Этот метод возвращает объект StarTransactions
        transactions = await bot.get_star_transactions()
        
        # В объекте StarTransactions нет прямого поля "balance", 
        # но Telegram API позволяет увидеть доход через BotFather или 
        # суммировать входящие транзакции.
        
        # Для отображения через API мы можем вывести последние операции:
        if not transactions.transactions:
            await message.answer("<b>Баланс: 0 ⭐</b>\nТранзакций пока не было.", parse_mode="HTML")
            return

        # В объекте транзакций мы видим общее количество, но баланс 
        # лучше смотреть в BotFather. Через API можно вывести историю:
        report = "<b>💰 История последних зачислений:</b>\n\n"
        total_in_history = 0
        
        for tx in transactions.transactions[:10]: # Показываем последние 10
            status = "✅" if tx.amount > 0 else "❌"
            report += f"{status} <code>{tx.amount}</code> ⭐ | ID: <code>{tx.id}</code>\n"
            total_in_history += tx.amount

        report += f"\n<i>Всего в истории (из последних): {total_in_history} ⭐</i>\n"
        report += "\nℹ️ <i>Точный доступный для вывода баланс отображается только в @BotFather > Payments.</i>"
        
        await message.answer(report, parse_mode="HTML")

    except Exception as e:
        await message.answer(f"Ошибка при получении данных: {e}")