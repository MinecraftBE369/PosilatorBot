"""Права команд по чатам и владелец чата.

Владелец чата (статус creator) обходит все ограничения и считается
с OWNER_STARS звёздами. Владельцы из config.py больше не используются.
"""

from __future__ import annotations

import logging
import time

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message
from sqlalchemy.orm import Session as DBSession

from config_commands import COMMANDS, COMMANDS_BY_NAME, CommandDef
from data.database import ChatCommand, ChatMember, Session

logger = logging.getLogger(__name__)

OWNER_STARS = 5
OWNER_CACHE_TTL = 600  # секунд; владельца чата можно сменить, кэш короткий

# chat_id -> (момент получения, user_id владельца или None)
_owner_cache: dict[int, tuple[float, int | None]] = {}


async def get_chat_owner_id(bot: Bot, chat_id: int) -> int | None:
    """Возвращает user_id создателя группы или None (например, в ЛС)."""
    now = time.monotonic()
    cached = _owner_cache.get(chat_id)
    if cached and now - cached[0] < OWNER_CACHE_TTL:
        return cached[1]

    try:
        admins = await bot.get_chat_administrators(chat_id)
    except TelegramAPIError as exc:
        logger.warning("Не удалось получить админов чата %s: %s", chat_id, exc)
        return None

    owner_id = next(
        (
            admin.user.id
            for admin in admins
            if admin.status == ChatMemberStatus.CREATOR
        ),
        None,
    )
    _owner_cache[chat_id] = (now, owner_id)
    return owner_id


def get_stars(session: DBSession, chat_id: int, user_id: int) -> int:
    """Звёзды участника в конкретном чате. 0, если записи нет."""
    row = (
        session.query(ChatMember)
        .filter_by(chat_id=chat_id, user_id=user_id)
        .first()
    )
    return row.stars if row else 0


async def get_effective_stars(
    session: DBSession,
    bot: Bot,
    chat_id: int,
    user_id: int,
) -> int:
    """Звёзды с учётом владельца чата (он всегда OWNER_STARS)."""
    owner_id = await get_chat_owner_id(bot, chat_id)
    if user_id == owner_id:
        return OWNER_STARS
    return get_stars(session, chat_id, user_id)


def get_command_access(
    session: DBSession,
    chat_id: int,
    command: CommandDef,
) -> tuple[int, bool]:
    """Возвращает (min_stars, enabled) команды для чата.

    Если строки в chat_commands нет, берётся дефолт из реестра.
    """
    row = (
        session.query(ChatCommand)
        .filter_by(chat_id=chat_id, command_id=command.id)
        .first()
    )
    if row:
        return row.min_stars, row.enabled
    return command.default_min_stars, True


async def has_access(message: Message, command_name: str) -> bool:
    """Проверяет, может ли отправитель выполнить команду в этом чате."""
    command = COMMANDS_BY_NAME[command_name]
    chat_id = message.chat.id
    user_id = message.from_user.id

    owner_id = await get_chat_owner_id(message.bot, chat_id)
    if user_id == owner_id:
        return True

    with Session() as session:
        min_stars, enabled = get_command_access(session, chat_id, command)
        if not enabled:
            return False
        stars = get_stars(session, chat_id, user_id)

    return stars >= min_stars


async def ensure_access(message: Message, command_name: str) -> bool:
    """Как has_access, но при отказе отвечает «Нет доступа»."""
    if await has_access(message, command_name):
        return True
    await message.reply("Нет доступа")
    return False


def seed_chat_commands(chat_id: int) -> int:
    """Создаёт строки прав для всех команд реестра в чате.

    Существующие строки не трогает. Возвращает число добавленных строк.
    """
    added = 0
    with Session() as session:
        existing = {
            row.command_id
            for row in session.query(ChatCommand.command_id)
            .filter_by(chat_id=chat_id)
            .all()
        }
        for command in COMMANDS:
            if command.id in existing:
                continue
            session.add(
                ChatCommand(
                    chat_id=chat_id,
                    command_id=command.id,
                    min_stars=command.default_min_stars,
                    enabled=True,
                )
            )
            added += 1
        session.commit()
    return added
