from aiogram import F, Router
from aiogram.types import Message
from data.database import Member, Session
from sqlalchemy import func

from utils.permissions import ensure_access

router = Router()

@router.message(F.text.lower().contains("ник"))
async def cmd_nick(message: Message):
    text = message.text.lower().strip()
    
    # --- 1. УСТАНОВКА И УДАЛЕНИЕ НИКА (+ник / -ник) ---
    if text.startswith("+"):
        parts = message.text.split(maxsplit=1)
        if len(parts) < 2:
            return await message.reply("⚠️ Напиши: <code>+ник ТвойНик</code>", parse_mode="HTML")
        
        new_nick = parts[1].strip()
        if len(new_nick) > 50:
            return await message.reply("❌ Ник слишком длинный (макс. 50 симв.)")
        
        with Session() as session:
            user = session.query(Member).filter(Member.user_id == message.from_user.id).first()
            if user:
                user.nick = new_nick
                session.commit()
                await message.reply(f"⭐ Ник установлен: <b>{new_nick}</b>", parse_mode="HTML")
            else:
                await message.reply("❌ Я тебя еще не запомнил. Напиши что-нибудь в чат.")
        return

    elif text.startswith("-"):
        with Session() as session:
            user = session.query(Member).filter(Member.user_id == message.from_user.id).first()
            if user and user.nick:
                user.nick = None
                session.commit()
                await message.reply("🗑 Твой ник удален!")
            else:
                await message.reply("🧐 У тебя и так нет ника.")
        return

    # --- 2. ПРОСМОТР НИКА (Ник @юз / Ник на реплей) ---
    # Проверяем, что команда начинается именно со слова "ник"
    if text.startswith("ник"):
        if not await ensure_access(message, "ник"):
            return

        target_user = None
        
        with Session() as session:
            # Сценарий А: Реплей на сообщение
            if message.reply_to_message:
                target_id = message.reply_to_message.from_user.id
                target_user = session.query(Member).filter(Member.user_id == target_id).first()
            
            # Сценарий Б: Упоминание через @username
            else:
                parts = message.text.split()
                username_part = next((p for p in parts if p.startswith("@")), None)
                
                if username_part:
                    clean_username = username_part.replace("@", "")
                    target_user = session.query(Member).filter(
                        func.lower(Member.username) == clean_username.lower()
                    ).first()
                else:
                    # Если просто написали "Ник" без реплая и тега — показываем ник самого автора
                    target_user = session.query(Member).filter(Member.user_id == message.from_user.id).first()

            # Вывод результата
            if not target_user:
                return await message.reply("👤 Этот пользователь еще не заходил в мою базу.")
            
            if target_user.nick:
                name = target_user.first_name if target_user.first_name else "Участник"
                await message.reply(f"👤 Ник пользователя <b>{name}</b>: <code>{target_user.nick}</code>", parse_mode="HTML")
            else:
                await message.reply("🧐 У этого пользователя не установлен ник.")