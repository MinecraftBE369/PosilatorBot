import re
from datetime import timedelta

from aiogram.types import Message
from sqlalchemy import func

from config import OWNER_IDS
from data.database import Session, Member


def is_admin(user_id: int) -> bool:
    """
    Проверяет, имеет ли пользователь права администратора.
    Админом считается либо владелец (из OWNER_IDS),
    либо пользователь со stars > 0 в базе.
    """
    if user_id in OWNER_IDS:
        return True

    with Session() as session:
        admin = session.query(Member).filter_by(user_id=user_id).first()
        return bool(admin and admin.stars > 0)


def parse_time(time_str: str) -> timedelta | None:
    """
    Парсит строку времени в timedelta.
    Поддерживает: м/m (минуты), ч/h (часы), д/d (дни), н/w (недели).
    По умолчанию — минуты, если суффикс не указан.
    """
    units = {
        "м": "minutes", "m": "minutes",
        "ч": "hours",   "h": "hours",
        "д": "days",    "d": "days",
        "н": "weeks",   "w": "weeks",
    }
    match = re.match(r"(\d+)([мчднmhdw]?)", time_str.lower())
    if not match:
        return None

    value, unit = match.groups()
    unit = units.get(unit, "minutes")
    return timedelta(**{unit: int(value)})


def get_user_link(user: Member | None) -> str:
    """
    Возвращает HTML-ссылку на пользователя.
    Использует ник (если задан), иначе first_name.
    Если есть username — ссылка на t.me, иначе — tg://user.
    """
    if user is None:
        return "неизвестный пользователь"

    name = user.nick if user.nick else user.first_name
    if user.username:
        return f'<a href="https://t.me/{user.username}">{name}</a>'
    return f'<a href="tg://user?id={user.user_id}">{name}</a>'


def resolve_target(
    message: Message,
    parts: list[str],
) -> tuple[int | None, str | None]:
    """
    Определяет ID цели команды модерации.
    Приоритет:
      1. Ответ на сообщение (reply_to_message).
      2. Упоминание @username в аргументах.

    Возвращает кортеж (target_id, error_message).
    Если target_id найден — error_message равен None.
    """
    if message.reply_to_message:
        return message.reply_to_message.from_user.id, None

    username_part = next(
        (p for p in parts if p.startswith("@")),
        None,
    )
    if not username_part:
        return None, "Ответь на сообщение или тегни @юзера"

    clean_username = username_part.replace("@", "")
    with Session() as session:
        target_user = (
            session.query(Member)
            .filter(func.lower(Member.username) == clean_username.lower())
            .first()
        )
        if not target_user:
            return None, "Не нашёл такого в базе."
        return target_user.user_id, None