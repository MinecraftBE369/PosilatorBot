from aiogram import Router, F
from aiogram.types import Message
from data.database import Session, Member, ChatMember 
from aiogram.types import ChatMemberUpdated
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION, LEAVE_TRANSITION

from config import ALLOWED_CHAT_ID

router = Router()

# 1. ОБРАБОТЧИК ВХОДА/ВЫХОДА
@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=[JOIN_TRANSITION, LEAVE_TRANSITION]))
async def track_member_status(event: ChatMemberUpdated):
    user = event.new_chat_member.user
    if user.is_bot: return

    with Session() as session:
        try:
            # Проверяем, зашел человек или вышел
            is_joined = event.new_chat_member.status in ["member", "administrator", "creator"]
            
            # Обновляем/Создаем глобальный профиль (Member) при входе
            if is_joined:
                db_user = session.query(Member).filter_by(user_id=user.id).first()
                if not db_user:
                    session.add(Member(user_id=user.id, first_name=user.first_name, username=user.username))

            # Ищем запись в конкретном чате
            chat_user = session.query(ChatMember).filter_by(user_id=user.id, chat_id=event.chat.id).first()
            
            if chat_user:
                # Если запись есть, просто меняем статус активности
                chat_user.is_active = is_joined
            elif is_joined:
                # Если записи нет и человек зашел — создаем активную запись
                session.add(ChatMember(user_id=user.id, chat_id=event.chat.id, msg_count=0, is_active=True))
            
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Ошибка БД в chat_member: {e}")

# 2. ОБРАБОТЧИК СООБЩЕНИЙ
@router.message()
async def track_info(message: Message):
    if message.chat.id != ALLOWED_CHAT_ID or not message.from_user or message.from_user.is_bot:
        return

    with Session() as session:
        try:
            # Обновляем профиль (Member)
            db_user = session.query(Member).filter_by(user_id=message.from_user.id).first()
            if db_user:
                db_user.username, db_user.first_name = message.from_user.username, message.from_user.first_name
            else:
                session.add(Member(user_id=message.from_user.id, first_name=message.from_user.first_name, username=message.from_user.username))

            # Увеличиваем счетчик сообщений и ставим is_active = True (на случай если был False)
            chat_user = session.query(ChatMember).filter_by(user_id=message.from_user.id, chat_id=message.chat.id).first()
            if chat_user:
                chat_user.msg_count += 1
                chat_user.is_active = True 
            else:
                session.add(ChatMember(user_id=message.from_user.id, chat_id=message.chat.id, msg_count=1, is_active=True))

            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Ошибка БД в track_info: {e}")

# Добавление участника вручную через реплай - soon?
