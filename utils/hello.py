from aiogram import Router, F
from aiogram.types import Message
from data.database import Session, Member
from keyboards import inline_keyboards as inline_kb
from config import MAIN_ADMIN_ID, DEVELOPER_ID # Импортируем наши ID

router = Router()

@router.message(F.text == "test")#F.new_chat_members
async def send_hello_event(message: Message):
    with Session() as session:
        # Ищем админа и разраба по ID из конфига
        # Используем .filter_by(id=...), как у тебя в базе
        saury = session.query(Member).filter_by(id=DEVELOPER_ID).first()

        # Проверка на случай, если их еще нет в БД (чтобы бот не выдал ошибку)
        saury_name = saury.first_name if saury else "Saury"

        text = (
            "Привет! Я — персональный бот этой группы. \n"
            "Мои команды: <code>!phelp</code>\n\n"
            f"Админов тут можно посмотреть по команде «<code>Админы</code>» или «<code>Кто админ</code>»\n\n"
            "Здесь можно общаться на любые темы — не стесняйтесь!\n\n"
            "❗ <b>Важное правило:</b>\n\n"
            "Если хочешь избежать «по шапке», прячь любые спойлеры под скрытый текст\n"
            "или сразу пиши предупреждение, что в сообщении есть спойлеры.\n\n"
            "Берегите друг друга и общайтесь с уважением! 👊\n"
            f"<tg-spoiler>P.S. Разработчик этого бота — {saury_name}, "
            "к нему в профиль можешь перейти по кнопке ниже</tg-spoiler>"
        )
        
        await message.reply(
            text=text,
            parse_mode='HTML',
            reply_markup=inline_kb.author_kb,  
        )