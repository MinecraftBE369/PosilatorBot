import asyncio
import json
import logging
import os
import re
import time

from google import genai
from google.genai import types

from .images import IMAGE_TOOL

logger = logging.getLogger(__name__)

PROXY_URL = "http://127.0.0.1:10809"
DATA_FILE = "gemini_chats.json"
MODEL_NAME = "gemini-3.5-flash-lite" # "gemini-2.5-flash"
ALBUM_DELAY = 1.5  # сколько секунд ждём остальные части альбома

SYSTEM_INSTRUCTION = (
    "Общайся просто или даже с матом - как тебе угодно! "
    "НИКОГДА НЕ ИСПОЛЬЗУЙ Markdown!!!!!!!!!!!!! "
    "НО! Telegram-HTML теги использовать можно!!"
)

# /gemini, /gemini@bot, /gemini текст, /gemini<перенос строки>текст
GEMINI_COMMAND_RE = re.compile(r"^/gemini(?:@\w+)?(?=\s|$)")
DRAW_COMMAND_RE = re.compile(r"^/draw(?:@\w+)?(?=\s|$)")

client = None
user_ram_chats = {}
active_ai_users = set()
album_buffer = {}


def build_chat_config(force_image: bool = False):
    """Настройки чата. force_image обязывает модель вызвать рисование."""
    tool_config = None
    if force_image:
        tool_config = types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(mode="ANY")
        )
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[IMAGE_TOOL],
        tool_config=tool_config,
    )


# === СБОРКА АЛЬБОМОВ (MEDIA GROUPS) ===

async def schedule_album_processing(message):
    """Складывает часть альбома в буфер и перезапускает таймер.

    Telegram присылает альбом отдельными сообщениями, и caption есть
    не у всех (или ни у одного). Поэтому копим все части, а решаем,
    что с ними делать, только когда альбом собран.
    """
    media_group_id = message.media_group_id
    album = album_buffer.setdefault(
        media_group_id, {"messages": [], "timer": None}
    )
    album["messages"].append(message)

    if album["timer"] is not None:
        album["timer"].cancel()
    album["timer"] = asyncio.create_task(
        wait_and_process_album(media_group_id)
    )


async def wait_and_process_album(media_group_id: str):
    await asyncio.sleep(ALBUM_DELAY)
    album = album_buffer.pop(media_group_id, None)
    if album is None:
        return

    messages = sorted(album["messages"], key=lambda m: m.message_id)
    caption = next((m.caption for m in messages if m.caption), "")
    command = GEMINI_COMMAND_RE.match(caption)

    draw_command = DRAW_COMMAND_RE.match(caption)
    if draw_command:
        from .chat import draw_and_respond
        await draw_and_respond(messages, caption[draw_command.end():].strip())
        return

    if command:
        # Разовый запрос через /gemini: без памяти
        prompt = caption[command.end():].strip()
        save_history = False
    elif messages[0].from_user.id in active_ai_users:
        # Сквозной режим: с памятью
        prompt = caption
        save_history = True
    else:
        return

    # Импорт здесь, чтобы не было цикла core <-> chat
    from .chat import process_album_and_respond
    await process_album_and_respond(messages, prompt, save_history)


# === РАБОТА С JSON ===

def load_gemini_data() -> dict:
    empty_data = {"active_users": [], "chats_data": {}}
    if not os.path.exists(DATA_FILE):
        return empty_data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        # Откладываем битый файл, иначе следующее сохранение затрёт историю
        backup = f"{DATA_FILE}.broken-{int(time.time())}"
        os.replace(DATA_FILE, backup)
        logger.error("Битый JSON (%s), копия сохранена в %s", e, backup)
        return empty_data


def save_gemini_data(data: dict):
    # Пишем во временный файл и подменяем: обрыв записи не испортит базу
    tmp_file = f"{DATA_FILE}.tmp"
    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        os.replace(tmp_file, DATA_FILE)
    except OSError as e:
        logger.error("Ошибка сохранения JSON: %s", e)


def init_user_if_not_exists(data: dict, str_user_id: str) -> str:
    chats_data = data.setdefault("chats_data", {})
    if str_user_id not in chats_data:
        chats_data[str_user_id] = {
            "current_chat_id": "chat_default",
            "threads": {
                "chat_default": {"title": "💬 Основной чат", "history": []}
            },
        }
    return chats_data[str_user_id]["current_chat_id"]


def sync_active_users():
    # Меняем множество на месте: handlers.py держит ссылку именно на него
    active_ai_users.clear()
    active_ai_users.update(load_gemini_data().get("active_users", []))
    logger.info(
        "Загружено активных пользователей ИИ: %d", len(active_ai_users)
    )


# === НАСТРОЙКА GEMINI ===

def setup_gemini(api_key: str):
    global client
    http_options = types.HttpOptions(
        client_args={"proxy": PROXY_URL},
        async_client_args={"proxy": PROXY_URL},
    )
    client = genai.Client(api_key=api_key, http_options=http_options)
    sync_active_users()
    logger.info("Мультичатовый клиент Google GenAI запущен.")


def get_user_chat(user_id: int, use_history: bool = True):
    """Возвращает пару (объект чата Gemini, id ветки)."""
    data = load_gemini_data()
    str_user_id = str(user_id)
    chat_id = init_user_if_not_exists(data, str_user_id)
    save_gemini_data(data)

    cached = user_ram_chats.get(user_id)
    if use_history and cached and cached["chat_id"] == chat_id:
        return cached["object"], chat_id

    history = []
    if use_history:
        thread = data["chats_data"][str_user_id]["threads"][chat_id]
        history = [
            types.Content(
                role=msg["role"], parts=[types.Part(text=msg["text"])]
            )
            for msg in thread.get("history", [])
        ]

    chat = client.chats.create(
        model=MODEL_NAME,
        config=build_chat_config(),
        history=history or None,
    )

    # Разовый чат без памяти не кэшируем, чтобы он не подменил основной
    if use_history:
        user_ram_chats[user_id] = {"chat_id": chat_id, "object": chat}
    return chat, chat_id


def save_turn_to_json(
    user_id: int, chat_id: str, user_prompt: str, model_response: str
):
    data = load_gemini_data()
    user_data = data.get("chats_data", {}).get(str(user_id), {})
    thread = user_data.get("threads", {}).get(chat_id)
    if thread is None:
        return  # чат успели удалить, пока модель отвечала
    thread["history"].append({"role": "user", "text": user_prompt})
    thread["history"].append({"role": "model", "text": model_response})
    save_gemini_data(data)