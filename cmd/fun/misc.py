from aiogram import F, Router
from aiogram.types import Message
from utils.user_utils import get_user_mention

router = Router()

@router.message(F.text.lower() == "биляки")
async def send_gif_beliki(message: Message):
    await message.reply_animation(animation="CgACAgIAAyEFAASDJ54NAAEBTU5pjd5IK4ejCpGKGw8kDC_oW2rmVAACMH4AAr06aUvL3XA2efC0nzoE")

@router.message(F.text.lower().in_(["понятия", "научить разговаривать по понятиям", "научись разговаривать", "научить разговаривать", "разговаривай нормально", "говори по понятиям"]))
async def concepts(message: Message):
    text = (
        "Чат по понятиям 👊\n\n"
        "Короче, слушай сюда. Тут главный — Энти, он пахан чата и создатель. Авторитет №1 👑\n"
        "Главная легенда тут — Вилка, уважуха ей.\n\n"
        "Всех легенд глянь по команде Легенды чата. Ещё там есть Собачья Огонья, тоже свой в доску чел 😉\n\n"
        "Важное правило на слово «почему»:\n"
        "Ловишь в сообщении слово «почему» — можно в ответ три стикера кинуть:\n\n"
        " 1. «Потому что с Новым годом, нахуй» 🎄\n"
        " 2. «Потому что с Хэллоуином, нахуй» 🎃\n"
        " 3. «Потому что со вторым Мастоса, нахуй»\n"
        " 4. «Потому» 🐄\n"
        "А так же, если ловишь слово «куда» в сообщении - можно кинуть стикер:\n\n"
        "  Нахуй!\n"
        "Общаемся по-братски:\n\n"
        " - Тема: Говорим обо всём, не напрягаемся 💬\n\n"
        " - Понятия (правила): Читаем по команде Правила, чтобы не встать на косяк.\n\n"
        " - Кто бота сделал: За движ отвечает @Saury369, наш технарь 🤖\n\n"
        " - Ещё одни наши технари: @ReuDed и @V1ultrakillV1\n\n"
        " - Команды: Базовая команда — !phelp, там всё разжёвано, что и как работает.\n\n"
        "Жизненный лайфхак:\n"
        "Если кидаешь спойлер — прячь его под скрытый текст, а то за такое тут могут и по шапке настучать! 🔇 Уважай пацанов/девчонок.\n"
    )
    
    if not message.reply_to_message:
        await message.reply(text, parse_mode="HTML")
    else:
        await message.reply_to_message.reply(text, parse_mode="HTML")