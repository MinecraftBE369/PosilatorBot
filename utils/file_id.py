from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage

router = Router()

class FileStates(StatesGroup):
    file_id = State()

@router.message(Command("file_id"))
async def command_file_id(message: Message, state: FSMContext):
    await message.reply("Отправь мне файл и я отправлю его id \n\nВиды файлов: photo, video, gif, sticker, custom emoji")
    await state.set_state(FileStates.file_id)

@router.message(FileStates.file_id)
async def process_file_id(message: Message, state: FSMContext):
    # --- ОТЛАДКА В КОНСОЛЬ ---
    print(f"--- Новое сообщение для проверки ID ---")
    print(f"Текст: {message.text or message.caption}")
    print(f"Тип контента: {message.content_type}")
    if message.entities:
        print(f"Entities: {[e.type for e in message.entities]}")
    # -------------------------

    file_id = None
    file_type = ""
    file_unique_id = None

    # 1. Сначала проверяем Custom Emoji в тексте (Entities)
    if message.entities:
        for entity in message.entities:
            if entity.type == "custom_emoji":
                file_id = entity.custom_emoji_id
                file_type = "Custom Emoji (из текста)"
                break

    # 2. Если в тексте не нашли, проверяем медиа-поля
    if not file_id:
        if message.photo:
            photo = message.photo[-1]
            file_id, file_unique_id, file_type = photo.file_id, photo.file_unique_id, "Photo"
        elif message.video:
            file_id, file_unique_id, file_type = message.video.file_id, message.video.file_unique_id, "Video"
        elif message.animation:
            file_id, file_unique_id, file_type = message.animation.file_id, message.animation.file_unique_id, "GIF"
        elif message.sticker:
            if message.sticker.custom_emoji_id:
                file_id = message.sticker.custom_emoji_id
                file_type = "Custom Emoji (Sticker)"
            else:
                file_id, file_unique_id, file_type = message.sticker.file_id, message.sticker.file_unique_id, "Sticker"
        elif message.dice: # Для игровых автоматов, кубиков и т.д.
            file_type = f"Dice ({message.dice.emoji})"
            await message.reply(f"🎰 Это спец-эмодзи (Dice). У них нет file_id, они отправляются методом send_dice.")
            await state.clear()
            return

    # 3. Если ничего не нашли (просто текст или обычный смайл)
    if not file_id:
        if message.text:
            await message.reply(f"❓ Ты отправил просто текст: <code>{message.text}</code>\nУ обычных эмодзи нет ID, они считаются текстом.")
        else:
            await message.reply("❌ Я не смог найти ID в этом сообщении. Отправь фото, видео, файл или Premium-эмодзи.")
        return

    # Формируем ответ
    response_text = f"✅ Тип: <b>{file_type}</b>\n"
    response_text += f"ID: <code>{file_id}</code>"
    if file_unique_id:
        response_text += f"\nUnique ID: <code>{file_unique_id}</code>"

    await message.reply(response_text, parse_mode='HTML')
    await state.clear()