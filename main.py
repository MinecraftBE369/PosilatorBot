from config import BOT_TOKEN, GEMINI_KEY, ALLOWED_CHAT_ID
from aiogram.client.session.aiohttp import AiohttpSession # Добавили импорт для работы с прокси
from data.database import init_db
import asyncio
import logging
import os
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from commands import router as commands_router
from utils import router as utils_router
from utils.gemini import setup_gemini
from donate.donate import router as dalb_rout

PROXY_URL = "http://127.0.0.1:10809"

# Устанавливаем прокси на уровне всей системы для этого скрипта
os.environ["HTTP_PROXY"] = PROXY_URL
os.environ["HTTPS_PROXY"] = PROXY_URL

# Создаем сессию с прокси
session = AiohttpSession(proxy=PROXY_URL)
bot = Bot(token=BOT_TOKEN, session=session)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Применяем фильтр: только сообщения из разрешённого чата
commands_router.message.filter(lambda message: message.chat.id == ALLOWED_CHAT_ID)
utils_router.message.filter(lambda message: message.chat.id == ALLOWED_CHAT_ID)

# Регистрируем роутеры
dp.include_router(dalb_rout)
dp.include_router(commands_router)
dp.include_router(utils_router)

setup_gemini(GEMINI_KEY)

async def main():
    init_db()
    # Сбрасываем вебхук и удаляем все накопившиеся сообщения/апдейты за время офлайна
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Бот остановлен.")