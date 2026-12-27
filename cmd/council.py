from aiogram import F, Router
from aiogram.types import Message
from aiogram.filters import Command
from pathlib import Path
from data.database import Member, Session
from config import LEGENDS_DATA

router = Router()
session = Session()

@router.message(F.text.lower() == "легенды чата")
async def legends(message: Message):
    with Session() as session:
        text = "🎄 <b>Легенды чата:</b>\n"
        
        # Перебираем наш словарь из конфига
        for idx, (m_id, data) in enumerate(LEGENDS_DATA.items(), 1):
            # Ищем человека в БД по его внутреннему ID
            user = session.query(Member).filter_by(id=m_id).first()
            
            if user:
                # Приоритет: Ник из БД -> Имя из Телеграма
                display_name = user.nick if user.nick else user.first_name
                # Формируем строку: Смайлик + Номер + Имя + Юзернейм
                text += f" {data['emoji']} {idx}. {display_name} (@{user.username})\n"
        
        await message.reply(text, parse_mode="HTML")