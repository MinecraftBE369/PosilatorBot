import asyncio

from aiogram import Router, F
from aiogram.types import Message

router = Router()

@router.message(F.new_chat_members)
async def send_hello_event(message: Message):
    await message.reply_sticker("CAACAgIAAyEFAASDJ54NAAECSrxrL_NF5dkmE_hOtg3YOG4mPrk0rwACcW0AAlvTsErbaHz3CTZDCz0E")

    await asyncio.sleep(1)

    text = (
        "Привет!\n"
        "Мои команды: <code>p!help</code>\n\n"
        f"Админов тут можно посмотреть по команде «<code>p!Админы</code>»\n\n"
        "Здесь можно общаться на любые темы — не стесняйтесь!\n\n"
        "❗ <b>Важное правило:</b>\n\n"
        "Если не хочешь получить по шапке, прячь любые спойлеры под скрытый текст\n"
        "или сразу пиши предупреждение, что в сообщении есть спойлеры."
    )

    await message.reply(
        text=text,
        parse_mode='HTML',
        disable_web_page_preview=True
    )