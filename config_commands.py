"""Реестр команд бота.

Файл только для чтения. Он задаёт стабильные ID, названия и уровень
доступа по умолчанию. Рабочие права хранятся в таблице chat_commands
для каждого чата и меняются командой ;дк.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandDef:
    """Описание одной команды."""

    id: int
    name: str  # ключ, по которому пишут в ;дк (в нижнем регистре)
    title: str  # название для ответов бота
    default_min_stars: int  # 0 — доступна всем, 5 — только с 5 звёздами


COMMANDS: tuple[CommandDef, ...] = (
    CommandDef(1, "бан", "Бан", 5),
    CommandDef(2, "разбан", "Разбан", 5),
    CommandDef(3, "мут", "Мут", 1),
    CommandDef(4, "размут", "Размут", 1),
    CommandDef(10, "повысить", "Повысить", 5),
    CommandDef(11, "понизить", "Понизить", 5),
    CommandDef(12, "разжаловать", "Разжаловать", 5),
    CommandDef(13, "назначить", "Назначить", 5),
    CommandDef(14, "админы", "Админы", 0),
    CommandDef(15, "модераторы", "Названия рангов", 5),
    CommandDef(16, "модераторы_дефолт", "Дефолтные названия рангов", 5),
    CommandDef(20, "ник", "Показать ник", 0),
    CommandDef(
        191, "установка доступа команд", "Установка доступа команд", 5
    ),
)

COMMANDS_BY_ID: dict[int, CommandDef] = {cmd.id: cmd for cmd in COMMANDS}
COMMANDS_BY_NAME: dict[str, CommandDef] = {cmd.name: cmd for cmd in COMMANDS}

if len(COMMANDS_BY_ID) != len(COMMANDS) or (
    len(COMMANDS_BY_NAME) != len(COMMANDS)
):
    raise ValueError("В config_commands.py есть повторяющиеся id или name")
