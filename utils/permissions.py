"""Проверки прав: владельцы бота и звёздные ранги."""

from sqlalchemy.orm import Session as DBSession

from config import OWNER_IDS
from data.database import Member

# Минимум звёзд, чтобы управлять рангами других
ADMIN_MIN_STARS = 5


def is_owner(user_id: int) -> bool:
    """Возвращает True, если пользователь указан в OWNER_IDS (.env)."""
    return user_id in OWNER_IDS


def get_stars(session: DBSession, user_id: int) -> int:
    """Возвращает количество звёзд пользователя или 0, если его нет в базе."""
    member = session.query(Member).filter_by(user_id=user_id).first()
    return member.stars if member else 0


def can_manage_ranks(session: DBSession, user_id: int) -> bool:
    """Может ли пользователь менять звёзды других участников."""
    return is_owner(user_id) or get_stars(session, user_id) >= ADMIN_MIN_STARS


def can_manage_target(
    session: DBSession,
    actor_id: int,
    target_id: int,
) -> bool:
    """Может ли actor менять звёзды target.

    Владелец может всё. Остальные — только тех, у кого звёзд строго меньше,
    чем у них самих.
    """
    if is_owner(actor_id):
        return True
    return get_stars(session, actor_id) > get_stars(session, target_id)
