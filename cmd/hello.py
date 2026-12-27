import asyncio

from aiogram import Router, F
from aiogram.types import Message
# from data.database import get_session, Member
from keyboards import inline_keyboards as inline_kb
# from config import MAIN_ADMIN_ID, DEVELOPER_ID

router = Router()

@router.message(F.new_chat_members)
async def send_hello_event(message: Message):
    await message.reply_sticker("CAACAgIAAyEFAASDJ54NAAECSrxrL_NF5dkmE_hOtg3YOG4mPrk0rwACcW0AAlvTsErbaHz3CTZDCz0E")

    await asyncio.sleep(1)

    # session = get_session()
    try:
        # saury = session.query(Member).filter_by(id=DEVELOPER_ID).first()
        # saury_name = saury.first_name if saury else "Saury"

        text = (
            "Привет!\n"
            "Мои команды: <code>p!help</code>\n\n"
            f"Админов тут можно посмотреть по команде «<code>Админы</code>» или «<code>Кто админ</code>»\n\n"
            "Здесь можно общаться на любые темы — не стесняйтесь!\n\n"
            "❗ <b>Важное правило:</b>\n\n"
            "Если хочешь избежать «по шапке», прячь любые спойлеры под скрытый текст\n"
            "или сразу пиши предупреждение, что в сообщении есть спойлеры.\n\n"
            f"<tg-spoiler>P.S. Разработчик этого бота — " #{saury_name}, "
            "к нему в профиль можешь перейти по кнопке ниже</tg-spoiler>"
        )

        await message.reply(
            text=text,
            parse_mode='HTML',
            reply_markup=inline_kb.author_kb,
        )
    finally:
        # session.close()
        await message.reply("БД в говно")