import logging
from sqlalchemy.exc import IntegrityError
from data.database import get_session, Member, ChatMember

logger = logging.getLogger(__name__)

# === СИСТЕМНЫЕ АККАУНТЫ ===

SYSTEM_USER_IDS = {777000, 1087968824}


def is_system_user(user_id: int) -> bool:
    """Проверяет, является ли пользователь системным аккаунтом Telegram"""
    return user_id in SYSTEM_USER_IDS


# === ГЛОБАЛЬНЫЙ ПРОФИЛЬ ===

def get_or_create_member(user_id: int, first_name: str, username: str = None) -> Member:
    """Получает или создаёт глобальный профиль пользователя.
    Если профиль уже есть — обновляет имя и username, если они изменились."""
    session = get_session()
    try:
        member = session.query(Member).filter_by(user_id=user_id).first()
        if not member:
            member = Member(user_id=user_id, first_name=first_name, username=username)
            session.add(member)
            session.commit()
            logger.info(f"Создан новый глобальный профиль: {first_name} (ID: {user_id})")
        else:
            if member.first_name != first_name or member.username != username:
                member.first_name = first_name
                member.username = username
                session.commit()
                logger.debug(f"Обновлён профиль: {first_name} (ID: {user_id})")
        return member
    except IntegrityError:
        session.rollback()
        logger.warning(f"Конфликт при создании Member для ID {user_id}")
        return session.query(Member).filter_by(user_id=user_id).first()
    except Exception as e:
        session.rollback()
        logger.error(f"Ошибка в get_or_create_member: {e}")
        return None
    finally:
        session.close()


# === ЛОКАЛЬНАЯ СТАТИСТИКА ЧАТА ===

def get_or_create_chat_member(user_id: int, chat_id: int) -> ChatMember:
    """Получает или создаёт запись пользователя в конкретном чате"""
    session = get_session()
    try:
        chat_member = session.query(ChatMember).filter_by(user_id=user_id, chat_id=chat_id).first()
        if not chat_member:
            chat_member = ChatMember(user_id=user_id, chat_id=chat_id, msg_count=0, is_active=True)
            session.add(chat_member)
            session.commit()
            logger.info(f"Пользователь {user_id} добавлен в чат {chat_id}")
        return chat_member
    except Exception as e:
        session.rollback()
        logger.error(f"Ошибка в get_or_create_chat_member: {e}")
        return None
    finally:
        session.close()


def increment_msg_count(user_id: int, chat_id: int):
    """Увеличивает счётчик сообщений на 1 и ставит is_active = True.
    Если записи нет — создаёт её."""
    session = get_session()
    try:
        chat_member = session.query(ChatMember).filter_by(user_id=user_id, chat_id=chat_id).first()
        if chat_member:
            chat_member.msg_count += 1
            chat_member.is_active = True
            session.commit()
        else:
            get_or_create_chat_member(user_id, chat_id)
    except Exception as e:
        session.rollback()
        logger.error(f"Ошибка в increment_msg_count: {e}")
    finally:
        session.close()


def update_chat_member_status(user_id: int, chat_id: int, is_active: bool):
    """Обновляет поле is_active у пользователя в конкретном чате"""
    session = get_session()
    try:
        chat_member = session.query(ChatMember).filter_by(user_id=user_id, chat_id=chat_id).first()
        if chat_member:
            chat_member.is_active = is_active
            session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Ошибка в update_chat_member_status: {e}")
    finally:
        session.close()