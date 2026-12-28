import logging
from aiogram import F, Router
from aiogram.types import Message
from data.database import Session, ChatMember

router = Router()

# Дополнительная команда для проверки (как советовал твой друг)
@router.message(F.text == "p!mode_check")
async def check_mode(message: Message):
    with Session() as session:
        res = session.query(ChatMember).filter(ChatMember.chat_id == message.chat.id).first()
        mode = res.tone_mode if res else "lite (не в базе)"
        await message.reply(f"📊 Текущий режим чата: <b>{mode}</b>", parse_mode="HTML")

@router.message(F.text.lower().startswith("p!mode"))
async def set_mode(message: Message):
    parts = message.text.split()
    if len(parts) < 2:
        await message.reply("❌ Укажи режим: lite, hard или ultra_hard")
        return
    
    new_mode = parts[1].lower()
    if new_mode not in ("lite", "hard", "ultra_hard"):
        await message.reply("❌ Ошибка! Режимы: lite, hard, ultra_hard")
        return

    with Session() as session:
        # 1. Пробуем обновить всех, кто уже есть в этом чате
        updated_rows = session.query(ChatMember).filter(
            ChatMember.chat_id == message.chat.id
        ).update({"tone_mode": new_mode})
        
        # 2. Если в чате еще никто не писал (база пуста), создаем запись для текущего админа
        if updated_rows == 0:
            new_entry = ChatMember(
                user_id=message.from_user.id,
                chat_id=message.chat.id,
                tone_mode=new_mode
            )
            session.add(new_entry)
        
        session.commit()
        
    await message.reply(f"✅ Установлен режим: <b>{new_mode}</b>", parse_mode="HTML")