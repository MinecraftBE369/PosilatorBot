import re
import random
from aiogram import F, Router
from aiogram.types import Message, ReplyParameters
from config import PHRASES_HARD, PHRASES_LITE, PHRASES_ULTRA_HARD
from data.database import Session, Member, ChatMember
from sqlalchemy.sql import func
from utils.user_utils import get_user_mention

router = Router()

@router.message(F.text.lower().startswith("послать"))
async def poslat(message: Message):
    with Session() as session:
        chat_setup = session.query(ChatMember).filter(ChatMember.chat_id == message.chat.id).first()
        current_mode = chat_setup.tone_mode if (chat_setup and chat_setup.tone_mode) else "lite"

        parts = message.text.split(maxsplit=1)
        target_name = None

        if len(parts) > 1:
            target_name = parts[1] # Если ввели имя вручную текстом
        elif message.reply_to_message:
            t_user = message.reply_to_message.from_user
            target_name = get_user_mention(t_user.id, t_user.first_name, t_user.username)
        else:
            random_row = session.query(ChatMember).filter(ChatMember.chat_id == message.chat.id).order_by(func.random()).first()
            if random_row:
                u_info = session.query(Member).filter_by(user_id=random_row.user_id).first()
                if u_info:
                    target_name = get_user_mention(u_info.user_id, u_info.first_name, u_info.username)

        if not target_name:
            return

        modes_map = {"lite": PHRASES_LITE, "hard": PHRASES_HARD, "ultra_hard": PHRASES_ULTRA_HARD}
        phrases = modes_map.get(current_mode, PHRASES_LITE)
        phrase_template = random.choice(phrases)

        final_text = phrase_template.replace("{username}", target_name) if "{username}" in phrase_template else f"{target_name}, {phrase_template}"
        await message.answer(final_text, parse_mode="HTML")

@router.message(F.text.regexp(r'(?iu).*\bкуда\b.*'))
async def kuda_handler(message: Message):
    sticker_id = "CAACAgIAAyEFAASDJ54NAAEBggZp36zVC1K1mwRLGdtco18dpMI5NwACDJIAAlrkkEsTEi8tCbg2wjsE"
    match = re.search(r'\bкуда\b', message.text, re.IGNORECASE | re.UNICODE)
    user_quote = match.group(0) if match else "куда"
    
    await message.answer_sticker(
        sticker=sticker_id,
        reply_parameters=ReplyParameters(message_id=message.message_id, quote=user_quote)
    )