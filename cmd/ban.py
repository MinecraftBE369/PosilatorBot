import re
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.types import Message
from data.database import Session, Member
from sqlalchemy import func
from aiogram.utils.markdown import hlink

from config import OWNER_IDS
from functions import parse_time, get_user_link

router = Router()

# --- КОМАНДА: БАН ---
@router.message(F.text.lower().startswith("p!бан"))
async def cmd_ban(message: Message):
    sender_id = message.from_user.id
    with Session() as session:
        admin = session.query(Member).filter_by(user_id=sender_id).first()
        is_owner = sender_id in OWNER_IDS
        
        if not is_owner and (not admin or admin.stars <= 0):
            return await message.reply("У тебя нет прав, чтобы банить! ⭐")

        parts = message.text.split()
        target_id = None
        duration = None  # None означает перманентный бан

        if message.reply_to_message:
            target_id = message.reply_to_message.from_user.id
            if len(parts) > 1:
                duration = parse_time(parts[1])
        else:
            username_part = next((p for p in parts if p.startswith("@")), None)
            if not username_part:
                return await message.reply("Ответь на сообщение или тегни @юзера")

            clean_username = username_part.replace("@", "")
            target_user = session.query(Member).filter(func.lower(Member.username) == clean_username.lower()).first()
            if not target_user:
                return await message.reply("Не нашел такого в базе.")
            target_id = target_user.user_id
            
            # Ищем длительность в остальных аргументах (если бан по @)
            for p in parts[1:]:
                if not p.startswith("@"):
                    parsed = parse_time(p)
                    if parsed: 
                        duration = parsed
                        break

        if target_id in OWNER_IDS:
            return await message.reply("Админов банить нельзя. 🗿")

        victim = session.query(Member).filter_by(user_id=target_id).first()
        victim_link = get_user_link(victim) if victim else f"ID: {target_id}"

        try:
            until_date = datetime.now() + duration if duration else None
            await message.chat.ban(user_id=target_id, until_date=until_date)
            
            if duration:
                until_str = (datetime.now() + duration).strftime('%d.%m %H:%M')
                await message.answer(f"🔨 {victim_link} был забанен до {until_str}.",
                                     parse_mode="HTML",
                                     disable_web_page_preview=True)
            else:
                await message.answer(f"🔨 {victim_link} был забанен перманентно.",
                                     parse_mode="HTML",
                                     disable_web_page_preview=True)
        except Exception as e:
            await message.reply(f"❌ Ошибка: {e}")

# --- КОМАНДА: РАЗБАН ---
@router.message(F.text.lower().startswith("p!разбан"))
async def cmd_unban(message: Message):
    sender_id = message.from_user.id
    with Session() as session:
        admin = session.query(Member).filter_by(user_id=sender_id).first()
        is_owner = sender_id in OWNER_IDS
        
        if not is_owner and (not admin or admin.stars <= 0):
            return await message.reply("У тебя нет прав для разбана! ⭐")

        target_id = None
        if message.reply_to_message:
            target_id = message.reply_to_message.from_user.id
        else:
            parts = message.text.split()
            username_part = next((p for p in parts if p.startswith("@")), None)
            if not username_part:
                return await message.reply("Ответь на сообщение или тегни @юзера")

            clean_username = username_part.replace("@", "")
            target_user = session.query(Member).filter(func.lower(Member.username) == clean_username.lower()).first()
            if not target_user:
                return await message.reply("Этого челика нет в базе.")
            target_id = target_user.user_id

        victim = session.query(Member).filter_by(user_id=target_id).first()
        victim_link = get_user_link(victim) if victim else f"ID: {target_id}"

        try:
            await message.chat.unban(user_id=target_id)
            await message.answer(f"🔓 {victim_link} был разбанен.",
                                 parse_mode="HTML",
                                 disable_web_page_preview=True)
        except Exception as e:
            await message.reply(f"❌ Ошибка разбана: {e}")