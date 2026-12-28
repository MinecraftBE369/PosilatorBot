import logging

from aiogram import F, Router
from aiogram.filters import JOIN_TRANSITION, LEAVE_TRANSITION, ChatMemberUpdatedFilter, Command
from aiogram.types import ChatMemberUpdated, Message

from utils.user_db import (
    get_or_create_chat_member,
    get_or_create_member,
    increment_msg_count,
    is_system_user,
    update_chat_member_status,
)

logger = logging.getLogger(__name__)
router = Router()


# === ОБРАБОТЧИК ВХОДА И ВЫХОДА ИЗ ГРУППЫ ===
@router.chat_member(
    ChatMemberUpdatedFilter(member_status_changed=[JOIN_TRANSITION, LEAVE_TRANSITION])
)
async def track_member_status(event: ChatMemberUpdated) -> None:
    user = event.new_chat_member.user

    if user.is_bot or is_system_user(user.id):
        return

    is_joined = event.new_chat_member.status in ("member", "administrator", "creator")

    if is_joined:
        get_or_create_member(user.id, user.first_name, user.username)

    get_or_create_chat_member(user.id, event.chat.id)
    update_chat_member_status(user.id, event.chat.id, is_joined)

    action = "зашел в чат" if is_joined else "вышел из чата"
    logger.info("Пользователь %s (ID: %s) %s", user.first_name, user.id, action)


# === ОБРАБОТЧИК СООБЩЕНИЙ (СЧЕТЧИК) ===
@router.message()
async def track_info(message: Message) -> None:
    user = message.from_user

    if (
        not user
        or user.is_bot
        or is_system_user(user.id)
        or message.is_automatic_forward
    ):
        return

    if message.reply_to_message and message.reply_to_message.sender_chat:
        return

    get_or_create_member(user.id, user.first_name, user.username)
    increment_msg_count(user.id, message.chat.id)


# === РУЧНОЕ ДОБАВЛЕНИЕ УЧАСТНИКА ЧЕРЕЗ REPLY ===
@router.message(Command("add_user"), F.reply_to_message.is_set())
async def cmd_add_user(message: Message) -> None:
    target = message.reply_to_message.from_user

    if not target or target.is_bot or is_system_user(target.id):
        await message.reply("Нельзя добавить бота или системный аккаунт")
        return

    member = get_or_create_member(target.id, target.first_name, target.username)
    if not member:
        await message.reply("Ошибка при создании профиля")
        return

    chat_member = get_or_create_chat_member(target.id, message.chat.id)
    if not chat_member:
        await message.reply("Ошибка при добавлении в чат")
        return

    username = f"@{target.username}" if target.username else "без username"
    await message.reply(
        f"Добавлен: {target.first_name} ({username})\nID: `{target.id}`",
        parse_mode="Markdown",
    )