from .moderation import (
    is_admin,
    parse_time,
    get_user_link,
    resolve_target,
)

__all__ = [
    "is_admin",
    "parse_time",
    "get_user_link",
    "resolve_target",
]


def chunk_list(lst, n):
    """Разбивает список на группы по n элементов."""
    for i in range(0, len(lst), n):
        yield lst[i:i + n]