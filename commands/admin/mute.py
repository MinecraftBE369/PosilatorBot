import re
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.types import Message, ChatPermissions
from data.database import Session, Member
from sqlalchemy import func
from aiogram.utils.markdown import hlink

from config import OWNER_IDS

router = Router()


# Вспомогательная функция для парсинга времени
def parse_time(time_str: str):
    units = {
        'м': 'minutes', 'm': 'minutes',
        'ч': 'hours', 'h': 'hours',
        'д': 'days', 'd': 'days',
        'н': 'weeks', 'w': 'weeks'
    }
    match = re.match(r"(\d+)([мчднmhdw]?)", time_str.lower())
    if not match:
        return None
    value, unit = match.groups()
    unit = units.get(unit, 'minutes') # по дефолту минуты
    return timedelta(**{unit: int(value)})

# --- ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ ДЛЯ КРАСИВЫХ ССЫЛОК ---
def get_user_link(user_model: Member):
    name = user_model.nick if user_model.nick else user_model.first_name
    if user_model.username:
        return hlink(name, f"https://t.me/{user_model.username}")
    return hlink(name, f"tg://user?id={user_model.user_id}")

# --- КОМАНДА: МУТ ---
@router.message(F.text.lower().startswith("pмут"))
async def cmd_mute(message: Message):
    sender_id = message.from_user.id
    with Session() as session:
        admin = session.query(Member).filter_by(user_id=sender_id).first()
        is_owner = sender_id in OWNER_IDS
        if not is_owner and (not admin or admin.stars <= 0):
            return await message.reply("У тебя нет прав, чтобы закрывать рты! ⭐")

        parts = message.text.split()
        target_id = None
        duration = timedelta(hours=1)

        if message.reply_to_message:
            target_id = message.reply_to_message.from_user.id
            if len(parts) > 1:
                duration = parse_time(parts[1]) or duration
        else:
            username_part = next((p for p in parts if p.startswith("@")), None)
            if not username_part:
                return await message.reply("Ответь на сообщение или тегни @юзера")
            
            clean_username = username_part.replace("@", "")
            target_user = session.query(Member).filter(func.lower(Member.username) == clean_username.lower()).first()
            if not target_user:
                return await message.reply("Не нашел такого в базе.")
            target_id = target_user.user_id
            for p in parts[1:]:
                if not p.startswith("@"):
                    parsed = parse_time(p)
                    if parsed: duration = parsed; break

        if target_id in OWNER_IDS:
            return await message.reply("Админов мутить нельзя. 🗿")

        # Получаем данные жертвы для сообщения
        victim = session.query(Member).filter_by(user_id=target_id).first()
        victim_link = get_user_link(victim) if victim else f"ID: {target_id}"

        try:
            until_date = datetime.now() + duration
            await message.chat.restrict(
                user_id=target_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=until_date
            )
            await message.answer(f"🤫 {victim_link} лишён права голоса.\nСвобода: {until_date.strftime('%d.%m %H:%M')}", 
                                 parse_mode="HTML",
                                 disable_web_page_preview=True)
        except Exception as e:
            await message.reply(f"❌ Ошибка: {e}")

# --- КОМАНДА: РАЗМУТ ---
@router.message(F.text.lower().startswith("unmute"))
async def cmd_unmute(message: Message):
    sender_id = message.from_user.id
    with Session() as session:
        admin = session.query(Member).filter_by(user_id=sender_id).first()
        is_owner = sender_id in OWNER_IDS
        if not is_owner and (not admin or admin.stars <= 0):
            return await message.reply("У тебя нет прав для размута! ⭐")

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
            await message.chat.restrict(
                user_id=target_id,
                permissions=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True)
            )
            await message.answer(f"🔊 {victim_link} размучен. Говори!", 
                                 parse_mode="HTML",
                                 disable_web_page_preview=True)
        except Exception as e:
            await message.reply(f"❌ Ошибка размута: {e}")