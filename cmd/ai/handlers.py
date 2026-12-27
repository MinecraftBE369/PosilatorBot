"""Хендлеры команд, кнопок и входящих сообщений."""

import html
import logging
import time

from aiogram import F, Router, types as tg_types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject

from .chat import (
    build_chats_keyboard, cancel_rephrase, draw_and_respond,
    process_and_respond, retry_rephrased
)
from .core import (
    active_ai_users, init_user_if_not_exists, load_gemini_data,
    save_gemini_data, schedule_album_processing, user_ram_chats
)

logger = logging.getLogger(__name__)
router = Router()

# Типы сообщений, которые имеет смысл отправлять в ИИ
AI_CONTENT_TYPES = {
    "text", "photo", "video", "video_note", "audio", "voice",
    "document", "animation",
}


def create_chat(user_id: int, title: str):
    """Создаёт новую ветку и делает её активной."""
    str_user_id = str(user_id)
    new_id = f"chat_{int(time.time() * 1000)}"
    data = load_gemini_data()
    init_user_if_not_exists(data, str_user_id)
    user_data = data["chats_data"][str_user_id]
    user_data["threads"][new_id] = {"title": title, "history": []}
    user_data["current_chat_id"] = new_id
    save_gemini_data(data)
    user_ram_chats.pop(user_id, None)


def default_title() -> str:
    return f"💬 Чат #{int(time.time()) % 10000}"


def menu_text(title: str) -> str:
    return (
        "🗂️ <b>Управление твоими диалогами Gemini</b>\n\n"
        f"Текущий активный чат: <b>{html.escape(title)}</b>\n"
        "Все сообщения будут записываться именно в него. "
        "Выбери любой чат ниже для переключения или создай новый:"
    )


async def update_menu(callback: tg_types.CallbackQuery, title: str):
    try:
        await callback.message.edit_text(
            menu_text(title),
            reply_markup=build_chats_keyboard(callback.from_user.id),
            parse_mode="HTML",
        )
    except TelegramBadRequest as e:
        # Например, "message is not modified"
        logger.debug("Меню не обновлено: %s", e)


# === КОМАНДЫ УПРАВЛЕНИЯ ЧАТАМИ ===

@router.message(Command("chats"))
async def cmd_list_chats(message: tg_types.Message):
    data = load_gemini_data()
    str_user_id = str(message.from_user.id)
    current_id = init_user_if_not_exists(data, str_user_id)
    save_gemini_data(data)
    title = data["chats_data"][str_user_id]["threads"][current_id]["title"]
    await message.reply(
        menu_text(title),
        reply_markup=build_chats_keyboard(message.from_user.id),
        parse_mode="HTML",
    )


@router.message(Command("new_chat"))
async def cmd_new_chat(message: tg_types.Message, command: CommandObject):
    title = (command.args or "").strip() or default_title()
    if len(title) > 30:
        title = title[:27] + "..."
    create_chat(message.from_user.id, title)
    await message.reply(
        f"🚀 Создан новый активный чат: <b>{html.escape(title)}</b>",
        parse_mode="HTML",
    )


# === CALLBACK-ХЕНДЛЕРЫ ===

@router.callback_query(F.data.startswith("gemch_set:"))
async def callback_switch_chat(callback: tg_types.CallbackQuery):
    target_id = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    data = load_gemini_data()
    user_data = data.get("chats_data", {}).get(str(user_id))
    if not user_data or target_id not in user_data["threads"]:
        await callback.answer("Чат не найден.", show_alert=True)
        return

    user_data["current_chat_id"] = target_id
    save_gemini_data(data)
    user_ram_chats.pop(user_id, None)
    title = user_data["threads"][target_id]["title"]
    await callback.answer(f"Переключено на: {title}")
    await update_menu(callback, title)


@router.callback_query(F.data == "gemch_new")
async def callback_create_chat(callback: tg_types.CallbackQuery):
    title = default_title()
    create_chat(callback.from_user.id, title)
    await callback.answer(f"Создан чат: {title}")
    await update_menu(callback, title)


@router.callback_query(F.data == "gemch_del")
async def callback_delete_chat(callback: tg_types.CallbackQuery):
    user_id = callback.from_user.id
    str_user_id = str(user_id)
    data = load_gemini_data()
    current_id = init_user_if_not_exists(data, str_user_id)
    user_data = data["chats_data"][str_user_id]
    threads = user_data["threads"]
    if len(threads) <= 1:
        await callback.answer(
            "⚠️ Нельзя удалить единственный чат!", show_alert=True
        )
        return

    deleted_title = threads.pop(current_id)["title"]
    remaining_id = next(iter(threads))
    user_data["current_chat_id"] = remaining_id
    save_gemini_data(data)
    user_ram_chats.pop(user_id, None)
    await callback.answer(f"Удален чат: {deleted_title}")
    await update_menu(callback, threads[remaining_id]["title"])


@router.callback_query(F.data.startswith("rephrase_yes:"))
async def callback_rephrase_yes(callback: tg_types.CallbackQuery):
    token = callback.data.split(":", 1)[1]
    await retry_rephrased(callback, token)


@router.callback_query(F.data.startswith("rephrase_no:"))
async def callback_rephrase_no(callback: tg_types.CallbackQuery):
    token = callback.data.split(":", 1)[1]
    await cancel_rephrase(callback, token)


# === ВКЛ/ВЫКЛ РЕЖИМА ИИ ===

@router.message(Command("gemini_on"))
async def cmd_gemini_on(message: tg_types.Message):
    user_id = message.from_user.id
    active_ai_users.add(user_id)
    data = load_gemini_data()
    active_users = data.setdefault("active_users", [])
    if user_id not in active_users:
        active_users.append(user_id)
    save_gemini_data(data)
    await message.reply(
        "🤖 <b>Режим сквозной нейросети включен!</b>\n"
        "Все твои сообщения автоматически отправляются в ИИ.\n"
        "Управление ветками: /chats\n"
        "Выключить режим: /gemini_off",
        parse_mode="HTML",
    )


@router.message(Command("gemini_off"))
async def cmd_gemini_off(message: tg_types.Message):
    user_id = message.from_user.id
    active_ai_users.discard(user_id)
    data = load_gemini_data()
    if user_id in data.get("active_users", []):
        data["active_users"].remove(user_id)
    save_gemini_data(data)
    await message.reply(
        "💤 <b>Режим нейросети выключен.</b>\n"
        "Сообщения обрабатываются ботом как обычно.",
        parse_mode="HTML",
    )


# === СИСТЕМНЫЕ КОМАНДЫ ===

@router.message(Command("del_kb"))
async def cmd_del_kb(message: tg_types.Message):
    await message.reply(
        "🗑️ <b>Нижняя Reply-клавиатура успешно удалена "
        "из вашего интерфейса!</b>",
        reply_markup=tg_types.ReplyKeyboardRemove(),
        parse_mode="HTML",
    )


# === ПЕРЕХВАТЧИКИ СООБЩЕНИЙ (С ПОДДЕРЖКОЙ АЛЬБОМОВ) ===

# Прямое рисование: без ключевых слов и без решения модели
@router.message(Command("draw"))
async def handle_draw(message: tg_types.Message, command: CommandObject):
    if message.media_group_id:
        await schedule_album_processing(message)
        return

    prompt = (command.args or "").strip()
    await draw_and_respond([message], prompt)


# Command проверяет и text, и caption, пробел после команды не нужен
@router.message(Command("gemini"))
async def handle_explicit_gemini(
    message: tg_types.Message, command: CommandObject
):
    if message.media_group_id:
        await schedule_album_processing(message)
        return

    prompt = (command.args or "").strip()
    if message.text and not prompt:
        await message.reply(
            "Напиши вопрос после /gemini "
            "или отправь файл с этой командой в подписи."
        )
        return
    await process_and_respond(message, prompt, save_history=False)


# Все части альбома, кроме той, что с /gemini (её ловит хендлер выше).
# Без режима ИИ забираем только части без подписи: вдруг это /gemini-альбом
@router.message(
    F.media_group_id,
    lambda m: not (m.caption or "").startswith("/")
    and (not m.caption or m.from_user.id in active_ai_users),
)
async def handle_album_part(message: tg_types.Message):
    await schedule_album_processing(message)


@router.message(
    F.content_type.in_(AI_CONTENT_TYPES),
    lambda m: m.from_user.id in active_ai_users
    and not (m.text or m.caption or "").startswith("/"),
)
async def handle_continuous_ai(message: tg_types.Message):
    prompt = message.text or message.caption or ""
    await process_and_respond(message, prompt, save_history=True)