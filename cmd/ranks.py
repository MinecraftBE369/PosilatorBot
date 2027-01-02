"""Звёзды, ранги и список администрации (звёзды — по чатам)."""

from __future__ import annotations

import html
import re

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from aiogram.utils.markdown import hlink
from sqlalchemy import func

from data.database import ChatMember, Member, RankName, Session
from utils.permissions import (
    OWNER_STARS,
    ensure_access,
    get_chat_owner_id,
    get_effective_stars,
)

router = Router()

MIN_STARS = 0
MAX_STARS = 5
TITLE_RANK_ID = "должность"

# Ключи форм в строке темы: и=, р=, д=, т=, мн=
FORM_KEYS = {
    "и": "nom",
    "р": "gen",
    "д": "dat",
    "т": "acc",
    "мн": "plu",
}
FORM_RE = re.compile(r"(\w+)=([^;]+)")

STAR_ACTIONS = ("повысить", "понизить", "разжаловать", "назначить")

# Запасные названия, если в базе для ранга ничего нет
DEFAULT_RANKS = {
    5: {"nom": "⭐️⭐️⭐️⭐️⭐️ Создатель", "plu": "⭐️⭐️⭐️⭐️⭐️ Создатели"},
    4: {"nom": "⭐️⭐️⭐️⭐️ Старший админ", "plu": "⭐️⭐️⭐️⭐️ Старшие админы"},
    3: {"nom": "⭐️⭐️⭐️ Младший админ", "plu": "⭐️⭐️⭐️ Младшие админы"},
    2: {"nom": "⭐️⭐️ Старший модератор", "plu": "⭐️⭐️ Старшие модераторы"},
    1: {"nom": "⭐️ Младший модератор", "plu": "⭐️ Младшие модераторы"},
    0: {"nom": "Простой участник", "plu": "Простые участники"},
}


# --- 1. УПРАВЛЕНИЕ ЗВЁЗДАМИ ---

def find_target(session, message: Message, tokens: list[str]):
    """Ищет цель команды: ответ на сообщение или @юзернейм.

    Возвращает кортеж (user_id, число из команды, текст ошибки).
    """
    value = next((int(t) for t in tokens if t.isdigit()), None)

    if message.reply_to_message:
        return message.reply_to_message.from_user.id, value, None

    username = next(
        (t[1:] for t in tokens if t.startswith("@") and len(t) > 1),
        None,
    )
    if username is None:
        return None, value, "Ответь на сообщение или тегни @юзернейм."

    member = (
        session.query(Member)
        .filter(func.lower(Member.username) == username.lower())
        .first()
    )
    if member is None:
        return None, value, f"@{username} нет в моей базе."

    return member.user_id, value, None


def calc_stars(action: str, current: int, value: int | None) -> int | None:
    """Считает новое количество звёзд. None — значение некорректно."""
    if action == "разжаловать":
        return MIN_STARS

    if action == "назначить":
        if value is None or not MIN_STARS <= value <= MAX_STARS:
            return None
        return value

    step = 1 if value is None else value
    delta = step if action == "повысить" else -step
    return max(MIN_STARS, min(MAX_STARS, current + delta))


def get_or_create_chat_row(session, chat_id: int, user_id: int) -> ChatMember:
    """Запись участника в чате. Создаёт её, если её ещё нет."""
    row = (
        session.query(ChatMember)
        .filter_by(chat_id=chat_id, user_id=user_id)
        .first()
    )
    if row is None:
        row = ChatMember(chat_id=chat_id, user_id=user_id, stars=0)
        session.add(row)
    return row


async def check_target_rank(
    bot: Bot,
    chat_id: int,
    actor_id: int,
    target_id: int,
    session,
) -> str | None:
    """Проверяет, можно ли менять звёзды цели. Возвращает текст отказа."""
    owner_id = await get_chat_owner_id(bot, chat_id)

    if target_id == owner_id:
        return "Владельца чата менять нельзя."

    if actor_id == owner_id:
        return None

    actor_stars = await get_effective_stars(session, bot, chat_id, actor_id)
    target_stars = await get_effective_stars(session, bot, chat_id, target_id)
    if actor_stars <= target_stars:
        return "Этот участник тебе не по рангу."
    return None


@router.message(Command(*STAR_ACTIONS, prefix=";", ignore_case=True))
async def manage_stars(message: Message, command: CommandObject) -> None:
    action = command.command.lower()
    if not await ensure_access(message, action):
        return

    actor_id = message.from_user.id
    chat_id = message.chat.id
    tokens = (command.args or "").split()

    with Session() as session:
        target_id, value, error = find_target(session, message, tokens)
        if error:
            await message.reply(error)
            return

        if target_id == actor_id:
            await message.reply("Себе звёзды менять нельзя.")
            return

        denial = await check_target_rank(
            message.bot, chat_id, actor_id, target_id, session
        )
        if denial:
            await message.reply(denial)
            return

        target = session.query(Member).filter_by(user_id=target_id).first()
        if target is None:
            await message.reply("Пользователь не найден.")
            return

        row = get_or_create_chat_row(session, chat_id, target_id)
        new_stars = calc_stars(action, row.stars, value)
        if new_stars is None:
            await message.reply(
                f"Укажи число от {MIN_STARS} до {MAX_STARS}, "
                f"например: ;{action} 3"
            )
            return

        row.stars = new_stars
        session.commit()
        name = target.nick or target.first_name

    await message.reply(
        f"📈 <b>{name}</b>\nТеперь звёзд: {new_stars}/{MAX_STARS} ⭐"
    )


# --- 2. НАСТРОЙКА ТЕМ (ПАДЕЖЕЙ) ---

def parse_rank_line(line: str) -> tuple[str, dict[str, str]]:
    """Разбирает строку вида: `1 и=...;р=...;мн=...`.

    Возвращает id ранга и словарь {поле_модели: значение}.
    """
    rank_id, _, forms_part = line.strip().partition(" ")
    if not rank_id or not forms_part:
        raise ValueError("нужен id ранга и хотя бы одна форма")

    forms = {
        FORM_KEYS[key]: value.strip()
        for key, value in FORM_RE.findall(forms_part)
        if key in FORM_KEYS
    }
    if not forms:
        raise ValueError("не нашёл форм (и=, р=, д=, т=, мн=)")

    return rank_id.lower(), forms


def save_rank_forms(entries: dict[str, dict[str, str]]) -> int:
    """Записывает формы рангов в базу. Возвращает число рангов."""
    with Session() as session:
        for rank_id, forms in entries.items():
            rank = session.get(RankName, rank_id)
            if rank is None:
                rank = RankName(id=rank_id)
                session.add(rank)
            for field, value in forms.items():
                setattr(rank, field, value)
        session.commit()
    return len(entries)


def save_rank_lines(lines: list[str]) -> tuple[int, list[str]]:
    """Разбирает строки тем и сохраняет. Возвращает (сохранено, ошибки)."""
    entries: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            rank_id, forms = parse_rank_line(line)
        except ValueError as exc:
            errors.append(f"«{line.strip()}» — {exc}")
            continue
        entries[rank_id] = forms
    return save_rank_forms(entries), errors


def format_theme_result(saved: int, errors: list[str]) -> str:
    """Текст ответа о результате загрузки тем."""
    text = f"🎨 <b>Мастерская тем:</b> обновлено строк: {saved}"
    if errors:
        bad = "\n".join(html.escape(err) for err in errors)
        text += f"\n\n⚠️ Не разобрал:\n{bad}"
    return text


@router.message(Command("модераторы", prefix=";", ignore_case=True))
async def set_rank_names(message: Message) -> None:
    if not await ensure_access(message, "модераторы"):
        return

    lines = message.text.splitlines()[1:]
    saved, errors = save_rank_lines(lines)
    await message.reply(format_theme_result(saved, errors))


@router.message(
    Command("модераторы_дефолт", prefix=";", ignore_case=True)
)
async def load_default_rank_names(message: Message) -> None:
    if not await ensure_access(message, "модераторы_дефолт"):
        return

    entries = {str(level): forms for level, forms in DEFAULT_RANKS.items()}
    saved = save_rank_forms(entries)
    await message.reply(
        f"🎨 <b>Мастерская тем:</b> дефолтные названия установлены: {saved}"
    )


# --- 3. СПИСОК АДМИНОВ (ТОЛЬКО 1-5 РАНГИ, ТЕКУЩИЙ ЧАТ) ---

def rank_name(
    ranks: dict[str, RankName],
    rank_id: str,
    field: str,
    fallback: str,
) -> str:
    """Название из базы или запасной вариант."""
    rank = ranks.get(rank_id)
    value = getattr(rank, field, None) if rank else None
    return value or fallback


@router.message(Command("админы", prefix=";", ignore_case=True))
async def show_admins(message: Message) -> None:
    if not await ensure_access(message, "админы"):
        return

    chat_id = message.chat.id
    owner_id = await get_chat_owner_id(message.bot, chat_id)

    with Session() as session:
        stars_by_user = {
            row.user_id: row.stars
            for row in session.query(ChatMember)
            .filter(ChatMember.chat_id == chat_id, ChatMember.stars > 0)
            .all()
        }
        if owner_id is not None:
            stars_by_user[owner_id] = OWNER_STARS

        profiles = {
            m.user_id: m
            for m in session.query(Member)
            .filter(Member.user_id.in_(list(stars_by_user)))
            .all()
        }
        ranks = {rank.id: rank for rank in session.query(RankName).all()}
        title = rank_name(ranks, TITLE_RANK_ID, "plu", "Администрация")

        admins = [
            (profiles[uid], stars)
            for uid, stars in stars_by_user.items()
            if uid in profiles and stars > 0
        ]
        admins.sort(key=lambda pair: (-pair[1], pair[0].first_name))

        blocks: list[str] = []
        for level in range(MAX_STARS, 0, -1):
            level_admins = [m for m, stars in admins if stars == level]
            if not level_admins:
                continue

            field = "nom" if len(level_admins) == 1 else "plu"
            header = rank_name(
                ranks, str(level), field, DEFAULT_RANKS[level][field]
            )
            blocks.append(f"<b>{header}</b>")

            for admin in level_admins:
                name = admin.nick or admin.first_name
                if admin.username:
                    link = f"https://t.me/{admin.username}"
                else:
                    link = f"tg://user?id={admin.user_id}"
                blocks.append(f"🏐 {hlink(name, link)}")
            blocks.append("")

    if not blocks:
        await message.answer("📋 В списке администрации пока пусто...")
        return

    await message.answer(f"<b>📋 {title}:</b>\n\n" + "\n".join(blocks))
