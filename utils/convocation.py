from aiogram import Router, F
from aiogram.types import Message
from data.database import Member, Session
from functions import chunk_list

router = Router()

@router.message(F.text.lower().startswith("созыв"))
async def cmd_call_all(message: Message):
    # Извлекаем причину (текст после переноса строки)
    parts = message.text.split("\n", maxsplit=1)
    reason = f"\n\n📝 <b>Причина:</b> {parts[1]}" if len(parts) > 1 else ""

    with Session() as session:
        # Берем всех, у кого есть user_id (для пинга по ID)
        users = session.query(Member).filter(Member.user_id.isnot(None)).all()
        
        if not users:
            return await message.reply("Никого не нашел в базе данных.")

        # Невидимый символ для «склейки» ссылок
        unv_char = "‎" 
        mentions = []

        # Группируем пользователей по 4 человека
        for chunk in chunk_list(users, 4):
            # Формируем блок 𓆩𓆪, где каждый символ и невидимые пробелы — это ссылка
            # 1-й юзер на 𓆩, 2-й на невидимый знак, 3-й на второй невидимый знак, 4-й на 𓆪
            m = f"<a href='tg://user?id={chunk[0].user_id}'>𓆩</a>"
            if len(chunk) > 1:
                m += f"<a href='tg://user?id={chunk[1].user_id}'>{unv_char}</a>"
            if len(chunk) > 2:
                m += f"<a href='tg://user?id={chunk[2].user_id}'>{unv_char}</a>"
            if len(chunk) > 3:
                m += f"<a href='tg://user?id={chunk[3].user_id}'>𓆪</a>"
            else:
                # Если в последней группе меньше 4 человек, просто закроем скобку
                m += "𓆪"
            
            mentions.append(m)

        # Собираем сообщение. Юзеры будут идти в ряд через пробел.
        header = "📢 <b>ОБЩИЙ СБОР!</b>"
        body = " ".join(mentions)
        response_text = f"{header}{reason}\n\n{body}"

        if message.reply_to_message:
            await message.reply_to_message.reply(response_text, parse_mode="HTML")
        else:
            await message.answer(response_text, parse_mode="HTML")

@router.message(F.text.lower().in_(["бот", "посылатор", "тест", "приём", "прием"]))
async def test_cmd(message: Message):
    await message.reply("А чо? А да, тут я, тут...")
    await message.answer("Всё, иди нахуй, я вроде работаю, если ответил..")
    await message.answer("Больше трёх букв не вывожу - хуй .!.")