import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from cmd import router as commands_router
from cmd.ai.core import setup_gemini
from cmd.user import router as user_router
from config import (
    ALLOWED_CHAT_ID,
    BOT_TOKEN,
    GEMINI_KEY,
    STRICT_CHAT_MODE_M,
    STRICT_CHAT_MODE_U,
)
from data.database import init_db

PROXY_URL = "http://127.0.0.1:10809"

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    """Настраивает формат и уровень логирования."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def setup_proxy() -> None:
    """Задаёт прокси для всех HTTP-запросов этого процесса."""
    os.environ["HTTP_PROXY"] = PROXY_URL
    os.environ["HTTPS_PROXY"] = PROXY_URL


def create_bot() -> Bot:
    """Создаёт бота с прокси и настройками по умолчанию."""
    default_properties = DefaultBotProperties(
        parse_mode=ParseMode.HTML,
        link_preview_is_disabled=True,
    )
    session = AiohttpSession(proxy=PROXY_URL)

    return Bot(token=BOT_TOKEN, session=session, default=default_properties)


def apply_chat_filters() -> None:
    """Ограничивает роутеры одним чатом, если включён строгий режим."""
    if STRICT_CHAT_MODE_M:
        commands_router.message.filter(F.chat.id == ALLOWED_CHAT_ID)
        logger.warning(
            "Строгий режим включен. Бот слушает только чат: %s",
            ALLOWED_CHAT_ID,
        )
    else:
        logger.warning(
            "Строгий режим отключен. Бот слушает сообщения во всех чатах!"
        )

    if STRICT_CHAT_MODE_U:
        user_router.message.filter(F.chat.id == ALLOWED_CHAT_ID)
        user_router.chat_member.filter(F.chat.id == ALLOWED_CHAT_ID)
        logger.warning(
            "Строгий режим включен. Профили создаются только из чата: %s",
            ALLOWED_CHAT_ID,
        )
    else:
        logger.warning(
            "Строгий режим отключен. Профили создаются из всех чатов!"
        )


def create_dispatcher() -> Dispatcher:
    """Создаёт диспетчер, настраивает фильтры и подключает роутеры."""
    apply_chat_filters()

    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(commands_router)

    return dp


async def main() -> None:
    """Инициализирует сервисы и запускает polling."""
    setup_proxy()
    setup_gemini(GEMINI_KEY)
    init_db()

    bot = create_bot()
    dispatcher = create_dispatcher()

    # Удаляем вебхук и апдейты, накопившиеся, пока бот был офлайн
    await bot.delete_webhook(drop_pending_updates=True)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    setup_logging()

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен.")