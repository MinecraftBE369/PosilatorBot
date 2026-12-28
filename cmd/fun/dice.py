import time
from aiogram import F, Router
from aiogram.types import Message

router = Router()

DICE_MAP = {
    "кубик": "🎲", "кости": "🎲", "кость": "🎲",
    "дартс": "🎯", "баскетбол": "🏀", "футбол": "⚽",
    "боулинг": "🎳", "слоты": "🎰"
}

user_cooldowns = {}

@router.message(lambda msg: msg.text and msg.text.split()[0].lower() in DICE_MAP)
async def generic_dice_handler(message: Message):
    user_id = message.from_user.id
    current_time = time.time()
    
    parts = message.text.split()
    command = parts[0].lower()
    emoji = DICE_MAP[command]
    
    count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
    
    if count > 5:
        return await message.reply("Э, полегче! Максимум 5 бросков за раз.")
    if count < 1:
        count = 1

    if user_id not in user_cooldowns:
        user_cooldowns[user_id] = []
    
    user_cooldowns[user_id] = [t for t in user_cooldowns[user_id] if current_time - t < 3600]
    
    if len(user_cooldowns[user_id]) + count > 5:
        remaining = 5 - len(user_cooldowns[user_id])
        return await message.reply(f"Тормози! У тебя лимит 5 круток в час.\nОсталось доступно: {remaining}")

    for _ in range(count):
        await message.reply_dice(emoji=emoji)
        user_cooldowns[user_id].append(time.time())

@router.message(F.dice.emoji == "🎰")
async def check_slots(message: Message):
    if message.dice.value != 64:
        await message.reply("ММ... Крутой")
    else:
        await message.reply("Увы, это джекпот 777")