import asyncio
import time
import re
import random
from aiogram import F, Router
from aiogram.types import Message, ReplyParameters
from config import PHRASES_HARD, PHRASES_LITE, PHRASES_ULTRA_HARD
from data.database import Session, Member, ChatMember
from sqlalchemy.sql import func
from functions import is_protected


router = Router()

# Словарь для хранения истории бросков {user_id: [timestamp1, timestamp2, ...]}
user_cooldowns = {}
# Словарь соответствия команд и нужных эмодзи
DICE_MAP = {
    "кубик": "🎲", "кости": "🎲", "кость": "🎲",
    "дартс": "🎯",
    "баскетбол": "🏀",
    "футбол": "⚽",
    "боулинг": "🎳",
    "слоты": "🎰"
}

@router.message(F.text.lower() == "биляки")
async def send_gif_beliki(message: Message):
    video = "CgACAgIAAyEFAASDJ54NAAEBTU5pjd5IK4ejCpGKGw8kDC_oW2rmVAACMH4AAr06aUvL3XA2efC0nzoE"
    await message.reply_animation(animation=video)
    
@router.message(F.text.lower() == "посрать")
async def shit_plus_gif(message: Message):
    user = message.from_user
    gif = "CgACAgQAAyEFAASDJ54NAAEBaJVpus7XJyIz7n8IEEBWM1jGkBMu_wACNAMAAgE8BFOPqHBW3YJNtToE"
    await message.reply(f"@{user.username} посрал... ") # обновить под систему ников
    await message.reply_animation(animation=gif)

@router.message(F.text.lower().in_(["понятия", "научить разговаривать по понятиям", "научись разговаривать", "научить разговаривать", "разговаривай нормально", "говори по понятиям"]))
async def concepts(message: Message):
    if not message.reply_to_message:
        await message.reply(
        "Чат по понятиям 👊\n\n"
        "Короче, слушай сюда. Тут главный — Энти, он пахан чата и создатель. Авторитет №1 👑"
        "Главная легенда тут — Вилка, уважуха ей.\n\n"
        "Всех легенд глянь по команде Легенды чата. Ещё там есть Собачья Огонья, тоже свой в доску чел 😉\n\n"
        "Важное правило на слово «почему»:\n"
        "Ловишь в сообщении слово «почему» — можно в ответ три стикера кинуть:\n\n"
        " 1. «Потому что с Новым годом, нахуй» 🎄\n"
        " 2. «Потому что с Хэллоуином, нахуй» 🎃\n"
        " 3. «Потому что со вторым Мастоса, нахуй»\n"
        " 4. «Потому» 🐄"
        "А так же, если ловишь слово «куда» в сообщении - можно кинуть стикер:\n\n"
        "  Нахуй!"
        "Общаемся по-братски:\n\n"
        " - Тема: Говорим обо всём, не напрягаемся 💬\n\n"
        " - Понятия (правила): Читаем по команде Правила, чтобы не встать на косяк.\n\n"
        " - Кто бота сделал: За движ отвечает @Saury369, наш технарь 🤖\n\n"
        " - Еще одини наши технари: @ReuDed и @V1ultrakillV1\n\n"
        " - Команды: Базовая команда — !phelp, там всё разжёвано, что и как работает.\n\n"
        "Жизненный лайфхак:\n"
        "Если кидаешь спойлер — прячь его под скрытый текст, а то за такое тут могут и по шапке настучать! 🔇 Уважай пацанов/девчонок.\n",
        # " <tg-spoiler>P.S забирай все стикеры по команде «стикеры»</tg-spoiler>",
        parse_mode="HTML",
    )
    else:
        await message.reply_to_message.reply(
            "Чат по понятиям 👊\n\n"
            "Короче, слушай сюда. Тут главный — Энти, он пахан чата и создатель. Авторитет №1 👑"
            "Главная легенда тут — Вилка, уважуха ей.\n\n"
            "Всех легенд глянь по команде Легенды чата. Ещё там есть Собачья Огонья, тоже свой в доску чел 😉\n\n"
            "Важное правило на слово «почему»:\n"
            "Ловишь в сообщении слово «почему» — можно в ответ три стикера кинуть:\n\n"
            " 1. «Потому что с Новым годом, нахуй» 🎄\n"
            " 2. «Потому что с Хэллоуином, нахуй» 🎃\n"
            " 3. «Потому что со вторым Мастоса, нахуй»\n"
            " 4. «Потому» 🐄"
            "А так же, если ловишь слово «куда» в сообщении - можно кинуть стикер:\n\n"
            "  Нахуй!"
            "Общаемся по-братски:\n\n"
            " - Тема: Говорим обо всём, не напрягаемся 💬\n\n"
            " - Понятия (правила): Читаем по команде Правила, чтобы не встать на косяк.\n\n"
            " - Кто бота сделал: За движ отвечает @Saury369, наш технарь 🤖\n\n"
            " - Еще один наш технари: @ReuDed и @V1ultrakillV1\n\n"
            " - Команды: Базовая команда — !phelp, там всё разжёвано, что и как работает.\n\n"
            "Жизненный лайфхак:\n"
            "Если кидаешь спойлер — прячь его под скрытый текст, а то за такое тут могут и по шапке настучать! 🔇 Уважай пацанов/девчонок.\n",
            # " <tg-spoiler>P.S забирай все стикеры по команде «стикеры»</tg-spoiler>",
            parse_mode="HTML",
        )

@router.message(F.text.lower().startswith("послать")) # обновить под систему ников
async def poslat(message: Message):
    with Session() as session:
        # 1. Получаем режим (строго по ID чата, без всяких contains!)
        chat_setup = session.query(ChatMember).filter(
            ChatMember.chat_id == message.chat.id
        ).first()
        
        current_mode = chat_setup.tone_mode if (chat_setup and chat_setup.tone_mode) else "lite"

        # 2. Определяем цель
        parts = message.text.split(maxsplit=1)
        target_name = None

        if len(parts) > 1:
            target_name = parts[1]
        elif message.reply_to_message:
            t_user = message.reply_to_message.from_user
            target_name = f"@{t_user.username}" if t_user.username else t_user.first_name
        else:
            # Рандом из участников чата
            random_row = session.query(ChatMember).filter(
                ChatMember.chat_id == message.chat.id
            ).order_by(func.random()).first()
            
            if random_row:
                u_info = session.query(Member).filter_by(user_id=random_row.user_id).first()
                if u_info:
                    target_name = f"@{u_info.username}" if u_info.username else u_info.first_name

        if not target_name: return

        # 3. Выбор фразы
        modes_map = {"lite": PHRASES_LITE, "hard": PHRASES_HARD, "ultra_hard": PHRASES_ULTRA_HARD}
        phrases = modes_map.get(current_mode, PHRASES_LITE)
        phrase_template = random.choice(phrases)

        final_text = phrase_template.replace("{username}", target_name) if "{username}" in phrase_template else f"{target_name}, {phrase_template}"

        await message.answer(final_text)

@router.message(F.text.regexp(r'(?iu).*\bкуда\b.*'))
async def kuda_handler(message: Message):
    sticker_id = "CAACAgIAAyEFAASDJ54NAAEBggZp36zVC1K1mwRLGdtco18dpMI5NwACDJIAAlrkkEsTEi8tCbg2wjsE"
    
    # Находим, как именно юзер написал слово (регистр)
    match = re.search(r'\bкуда\b', message.text, re.IGNORECASE | re.UNICODE)
    user_quote = match.group(0) if match else "куда"
    
    await message.answer_sticker(
        sticker=sticker_id,
        reply_parameters=ReplyParameters(
            message_id=message.message_id,
            quote=user_quote  # Цитируем в том же регистре, что и у юзера
        )
    )

# Фильтр проверяет, что первое слово сообщения есть в нашем словаре
@router.message(lambda msg: msg.text and msg.text.split()[0].lower() in DICE_MAP)
async def generic_dice_handler(message: Message):
    user_id = message.from_user.id
    current_time = time.time()
    
    # 1. Разбираем команду и количество (например, "дартс 3")
    parts = message.text.split()
    command = parts[0].lower()
    emoji = DICE_MAP[command] # Получаем нужный эмодзи
    
    count = 1  # По умолчанию 1
    if len(parts) > 1 and parts[1].isdigit():
        count = int(parts[1])
    
    # Ограничение на количество за один раз
    if count > 5:
        return await message.reply("Э, полегче! Максимум 5 бросков за раз.")
    if count < 1:
        count = 1

    # 2. Проверка лимита (5 в час)
    if user_id not in user_cooldowns:
        user_cooldowns[user_id] = []
    
    # Оставляем только те метки, которые были в течение последнего часа
    user_cooldowns[user_id] = [t for t in user_cooldowns[user_id] if current_time - t < 3600]
    
    if len(user_cooldowns[user_id]) + count > 5:
        remaining = 5 - len(user_cooldowns[user_id])
        return await message.reply(
            f"Тормози! У тебя лимит 5 круток в час. \n"
            f"Осталось доступно: {remaining}"
        )

    # 3. Бросаем кубики/мячи
    for _ in range(count):
        # Используем reply_dice, чтобы бот отвечал на сообщение пользователя
        await message.reply_dice(emoji=emoji)
        user_cooldowns[user_id].append(time.time()) # Записываем каждый бросок

@router.message(F.text.lower() == "помыть посуду")
async def cmd_posuda(message: Message):
    msg = await message.reply(f"@{message.from_user.username} моет посуду 🧼")
    await asyncio.sleep(1)
    await msg.edit_text(f"@{message.from_user.username} моет посуду.. 🧼")
    await asyncio.sleep(1)
    await msg.edit_text(f"@{message.from_user.username} моет посуду... 🧼")
    await asyncio.sleep(1)
    await msg.edit_text(f"@{message.from_user.username} помыл посуду! 🎉")

@router.message(F.text.lower() == "повеситься")
async def cmd_povsitsa(message: Message):
    username = message.from_user.username
    if is_protected(message):
        await message.reply("Тиха блять, рано тебе еще вешаться!")
    else:
        msg = await message.reply(f"@{username}, Ну ты сам выбрал(а) такой путь...")
        await asyncio.sleep(1.5)
        await msg.edit_text("*сходил на кухню и взял стул* Держи стул, ща принесу остальное...")
        await asyncio.sleep(2)
        await msg.edit_text("*сходил в ванну и взял мыло, по пути зашел вкладовку и взял веревку* Держи остальное сам организуешь, но прежде чем это делать, всё же хорошо подмай")
        await asyncio.sleep(2)
        await msg.edit_text("В мыслях: «не ну а хули терять, я никому не нужен(а)..» *все приготовил(а), надел(а) петлю и повесился(лась)*")
        await asyncio.sleep(2)
        await msg.edit_text("Ну вот и все..")
        await asyncio.sleep(1.5)
        await msg.edit_text("Не плохая история вышла...")
        await asyncio.sleep(2.5)
        await msg.edit_text(f"@{username} Повесился(лась) ну и.. умер(ла)..")

@router.message(F.text.lower() == "застрелиться")
async def cmd_zastrel(message: Message):
    username = message.from_user.username
    if is_protected(message):
        await message.reply(f"@{username} рано тебе еще..")
    else:
        msg = await message.reply(f"@{username} застрелился.. 🔫")
        await asyncio.sleep(2)
        await msg.edit_text(f"мдааа, пиздец... @{username} застрелился.. Ну, помянем, хули..")

@router.message(F.text.lower() == "сгореть")
async def cmd_sgoret(message: Message):
    username = message.from_user.username
    if is_protected(message):
        await message.reply(f"@{username} рано тебе еще..")
    else:
        await message.reply(f"@{username} сжёг себя до тла.. 🔥")

@router.message(F.text.lower() == "докснуть")
async def cmd_docx(message: Message):
    if message.reply_to_message and message.reply_to_message.from_user:
        username = message.reply_to_message.from_user.username
        if username is None:
            username = ""

        await message.reply(
            f"Твой user_id: {message.reply_to_message.from_user.id}\n"
            f"Твой username: @{username}\n"
            f"Твой ник: {message.reply_to_message.from_user.first_name}\n\n"
            "Твои ФИО: сам знаешь\n"
            "ФИО твоей Мамы: сам знаешь\n"
            "ФИО твоего Папы: сам знаешь\n"
        )
    else:
        await message.reply("[ERROR] Ответь на чьё нибудь сообщение")

@router.message(F.text.lower() == "отравиться")
async def cdm_otrava(message: Message):
    if is_protected(message):
        await message.reply(f"@{message.from_user.username} не стоит.. Рано еще")
    else:
        msg = await message.reply(f"@{message.from_user.username} взял(а) отраву и выпил(а)..")
        await asyncio.sleep(2)
        await msg.edit_text(f"2 секунды... Раздался грохот.. @{message.from_user.username} отравил(а) себя..")

@router.message(F.text.lower() == "вскрыться")
async def cmd_vskritie(message: Message):
    if is_protected(message):
        await message.reply(f"@{message.from_user.username} рано тебе еще..")
    else:
        msg = await message.reply(f"@{message.from_user.username} достал(а) нож, приложил(а) к руке..")
        await asyncio.sleep(2)
        await msg.edit_text(f"@{message.from_user.username} 2 секунды собрался(лась) с мыслями..")
        await asyncio.sleep(2)
        await msg.edit_text(f"Еще 2 секунды и @{message.from_user.username} вскрылся(лась).. 🩸🔪")

@router.message(F.text.lower() == "накуриться")
async def cmd_nakuritsa(message: Message):
    if is_protected(message):
        await message.reply("Рано тебе еще накуриваться до смерти..")
    else:
        await message.reply(f"@{message.from_user.username} взял(а) пачку сигарет и начал(а) курить..")
        await message.answer_animation(animation="CgACAgIAAyEFAAMBBP-ZRwACGtVqcfTc0XYGEdUILNx464mBgcihhQACfGgAApkNMEq_DFlfloovtz0E")
        await asyncio.sleep(2)
        await message.reply(f"Спустя 20 минут @{message.from_user.username} выкрил всю пачку и спустя время упал на пол и умер...")

@router.message(F.dice.emoji == "🎰")
async def check_slots(message: Message):
    # Значение 64 означает, что выпало 777
    if message.dice.value != 64:
        if message.from_user.id == "5097709263":
            await message.reply("Запретили оскать владельца :с")
        else:
            await message.reply("ММ... Крутой")
    else:
        await message.reply("Увы, это джекпот 777")

@router.message(F.text.lower() == "продать на органы")
async def cmd_sell(message: Message):
    # Проверяем, что это ответ на сообщение человека
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply("Нужно ответить на сообщение того, кого хочешь продать!")

    seller = message.from_user
    target = message.reply_to_message.from_user

    # Защищаем ТОЛЬКО того, на чье сообщение ответили (жертву)
    if is_protected(message):
        return await message.reply("Этого пользователя нельзя продать, он под защитой!")

    # Формируем красивые имена
    seller_name = f"@{seller.username}" if seller.username else seller.first_name
    target_name = f"@{target.username}" if target.username else target.first_name

    await message.reply(f"{seller_name} продал на органы {target_name}..")