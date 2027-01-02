"""Настройка чата при добавлении бота в группу."""

import logging

from aiogram import Router
from aiogram.enums import ChatMemberStatus
from aiogram.filters import JOIN_TRANSITION, ChatMemberUpdatedFilter
from aiogram.types import ChatMemberUpdated

from utils.permissions import seed_chat_commands

logger = logging.getLogger(__name__)
router = Router()

GROUP_TYPES = {"group", "supergroup"}
JOINED_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR}


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION)
)
async def on_bot_added(event: ChatMemberUpdated) -> None:
    """Создаёт права команд для нового чата с дефолтами из реестра."""
    if event.chat.type not in GROUP_TYPES:
        return
    if event.new_chat_member.status not in JOINED_STATUSES:
        return

    added = seed_chat_commands(event.chat.id)
    logger.info(
        "Чат %s: добавлено строк прав команд: %s", event.chat.id, added
    )
