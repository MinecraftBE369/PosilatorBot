import io
import logging
import asyncio
import html
import re
import json
import os
import time
from google import genai 
from google.genai import types, errors
from aiogram import Router, F, types as tg_types
from aiogram.filters import Command, CommandObject
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.chat_action import ChatActionSender
from aiogram.utils.keyboard import InlineKeyboardBuilder

logger = logging.getLogger(__name__)
router = Router()
client = None
PROXY_URL = "http://127.0.0.1:10809"

DATA_FILE = "gemini_chats.json"

# Оперативный кэш активных объектов чатов в ОЗУ: 
# {user_id: {"chat_id": str, "object": chat_object}}
user_ram_chats = {}

# Множество участников с активным сквозным режимом ИИ
active_ai_users = set()

# === РАБОТА С МУЛЬТИЧАТОВОЙ СТРУКТУРОЙ JSON ===

def load_gemini_data() -> dict:
    """Загружает базу мультичатов. Если файла нет — создает структуру."""
    if not os.path.exists(DATA_FILE):
        return {"active_users": [], "chats_data": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка чтения JSON: {e}")
        return {"active_users": [], "histories": {}} # совместимость

def save_gemini_data(data: dict):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        logger.error(f"Ошибка сохранения JSON: {e}")

def init_user_if_not_exists(data: dict, str_user_id: str) -> str:
    """Инициализирует структуру чатов для нового пользователя, если её нет"""
    if "chats_data" not in data:
        data["chats_data"] = {}
        
    if str_user_id not in data["chats_data"]:
        data["chats_data"][str_user_id] = {
            "current_chat_id": "chat_default",
            "threads": {
                "chat_default": {
                    "title": "💬 Основной чат",
                    "history": []
                }
            }
        }
    return data["chats_data"][str_user_id]["current_chat_id"]

def sync_active_users():
    global active_ai_users
    data = load_gemini_data()
    active_ai_users = set(data.get("active_users", []))
    logger.info(f"Загружено активных пользователей ИИ: {len(active_ai_users)}")

# === НАСТРОЙКА И ИНИЦИАЛИЗАЦИЯ ЧАТА GEMINI ===

def setup_gemini(api_key: str):
    global client
    http_options = types.HttpOptions(
        client_args={'proxy': PROXY_URL},
        async_client_args={'proxy': PROXY_URL}
    )
    client = genai.Client(api_key=api_key, http_options=http_options)
    sync_active_users()
    logger.info("Мультичатовый клиент Google GenAI запущен.")

def get_user_chat(user_id: int):
    """Возвращает активный объект чата ИИ, подгружая нужную ветку из JSON"""
    data = load_gemini_data()
    str_user_id = str(user_id)
    
    # Гарантируем наличие структуры
    current_chat_id = init_user_if_not_exists(data, str_user_id)
    save_gemini_data(data)
    
    # Если чат уже собран в ОЗУ и совпадает с текущим выбранным ID — просто отдаем его
    if user_id in user_ram_chats and user_ram_chats[user_id]["chat_id"] == current_chat_id:
        return user_ram_chats[user_id]["object"]
        
    # Иначе — воссоздаем объект чата из сохраненной в JSON истории конкретной ветки
    thread_data = data["chats_data"][str_user_id]["threads"][current_chat_id]
    
    sdk_history = []
    for msg in thread_data.get("history", []):
        sdk_history.append(
            types.Content(
                role=msg["role"],
                parts=[types.Part(text=msg["text"])]
            )
        )
        
    system_instruction = (
        "Общайся просто или даже с матом - как тебе угодно!"
        "НИКОГДА НЕ ИСПОЛЬЗУЙ Markdown!!!!!!!!!!!!!"
        "НО! Telegram-HTML теги использовать можно!!"
    )
    
    new_chat_obj = client.chats.create(
        model='gemini-2.5-flash',
        config=types.GenerateContentConfig(system_instruction=system_instruction),
        history=sdk_history if sdk_history else None
    )
    
    # Кэшируем в оперативку
    user_ram_chats[user_id] = {
        "chat_id": current_chat_id,
        "object": new_chat_obj
    }
    
    return new_chat_obj

def save_turn_to_json(user_id: int, user_prompt: str, model_response: str):
    """Сохраняет реплику строго в текущую активную ветку пользователя"""
    data = load_gemini_data()
    str_user_id = str(user_id)
    
    current_chat_id = data["chats_data"][str_user_id]["current_chat_id"]
    target_thread = data["chats_data"][str_user_id]["threads"][current_chat_id]
    
    target_thread["history"].append({"role": "user", "text": user_prompt})
    target_thread["history"].append({"role": "model", "text": model_response})
    
    save_gemini_data(data)

# === ОТПРАВКА ===

async def process_and_respond(message: tg_types.Message, prompt_text: str):
    wait_msg = await message.reply("⏳ Думаю...", parse_mode="HTML")
    
    try:
        async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
            message_parts = []
            file_id = None
            mime_type = None
            file_text = None
            media_log_label = "[Медиафайл]"
            
            if message.photo:
                file_id = message.photo[-1].file_id
                mime_type = "image/jpeg"
                media_log_label = "[Фото]"
            elif message.video:
                file_id = message.video.file_id
                mime_type = message.video.mime_type or "video/mp4"
                media_log_label = "[Видео]"
            elif message.video_note:
                file_id = message.video_note.file_id
                mime_type = "video/mp4"
                media_log_label = "[Видео-кружок]"
            elif message.audio:
                file_id = message.audio.file_id
                mime_type = message.audio.mime_type or "audio/mpeg"
                media_log_label = "[Аудиофайл]"
            elif message.voice:
                file_id = message.voice.file_id
                mime_type = message.voice.mime_type or "audio/ogg"
                media_log_label = "[Голосовое сообщение]"
            elif message.document:
                file_id = message.document.file_id
                mime_type = message.document.mime_type or "application/octet-stream"
                media_log_label = f"[Документ: {message.document.file_name}]"

            if file_id:
                file = await message.bot.get_file(file_id)
                downloaded = await message.bot.download_file(file.file_path)
                file_bytes = downloaded.getvalue()
                
                if message.document and (mime_type.startswith("text/") or "python" in mime_type or mime_type == "application/json"):
                    try:
                        file_text = file_bytes.decode('utf-8', errors='ignore')
                    except Exception:
                        message_parts.append(types.Part.from_bytes(data=file_bytes, mime_type=mime_type))
                else:
                    message_parts.append(types.Part.from_bytes(data=file_bytes, mime_type=mime_type))

            history_user_text = prompt_text if prompt_text else media_log_label
            if file_text:
                history_user_text += f"\n[Файл]:\n{file_text}"

            if prompt_text:
                message_parts.append(prompt_text)
            if file_text:
                message_parts.append(f"\n[Файл]:\n{file_text}")
                
            if not message_parts:
                message_parts.append("Опиши это")

            # Получаем чат (автоматически выберется текущий активный тред)
            chat = get_user_chat(message.from_user.id)
            
            response = await asyncio.to_thread(chat.send_message, message=message_parts)
            response_raw = response.text or "[Пустой ответ]"
            
            save_turn_to_json(message.from_user.id, history_user_text, response_raw)
            clean_response = response_raw # Используем сырой ответ без конвертации Markdown -> HTML
        
        # УМНОЕ РАЗБИЕНИЕ: собираем текст по строкам, чтобы не портить HTML-теги посреди слова
        chunks = []
        current_chunk = ""
        for line in clean_response.splitlines(keepends=True):
            if len(current_chunk) + len(line) > 4000:
                if current_chunk:
                    chunks.append(current_chunk)
                    current_chunk = line
                else:
                    # На крайний случай, если одна строка длиннее 4000 символов
                    chunks.append(line[:4000])
                    current_chunk = line[4000:]
            else:
                current_chunk += line
        if current_chunk:
            chunks.append(current_chunk)

        # Отправка готовых кусков
        for part in chunks:
            try:
                await message.reply(part, parse_mode="HTML")
            except TelegramBadRequest:
                # Жесткий фоллбек: если ИИ прислал невалидный HTML/неэкранированные символы
                plain_text = re.sub(r'<[^>]+>', '', part)
                await message.reply(plain_text, parse_mode=None)

    except errors.APIError as e:
        logger.error(f"API Error: {e}")
        await message.reply(f"⚠️ <b>Ошибка Google API:</b> <code>{html.escape(str(e.message))}</code>", parse_mode="HTML")
    except Exception as e:
        logger.error(f"Global error: {e}", exc_info=True)
        await message.reply(f"⚠️ <b>Ошибка:</b> <code>{html.escape(str(e)[:150])}</code>", parse_mode="HTML")
    finally:
        try:
            await message.bot.delete_message(chat_id=message.chat.id, message_id=wait_msg.message_id)
        except Exception:
            pass

# === ИНТЕРФЕЙС УПРАВЛЕНИЯ ЧАТАМИ (ТРЕДАМИ) ===

def build_chats_keyboard(user_id: int) -> tg_types.InlineKeyboardMarkup:
    """Генерирует меню со списком веток и кнопками управления"""
    data = load_gemini_data()
    str_user_id = str(user_id)
    init_user_if_not_exists(data, str_user_id)
    
    user_data = data["chats_data"][str_user_id]
    current_id = user_data["current_chat_id"]
    threads = user_data["threads"]
    
    builder = InlineKeyboardBuilder()
    
    # Список всех чатов в виде кнопок
    for t_id, t_info in threads.items():
        title = t_info["title"]
        # Отмечаем галочкой текущий активный чат
        if t_id == current_id:
            title = f"✅ {title}"
        builder.button(text=title, callback_data=f"gemch_set:{t_id}")
        
    builder.adjust(1) # Все чаты идут в один столбец
    
    # Кнопки управления внизу
    builder.row(
        tg_types.InlineKeyboardButton(text="➕ Новый чат", callback_data="gemch_new"),
        tg_types.InlineKeyboardButton(text="🗑️ Удалить этот чат", callback_data="gemch_del")
    )
    return builder.as_markup()

@router.message(Command("chats"))
async def cmd_list_chats(message: tg_types.Message):
    """Показывает менеджер управления чатами ИИ"""
    data = load_gemini_data()
    str_user_id = str(message.from_user.id)
    init_user_if_not_exists(data, str_user_id)
    
    current_id = data["chats_data"][str_user_id]["current_chat_id"]
    current_title = data["chats_data"][str_user_id]["threads"][current_id]["title"]
    
    text = (
        f"🗂️ <b>Управление твоими диалогами Gemini</b>\n\n"
        f"Текущий активный чат: <b>{current_title}</b>\n"
        f"Все сообщения будут записываться именно в него. "
        f"Выбери любой чат ниже для переключения или создай новый:"
    )
    await message.reply(text, reply_markup=build_chats_keyboard(message.from_user.id), parse_mode="HTML")

@router.message(Command("new_chat"))
async def cmd_new_chat(message: tg_types.Message, command: CommandObject):
    """Создание нового чата командой: /new_chat Название проекта"""
    user_id = message.from_user.id
    str_user_id = str(user_id)
    
    # Определяем название чата
    title = command.args.strip() if command.args else f"💬 Чат #{int(time.time()) % 10000}"
    if len(title) > 30:
        title = title[:27] + "..."
        
    new_id = f"chat_{int(time.time() * 1000)}"
    
    data = load_gemini_data()
    init_user_if_not_exists(data, str_user_id)
    
    # Добавляем тред и переключаем на него
    data["chats_data"][str_user_id]["threads"][new_id] = {"title": title, "history": []}
    data["chats_data"][str_user_id]["current_chat_id"] = new_id
    save_gemini_data(data)
    
    # Инвалидируем ОЗУ кэш, чтобы при следующем запросе создался свежий объект ИИ
    user_ram_chats.pop(user_id, None)
    
    await message.reply(f"🚀 Создан новый активный чат: <b>{html.escape(title)}</b>", parse_mode="HTML")

# === ОБРАБОТКА НАЖАТИЙ НА ИНЛАЙН КНОПКИ (CALLBACKS) ===

@router.callback_query(F.data.startswith("gemch_set:"))
async def callback_switch_chat(callback: tg_types.CallbackQuery):
    """Переключение на выбранный из списка чат"""
    target_chat_id = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    str_user_id = str(user_id)
    
    data = load_gemini_data()
    if str_user_id in data["chats_data"] and target_chat_id in data["chats_data"][str_user_id]["threads"]:
        data["chats_data"][str_user_id]["current_chat_id"] = target_chat_id
        save_gemini_data(data)
        
        # Сбрасываем кэш в RAM для перепривязки объекта ИИ
        user_ram_chats.pop(user_id, None)
        
        current_title = data["chats_data"][str_user_id]["threads"][target_chat_id]["title"]
        await callback.answer(f"Переключено на: {current_title}")
        
        # Обновляем интерфейс
        text = (
            f"🗂️ <b>Управление твоими диалогами Gemini</b>\n\n"
            f"Текущий активный чат: <b>{current_title}</b>\n"
            f"Выбери любой чат ниже для переключения или создай новый:"
        )
        try:
            await callback.message.edit_text(text, reply_markup=build_chats_keyboard(user_id), parse_mode="HTML")
        except TelegramBadRequest:
            pass
    else:
        await callback.answer("Чат не найден.", show_alert=True)

@router.callback_query(F.data == "gemch_new")
async def callback_create_chat(callback: tg_types.CallbackQuery):
    """Создание нового чата кнопкой из инлайн-интерфейса"""
    user_id = callback.from_user.id
    str_user_id = str(user_id)
    
    new_id = f"chat_{int(time.time() * 1000)}"
    title = f"💬 Чат #{int(time.time()) % 10000}"
    
    data = load_gemini_data()
    init_user_if_not_exists(data, str_user_id)
    
    data["chats_data"][str_user_id]["threads"][new_id] = {"title": title, "history": []}
    data["chats_data"][str_user_id]["current_chat_id"] = new_id
    save_gemini_data(data)
    
    user_ram_chats.pop(user_id, None)
    
    await callback.answer(f"Создан чат: {title}")
    
    text = (
        f"🗂️ <b>Управление твоими диалогами Gemini</b>\n\n"
        f"Текущий активный чат: <b>{title}</b>\n"
        f"Выбери любой чат ниже для переключения или создай новый:"
    )
    await callback.message.edit_text(text, reply_markup=build_chats_keyboard(user_id), parse_mode="HTML")

@router.callback_query(F.data == "gemch_del")
async def callback_delete_chat(callback: tg_types.CallbackQuery):
    """Удаление текущего выбранного чата"""
    user_id = callback.from_user.id
    str_user_id = str(user_id)
    
    data = load_gemini_data()
    init_user_if_not_exists(data, str_user_id)
    
    user_data = data["chats_data"][str_user_id]
    current_id = user_data["current_chat_id"]
    threads = user_data["threads"]
    
    if len(threads) <= 1:
        await callback.answer("⚠️ Нельзя удалить единственный чат!", show_alert=True)
        return
        
    # Удаляем тред
    deleted_title = threads[current_id]["title"]
    threads.pop(current_id)
    
    # Назначаем новым активным первый попавшийся тред из оставшихся
    remaining_id = list(threads.keys())[0]
    user_data["current_chat_id"] = remaining_id
    save_gemini_data(data)
    
    # Чистим кэш ОЗУ
    user_ram_chats.pop(user_id, None)
    
    await callback.answer(f"Удален чат: {deleted_title}")
    
    new_title = threads[remaining_id]["title"]
    text = (
        f"🗂️ <b>Управление твоими диалогами Gemini</b>\n\n"
        f"Текущий активный чат: <b>{new_title}</b>\n"
        f"Выбери любой чат ниже для переключения или создай новый:"
    )
    await callback.message.edit_text(text, reply_markup=build_chats_keyboard(user_id), parse_mode="HTML")

# === БАЗОВЫЙ ВКЛ/ВЫКЛ РЕЖИМА ИИ ДЛЯ ЮЗЕРА ===

@router.message(Command("gemini_on"))
async def cmd_gemini_on(message: tg_types.Message):
    user_id = message.from_user.id
    active_ai_users.add(user_id)
    
    data = load_gemini_data()
    if "active_users" not in data:
        data["active_users"] = []
    if user_id not in data["active_users"]:
        data["active_users"].append(user_id)
    save_gemini_data(data)
    
    await message.reply(
        f"🤖 <b>Режим сквозной нейросети включен!</b>\n"
        f"Все твои сообщения автоматически отправляются в ИИ.\n"
        f"Управление ветками: /chats\n"
        f"Выключить режим: /gemini_off", 
        parse_mode="HTML"
    )

@router.message(Command("gemini_off"))
async def cmd_gemini_off(message: tg_types.Message):
    user_id = message.from_user.id
    active_ai_users.discard(user_id)
    
    data = load_gemini_data()
    if "active_users" in data and user_id in data["active_users"]:
        data["active_users"].remove(user_id)
    save_gemini_data(data)
    
    await message.reply(
        "💤 <b>Режим нейросети выключен.</b>\nСообщения обрабатываются ботом как обычно.", 
        parse_mode="HTML"
    )

# === СИСТЕМНЫЕ КОМАНДЫ ===

@router.message(Command("del_kb"))
async def cmd_del_kb(message: tg_types.Message):
    """Глобальная команда для принудительного удаления Reply-клавиатуры из клиента пользователя"""
    await message.reply(
        "🗑️ <b>Нижняя Reply-клавиатура успешно удалена из вашего интерфейса!</b>",
        reply_markup=tg_types.ReplyKeyboardRemove(),
        parse_mode="HTML"
    )

# === ПЕРЕХВАТЧИКИ СООБЩЕНИЙ ===

@router.message(F.text.startswith('/gemini ') | F.caption.startswith('/gemini '))
async def handle_explicit_gemini(message: tg_types.Message):
    raw_text = message.text or message.caption or ""
    prompt = raw_text.split('/gemini', 1)[-1].strip()
    await process_and_respond(message, prompt)

@router.message(lambda msg: msg.from_user.id in active_ai_users and not (msg.text or msg.caption or "").startswith("/"))
async def handle_continuous_ai(message: tg_types.Message):
    prompt = message.text or message.caption or ""
    await process_and_respond(message, prompt)