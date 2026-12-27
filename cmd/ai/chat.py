import asyncio
import html
import logging
import re
import uuid
from collections import defaultdict

from aiogram import types as tg_types
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.chat_action import ChatActionSender
from aiogram.utils.keyboard import InlineKeyboardBuilder
from google.genai import types as genai_types

from . import core
from .core import (
    build_chat_config, get_user_chat, init_user_if_not_exists,
    load_gemini_data, save_turn_to_json, user_ram_chats
)
from .images import (
    ContentBlocked, draw_with_flux, error_text, generate_image,
    is_draw_request, rephrase_prompt
)
from keyboards.inline_keyboards import rephrase_keyboard

logger = logging.getLogger(__name__)

DEFAULT_PROMPT = "Опиши это"
MESSAGE_LIMIT = 4000
PICTURE_CAPTION = "🎨 вот готовая картинка!"
MAX_FILE_SIZE = 20 * 1024 * 1024  # лимит скачивания через Bot API

TEXT_MIME_TYPES = {
    "application/json", "application/javascript", "application/xml",
    "application/x-yaml", "application/x-sh", "application/sql",
}
TEXT_EXTENSIONS = (
    ".py", ".js", ".ts", ".json", ".txt", ".md", ".csv", ".log", ".yml",
    ".yaml", ".toml", ".ini", ".cfg", ".xml", ".html", ".css", ".sql",
    ".sh", ".bat", ".c", ".h", ".cpp", ".cs", ".java", ".go", ".rs",
    ".php",
)

# Только теги, которые понимает Telegram: остальные "<...>" (например,
# в коде) вырезать нельзя
TELEGRAM_TAG_RE = re.compile(
    r"</?(?:b|strong|i|em|u|ins|s|strike|del|a|code|pre|blockquote|"
    r"tg-spoiler|tg-emoji|span)(?:\s[^<>]*)?>"
)

# Запросы одного пользователя идут по очереди, чтобы история не путалась
user_locks = defaultdict(asyncio.Lock)


def get_attachment(message: tg_types.Message):
    """Возвращает (файл, mime_type, подпись для истории) или None."""
    if message.photo:
        return message.photo[-1], "image/jpeg", "[Фото]"
    if message.video:
        mime_type = message.video.mime_type or "video/mp4"
        return message.video, mime_type, "[Видео]"
    if message.video_note:
        return message.video_note, "video/mp4", "[Видео-кружок]"
    if message.audio:
        mime_type = message.audio.mime_type or "audio/mpeg"
        return message.audio, mime_type, "[Аудиофайл]"
    if message.voice:
        mime_type = message.voice.mime_type or "audio/ogg"
        return message.voice, mime_type, "[Голосовое сообщение]"
    if message.document:
        mime_type = message.document.mime_type or "application/octet-stream"
        label = f"[Документ: {message.document.file_name}]"
        return message.document, mime_type, label
    return None


def is_text_document(message: tg_types.Message, mime_type: str) -> bool:
    if not message.document:
        return False
    file_name = (message.document.file_name or "").lower()
    return (
        mime_type.startswith("text/")
        or "python" in mime_type
        or mime_type in TEXT_MIME_TYPES
        or file_name.endswith(TEXT_EXTENSIONS)
    )


async def build_request(messages: list, prompt_text: str):
    """Собирает части запроса для Gemini и текст для истории."""
    parts = []
    labels = []
    file_texts = []

    for message in messages:
        attachment = get_attachment(message)
        if attachment is None:
            continue
        media, mime_type, label = attachment
        labels.append(label)

        if (media.file_size or 0) > MAX_FILE_SIZE:
            raise ValueError("Файл больше 20 МБ, бот не может его скачать")

        file = await message.bot.get_file(media.file_id)
        downloaded = await message.bot.download_file(file.file_path)
        file_bytes = downloaded.getvalue()

        if is_text_document(message, mime_type):
            content = file_bytes.decode("utf-8", errors="replace")
            file_texts.append(
                f"[Файл {message.document.file_name}]:\n{content}"
            )
        else:
            parts.append(genai_types.Part.from_bytes(
                data=file_bytes, mime_type=mime_type
            ))

    prompt = prompt_text or DEFAULT_PROMPT
    parts.append(prompt)
    parts.extend(file_texts)

    # Пометки о вложениях, чтобы в памяти было видно, что присылали
    history_text = "\n".join([" ".join(labels + [prompt])] + file_texts)
    return parts, history_text


def split_text(text: str, limit: int = MESSAGE_LIMIT) -> list:
    """Режет длинный ответ на куски, по возможности по переносам строк."""
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit) + 1 or limit
        chunks.append(text[:cut])
        text = text[cut:]
    chunks.append(text)
    return [chunk for chunk in chunks if chunk.strip()]


async def send_answer(message: tg_types.Message, text: str):
    for part in split_text(text):
        try:
            await message.reply(part, parse_mode="HTML")
        except TelegramBadRequest:
            # Кривая разметка: отправляем простым текстом
            plain_text = html.unescape(TELEGRAM_TAG_RE.sub("", part))
            await message.reply(plain_text, parse_mode=None)


# Запросы, которые фильтр не пропустил, ждут ответа «Да» или «Нет»
pending_rephrase = {}


async def send_picture(message, data: bytes, mime_type: str):
    extension = "png" if mime_type == "image/png" else "jpg"
    await message.reply_photo(
        tg_types.BufferedInputFile(data, filename=f"image.{extension}"),
        caption=PICTURE_CAPTION,
        parse_mode=None,
    )


async def send_image(
    message: tg_types.Message, prompt: str, photos: list = ()
):
    """Рисует картинку по описанию и отправляет ответом на сообщение."""
    try:
        data, mime_type = await asyncio.to_thread(
            generate_image, core.client, prompt, photos
        )
    except ContentBlocked as blocked:
        await offer_rephrase(message, blocked.prompt)
        return
    await send_picture(message, data, mime_type)


async def offer_rephrase(message: tg_types.Message, prompt: str):
    """Предлагает переформулировать запрос, который не прошёл фильтр."""
    ru, en = await asyncio.to_thread(
        rephrase_prompt, core.client, prompt
    )
    if not en:
        await message.reply(
            "🚫 Этот запрос не получится нарисовать даже в безопасной "
            "формулировке. Попробуй другой."
        )
        return

    token = uuid.uuid4().hex[:8]
    pending_rephrase[token] = {
        "user_id": message.from_user.id, "prompt": en, "ru": ru
    }
    await message.reply(
        "🚫 Картинку не пропустил фильтр. Нарисовать по безопасной "
        "формулировке?\n\n"
        f"<b>Вариант:</b> {html.escape(ru[:800])}",
        reply_markup=rephrase_keyboard(token),
        parse_mode="HTML",
    )


def take_pending(token: str, user_id: int):
    """Достаёт ожидающий запрос, только если это его автор."""
    entry = pending_rephrase.get(token)
    if entry is None or entry["user_id"] != user_id:
        return None
    return pending_rephrase.pop(token)


async def remove_keyboard(message):
    try:
        await message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest as e:
        logger.debug("Не удалось убрать кнопки: %s", e)


async def retry_rephrased(callback: tg_types.CallbackQuery, token: str):
    entry = take_pending(token, callback.from_user.id)
    if entry is None:
        await callback.answer("Этот запрос уже неактуален.", show_alert=True)
        return

    await callback.answer("Рисую...")
    await remove_keyboard(callback.message)
    try:
        data, mime_type = await asyncio.to_thread(
            draw_with_flux, entry["prompt"]
        )
    except ContentBlocked:
        await callback.message.reply(
            "🚫 И переформулированный запрос не прошёл фильтр. "
            "Попробуй другой."
        )
        return
    except Exception as e:
        await report_error(callback.message, e)
        return
    await send_picture(callback.message, data, mime_type)


async def cancel_rephrase(callback: tg_types.CallbackQuery, token: str):
    if take_pending(token, callback.from_user.id) is None:
        await callback.answer("Этот запрос уже неактуален.", show_alert=True)
        return
    await callback.answer("Ок, не рисую")
    await remove_keyboard(callback.message)


def image_note(prompt: str) -> str:
    """Пометка для истории вместо самой картинки."""
    return f"(Я отправил пользователю картинку по описанию: {prompt})"


async def draw_and_respond(messages: list, prompt: str):
    """Команда /draw: сразу рисуем, без текстовой модели и памяти.

    messages: одно сообщение или части альбома; фото из них служат
    основой для рисунка.
    """
    message = messages[0]

    # Всё, что можно приложить, кроме фото, не принимаем
    if any(get_attachment(m) and not m.photo for m in messages):
        await message.reply("К /draw можно прикладывать только фото.")
        return
    if not prompt:
        await message.reply("Напиши, что нарисовать: /draw кот в космосе")
        return

    wait_msg = None
    try:
        wait_msg = await message.reply("🎨 Рисую...")
        async with ChatActionSender.upload_photo(
            bot=message.bot, chat_id=message.chat.id
        ):
            async with user_locks[message.from_user.id]:
                photos = []
                for part in messages:
                    if part.photo:
                        downloaded = await part.bot.download(part.photo[-1])
                        photos.append(downloaded.getvalue())
                await send_image(message, prompt, photos)
    except Exception as e:
        await report_error(message, e)
    finally:
        await delete_quietly(wait_msg)


async def report_error(message: tg_types.Message, error: Exception):
    logger.error("Ошибка при ответе ИИ: %s", error, exc_info=error)
    await message.reply(error_text(error), parse_mode="HTML")


async def delete_quietly(message):
    if message is None:
        return
    try:
        await message.delete()
    except Exception as e:
        logger.debug("Не удалось удалить заглушку: %s", e)


async def respond(messages: list, prompt_text: str, save_history: bool):
    """Общая логика для одиночных сообщений и альбомов."""
    first_msg = messages[0]
    user_id = first_msg.from_user.id
    wait_msg = None

    try:
        wait_msg = await first_msg.reply("⏳ Думаю...")
        async with ChatActionSender.typing(
            bot=first_msg.bot, chat_id=first_msg.chat.id
        ):
            async with user_locks[user_id]:
                parts, history_text = await build_request(
                    messages, prompt_text
                )
                chat, chat_id = get_user_chat(
                    user_id, use_history=save_history
                )
                # Ключевое слово ("нарисуй...") гарантирует картинку,
                # а описание модель составит с учётом истории
                has_files = any(get_attachment(m) for m in messages)
                force_image = not has_files and is_draw_request(prompt_text)
                response = await asyncio.to_thread(
                    chat.send_message,
                    message=parts,
                    config=build_chat_config(force_image),
                )

                calls = response.function_calls
                if calls:
                    # Чат ждал бы результат функции, поэтому пересоздаём
                    # его в следующий раз из текстовой истории
                    user_ram_chats.pop(user_id, None)
                    args = calls[0].args or {}
                    image_prompt = args.get("prompt") or prompt_text
                    await send_image(first_msg, image_prompt)
                    answer = None
                    note = image_note(image_prompt)
                else:
                    answer = response.text or "[Пустой ответ]"
                    note = answer
                if save_history:
                    save_turn_to_json(user_id, chat_id, history_text, note)

        if answer is not None:
            await send_answer(first_msg, answer)

    except Exception as e:
        await report_error(first_msg, e)
    finally:
        await delete_quietly(wait_msg)


async def process_and_respond(
    message: tg_types.Message, prompt_text: str, save_history: bool = True
):
    await respond([message], prompt_text, save_history)


async def process_album_and_respond(
    messages: list, prompt_text: str, save_history: bool = True
):
    """Обрабатывает альбом из нескольких фото/файлов."""
    await respond(messages, prompt_text, save_history)


def build_chats_keyboard(user_id: int) -> tg_types.InlineKeyboardMarkup:
    data = load_gemini_data()
    str_user_id = str(user_id)
    current_id = init_user_if_not_exists(data, str_user_id)
    threads = data["chats_data"][str_user_id]["threads"]

    builder = InlineKeyboardBuilder()
    for thread_id, thread in threads.items():
        title = thread["title"]
        if thread_id == current_id:
            title = f"✅ {title}"
        builder.button(text=title, callback_data=f"gemch_set:{thread_id}")
    builder.adjust(1)
    builder.row(
        tg_types.InlineKeyboardButton(
            text="➕ Новый чат", callback_data="gemch_new"
        ),
        tg_types.InlineKeyboardButton(
            text="🗑️ Удалить этот чат", callback_data="gemch_del"
        ),
    )
    return builder.as_markup()