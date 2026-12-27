import logging
from aiogram import Router, F
from aiogram.types import Message, ChatMemberUpdated
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION, LEAVE_TRANSITION, Command

from config import STRICT_CHAT_MODE_U, ALLOWED_CHAT_ID
from utils.user_db import (
    is_system_user,
    get_or_create_member,
    get_or_create_chat_member,
    increment_msg_count,
    update_chat_member_status,
)

logger = logging.getLogger(__name__)
router = Router()

# === ФИЛЬТРАЦИЯ ЧАТОВ ===
if STRICT_CHAT_MODE_U:
    logger.info(f"Строгий режим включен в user.py; Бот создаёт профили пользователей только из этого чата: {ALLOWED_CHAT_ID}")
else:
    logger.warning("Строгий режим ОТКЛЮЧЕН в user.py; Бот будет создаёт профили пользователей из всех чатов!")

# === ОБРАБОТЧИК ВХОДА И ВЫХОДА ИЗ ГРУППЫ ===
@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=[JOIN_TRANSITION, LEAVE_TRANSITION]))
async def track_member_status(event: ChatMemberUpdated):
    # === ПРОВЕРКА СТРОГОГО РЕЖИМА ===
    if STRICT_CHAT_MODE_U and event.chat.id != ALLOWED_CHAT_ID:
        return

    user = event.new_chat_member.user

    if user.is_bot or is_system_user(user.id):
        return

    is_joined = event.new_chat_member.status in ["member", "administrator", "creator"]

    if is_joined:
        get_or_create_member(user.id, user.first_name, user.username)

    get_or_create_chat_member(user.id, event.chat.id)
    update_chat_member_status(user.id, event.chat.id, is_joined)
    
    action = "зашел в чат" if is_joined else "вышел из чата"
    logger.info(f"Пользователь {user.first_name} (ID: {user.id}) {action}")


# === ОБРАБОТЧИК СООБЩЕНИЙ (СЧЕТЧИК) ===

@router.message()
async def track_info(message: Message):
    # === ПРОВЕРКА СТРОГОГО РЕЖИМА ===
    if STRICT_CHAT_MODE_U and message.chat.id != ALLOWED_CHAT_ID:
        return

    if (not message.from_user 
            or message.from_user.is_bot 
            or is_system_user(message.from_user.id) 
            or message.is_automatic_forward):
        return

    if message.reply_to_message and message.reply_to_message.sender_chat:
        return

    get_or_create_member(message.from_user.id, message.from_user.first_name, message.from_user.username)
    increment_msg_count(message.from_user.id, message.chat.id)


# === РУЧНОЕ ДОБАВЛЕНИЕ УЧАСТНИКА ЧЕРЕЗ REPLY ===

@router.message(Command("add_user"), F.reply_to_message.is_set())
async def cmd_add_user(message: Message):
    # === ПРОВЕРКА СТРОГОГО РЕЖИМА ===
    if STRICT_CHAT_MODE_U and message.chat.id != ALLOWED_CHAT_ID:
        return

    target = message.reply_to_message.from_user

    if not target or target.is_bot or is_system_user(target.id):
        return await message.reply("Нельзя добавить бота или системный аккаунт")

    member = get_or_create_member(target.id, target.first_name, target.username)
    if not member:
        return await message.reply("Ошибка при создании профиля")

    chat_member = get_or_create_chat_member(target.id, message.chat.id)
    if not chat_member:
        return await message.reply("Ошибка при добавлении в чат")

    username = f"@{target.username}" if target.username else "без username"
    await message.reply(
        f"Добавлен: {target.first_name} ({username})\nID: `{target.id}`",
        parse_mode="Markdown",
    )