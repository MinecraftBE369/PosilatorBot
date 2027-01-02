"""Команда ;дк: настройка доступа команд в текущем чате.

Формат:
  ;дк <название или id> <0-5>  — доступна с N звёзд (0 — всем)
  ;дк <название или id> 6      — отключить команду
"""

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from cmd.ranks import DEFAULT_RANKS
from config_commands import COMMANDS_BY_ID, COMMANDS_BY_NAME, CommandDef
from data.database import ChatCommand, RankName, Session
from utils.permissions import ensure_access

router = Router()

ACCESS_COMMAND = "установка доступа команд"
MAX_STARS = 5
USAGE = (
    "Пример:\n"
    "<code>;дк ник 0</code> — доступна всем\n"
    "<code>;дк ник 5</code> — только с 5 звёздами\n"
    "<code>;дк ник 6</code> — отключить"
)


def parse_args(args: str | None) -> tuple[str, int] | None:
    """Разбирает «название или id» и уровень. Последнее слово — уровень."""
    parts = (args or "").split()
    if len(parts) < 2:
        return None

    level_token = parts[-1]
    if not level_token.isdigit():
        return None

    name = " ".join(parts[:-1]).lower()
    return name, int(level_token)


def find_command(name: str) -> CommandDef | None:
    """Ищет команду по имени или по числовому id из реестра."""
    if name.isdigit():
        return COMMANDS_BY_ID.get(int(name))
    return COMMANDS_BY_NAME.get(name)


def save_access(chat_id: int, command: CommandDef, level: int) -> bool:
    """Сохраняет права команды в чате. Возвращает True, если включена."""
    enabled = level <= MAX_STARS
    with Session() as session:
        row = (
            session.query(ChatCommand)
            .filter_by(chat_id=chat_id, command_id=command.id)
            .first()
        )
        if row is None:
            row = ChatCommand(
                chat_id=chat_id,
                command_id=command.id,
                min_stars=command.default_min_stars,
                enabled=True,
            )
            session.add(row)

        row.enabled = enabled
        if enabled:
            row.min_stars = level  # при отключении уровень не меняем
        session.commit()
    return enabled


def rank_title(level: int) -> str:
    """Название ранга для ответа: из базы тем или из запасных."""
    with Session() as session:
        rank = session.get(RankName, str(level))
        if rank and rank.nom:
            return rank.nom
    return DEFAULT_RANKS[level]["nom"]


@router.message(Command("дк", prefix=";", ignore_case=True))
async def cmd_access(message: Message, command: CommandObject) -> None:
    if not await ensure_access(message, ACCESS_COMMAND):
        return

    parsed = parse_args(command.args)
    if parsed is None:
        await message.reply(USAGE, parse_mode="HTML")
        return

    name, level = parsed
    if level < 0:
        await message.reply(USAGE, parse_mode="HTML")
        return

    target = find_command(name)
    if target is None:
        await message.reply("Команда не найдена.")
        return

    enabled = save_access(message.chat.id, target, level)

    if not enabled:
        text = f"🚫 Команда «{target.title}» отключена"
    elif level == 0:
        text = f"✅ Команда «{target.title}» теперь доступна всем"
    else:
        text = (
            f"{level}️⃣ Команда «{target.title}» теперь доступна "
            f"с ранга {rank_title(level)} ({level})"
        )
    await message.reply(text)
