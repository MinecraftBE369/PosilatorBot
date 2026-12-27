from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


# main_kb = ReplyKeyboardMarkup(
#     keyboard=[
#         [KeyboardButton(text = "📡 Связь"), KeyboardButton(text = "🎞 Медиа")],
#         [KeyboardButton(text = "⌚ Дата и время"), KeyboardButton(text = "📚 Команды бота")],
#     ],
#     resize_keyboard=True,
#     input_field_placeholder="Выберите пункт меню.",
# )

author_kb = InlineKeyboardMarkup(
    inline_keyboard=[ # Исправлено на inline_keyboard
        [
            InlineKeyboardButton(
                text="Автор этого бота",
                url='https://t.me/Saury369',
                icon_custom_emoji_id='6325682031741109665',
                style='primary'
            )
        ]
    ]
)

def rephrase_keyboard(token: str) -> InlineKeyboardMarkup:
    """Кнопки «Да» и «Нет» под предложением переформулировать запрос."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Да", callback_data=f"rephrase_yes:{token}")
    builder.button(text="Нет", callback_data=f"rephrase_no:{token}")
    builder.adjust(2)
    return builder.as_markup()