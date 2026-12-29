import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import (
    JOIN_TRANSITION,
    LEAVE_TRANSITION,
    ChatMemberUpdatedFilter,
    Command,
    CommandObject,
)
from aiogram.types import ChatMemberUpdated, Message
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from data.database import ChatMember, Member, get_session
from utils.user_db import (
    get_or_create_chat_member,
    get_or_create_member,
    increment_msg_count,
    is_system_user,
    update_chat_member_status,
)

logger = logging.getLogger(__name__)
router = Router()

UPDATE_INTERVAL = 8 * 60 * 60  # 8 часов, в секундах
REQUEST_PAUSE = 0.1  # пауза между запросами к Telegram, чтобы не упереться в лимиты
INACTIVE_STATUSES = {ChatMemberStatus.LEFT, ChatMemberStatus.KICKED}
LAST_RUN_FILE = Path(__file__).resolve().parent.parent / "members_update.json"

_scheduler: AsyncIOScheduler | None = None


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


# === РУЧНОЕ ДОБАВЛЕНИЕ УЧАСТНИКА ЧЕРЕЗ REPLY ===
# Команды стоят выше track_info: он ловит все сообщения и останавливает цепочку.
@router.message(Command("add_user", prefix=";"), F.reply_to_message)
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
    await message.reply(f"Добавлен: {target.first_name} ({username})\nID: <code>{target.id}</code>")


# === РУЧНОЕ ОБНОВЛЕНИЕ УЧАСТНИКОВ ===
@router.message(Command("update_members", prefix=";"))
async def cmd_update_members(
    message: Message,
    bot: Bot,
    command: CommandObject,
) -> None:
    # Без аргумента: обновить всех участников из базы
    if not command.args:
        await message.reply("Запускаю обновление всех участников...")
        ok, failed = await run_full_update(bot)
        await message.reply(f"Готово. Обновлено: {ok}, ошибок: {failed}")
        return

    # С аргументом: обновить (или добавить) одного участника в текущем чате
    arg = command.args.strip()
    if not arg.isdigit():
        await message.reply("Нужен числовой user_id, например: ;update_members 1234567890")
        return

    ok = await refresh_member(bot, int(arg), message.chat.id)
    await message.reply(
        "Участник обновлён" if ok else "Не удалось обновить участника"
    )


# === ОБРАБОТЧИК СООБЩЕНИЙ (СЧЕТЧИК) ===
# Должен быть последним: останавливает обработку, если стоит выше команд.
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


# === ВРЕМЯ ПОСЛЕДНЕГО ОБНОВЛЕНИЯ (хранится в JSON) ===
def read_last_run() -> datetime | None:
    """Читает время последнего полного обновления. None, если его нет."""
    try:
        raw = json.loads(LAST_RUN_FILE.read_text(encoding="utf-8"))
        return datetime.fromisoformat(raw["last_run"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def write_last_run(moment: datetime) -> None:
    """Сохраняет время последнего полного обновления."""
    LAST_RUN_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {"last_run": moment.isoformat()}
    LAST_RUN_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def calc_first_run_delay(last_run: datetime | None, now: datetime) -> float:
    """Сколько секунд ждать до первого обновления после запуска бота."""
    if last_run is None:
        return 0.0
    elapsed = (now - last_run).total_seconds()
    return max(0.0, UPDATE_INTERVAL - elapsed)


# === ОБНОВЛЕНИЕ ДАННЫХ УЧАСТНИКОВ ЧЕРЕЗ get_chat_member ===
async def refresh_member(bot: Bot, user_id: int, chat_id: int) -> bool:
    """Обновляет профиль участника и его статус в чате. Возвращает True при успехе."""
    try:
        chat_member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramAPIError as exc:
        logger.warning(
            "Не удалось получить участника %s в чате %s: %s", user_id, chat_id, exc
        )
        return False

    user = chat_member.user
    is_active = chat_member.status not in INACTIVE_STATUSES

    with get_session() as session:
        member = session.query(Member).filter_by(user_id=user_id).first()
        if member is None:
            member = Member(user_id=user_id, first_name=user.first_name)
            session.add(member)

        member.username = user.username
        member.first_name = user.first_name
        member.last_name = user.last_name

        chat_row = (
            session.query(ChatMember)
            .filter_by(user_id=user_id, chat_id=chat_id)
            .first()
        )
        if chat_row is None:
            chat_row = ChatMember(user_id=user_id, chat_id=chat_id)
            session.add(chat_row)

        chat_row.is_active = is_active
        session.commit()

    return True


def get_member_chat_pairs() -> list[tuple[int, int]]:
    """Возвращает пары (user_id, chat_id) из базы.

    is_active хранится в ChatMember, поэтому обновляем именно по парам.
    """
    with get_session() as session:
        rows = session.query(ChatMember.user_id, ChatMember.chat_id).all()
    return [(user_id, chat_id) for user_id, chat_id in rows if user_id is not None]


async def refresh_all(bot: Bot) -> tuple[int, int]:
    """Проходит по всем парам из базы. Возвращает (успешно, с ошибкой)."""
    ok = failed = 0

    for user_id, chat_id in get_member_chat_pairs():
        if await refresh_member(bot, user_id, chat_id):
            ok += 1
        else:
            failed += 1
        await asyncio.sleep(REQUEST_PAUSE)

    return ok, failed


async def run_full_update(bot: Bot) -> tuple[int, int]:
    """Полное обновление и запись времени запуска. Используется и таймером, и командой."""
    ok, failed = await refresh_all(bot)
    write_last_run(datetime.now(timezone.utc))
    logger.info("Обновление участников: успешно %s, ошибок %s", ok, failed)
    return ok, failed


async def scheduled_update(bot: Bot) -> None:
    """Задача планировщика: ловим ошибки, чтобы таймер не падал."""
    try:
        await run_full_update(bot)
    except Exception:
        logger.exception("Ошибка при плановом обновлении участников")


# === ПЛАНИРОВЩИК (APScheduler) ===
@router.startup()
async def start_scheduler(bot: Bot) -> None:
    global _scheduler

    now = datetime.now(timezone.utc)
    delay = calc_first_run_delay(read_last_run(), now)
    logger.info("Первое обновление участников через %.0f мин", delay / 60)

    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        scheduled_update,
        "interval",
        seconds=UPDATE_INTERVAL,
        args=[bot],
        id="members_update",
        next_run_time=now + timedelta(seconds=delay),
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    _scheduler.start()


@router.shutdown()
async def stop_scheduler() -> None:
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)