from config import BOT_TOKEN, GEMINI_KEY, ALLOWED_CHAT_ID, STRICT_CHAT_MODE_M
from aiogram.client.session.aiohttp import AiohttpSession
from data.database import init_db
import asyncio
import logging
import os
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from cmd import router as commands_router

from cmd.ai.core import setup_gemini

# настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)

PROXY_URL = "http://127.0.0.1:10809"

# Устанавливаем прокси на уровне всей системы для этого скрипта
os.environ["HTTP_PROXY"] = PROXY_URL
os.environ["HTTPS_PROXY"] = PROXY_URL

# Создаем сессию с прокси
session = AiohttpSession(proxy=PROXY_URL)
bot = Bot(token=BOT_TOKEN, session=session)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# === ФИЛЬТРАЦИЯ ЧАТОВ ===
if STRICT_CHAT_MODE_M:
    commands_router.message.filter(lambda message: message.chat.id == ALLOWED_CHAT_ID)
    logger.info(f"Строгий режим включен в main.py; Бот слушает только чат: {ALLOWED_CHAT_ID}")
else:
    logger.warning("Строгий режим ОТКЛЮЧЕН в main.py; Бот будет слушать сообщения во всех чатах!")

# Регистрируем роутеры
dp.include_router(commands_router)

setup_gemini(GEMINI_KEY)

async def main():
    init_db()
    # Сбрасываем вебхук и удаляем все накопившиеся сообщения/апдейты за время офлайна
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Бот остановлен.")