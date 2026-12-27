from aiogram import Router, F
from aiogram.types import Message

router = Router()

@router.message(F.text.lower() == "пинг")
async def cmd_ping(message: Message):
    await message.reply("ПОНГ!")

@router.message(F.text.lower().in_(["бот", "посылатор", "тест", "приём", "прием"]))
async def test_cmd(message: Message):
    await message.reply("А чо? А да, тут я, тут...") # хвхвхв, я сам не помню как это должно читаться и что я подрухомивал
    await message.answer("Всё, иди нахуй, я вроде работаю, если ответил..")
    await message.answer("Больше трёх букв не вывожу - хуй .!.")