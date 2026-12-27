import base64
import re

import httpx
from google.genai import errors as genai_errors
from google.genai import types

from config import CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN

# Модель Gemini, которая описывает присланные фото перед рисованием
DESCRIBE_MODEL_NAME = "gemini-3.5-flash-lite"
DESCRIBE_PROMPT = (
    "Подробно опиши изображения на фото: объекты, людей, позы, цвета, "
    "стиль, освещение и композицию. Пиши только описание, без вступлений."
)
DESCRIBE_LIMIT = 1200  # FLUX принимает до 2048 символов на весь промпт

# Gemini готовит промпт для FLUX: FLUX понимает только английский,
# не слушается инструкций и не рисует кириллицу
FLUX_PROMPT_TEMPLATE = (
    "Ты пишешь промпт для генератора картинок FLUX. Он понимает только "
    "английский, не читает инструкции и не умеет рисовать кириллицу. "
    "Переведи запрос пользователя на английский и подробно опиши картинку. "
    "{photo}"
    "Если пользователь не просил текст или надписи на картинке, в конце "
    "добавь: no text, no letters, no watermark. "
    "Если текст нужен, переведи его на английский и возьми в кавычки. "
    "Ответь только промптом на английском, без пояснений и markdown."
)
PHOTO_HINT = "Учти описание присланного фото: {description}. "

REPHRASE_PROMPT = (
    "Перепиши промпт для генератора картинок, который отклонил фильтр "
    "безопасности. Сохрани идею, стиль и детали, но убери то, что может быть "
    "неприемлемым: сексуальный контент, насилие, реальных людей в "
    "унизительных ситуациях. Если промпт нельзя безопасно переписать, "
    "ответь одним словом: "
    "НЕТ. Иначе ответь ровно двумя строками без пояснений:\n"
    "RU: <тот же вариант по-русски, для пользователя>\n"
    "EN: <тот же вариант на английском, для генератора>"
)
# Слова в ответе Cloudflare, по которым считаем, что сработал фильтр.
# Точные формулировки неизвестны: подстроим по реальному ответу.
BLOCKED_MARKERS = ("safety", "moderation", "nsfw", "policy", "content")

# Модель для рисования на Cloudflare Workers AI
FLUX_URL = (
    "https://api.cloudflare.com/client/v4/accounts/{account_id}"
    "/ai/run/@cf/black-forest-labs/flux-1-schnell"
)
FLUX_TIMEOUT = 120  # секунд
# Коды ошибок Cloudflare, которые приходят с HTTP 429
CF_DAILY_LIMIT_CODE = 3036  # исчерпан дневной лимит нейронов
CF_OUT_OF_CAPACITY_CODE = 3040  # сервера временно перегружены

# "нарисуй ...", "сгенерируй красивую картинку ...", "создай мне арт ..."
DRAW_REQUEST_RE = re.compile(
    r"^\s*(?:нарисуй(?:те)?\b"
    r"|(?:сгенерируй|создай|сделай)(?:те)?\s+(?:мне\s+)?(?:\w+\s+){0,2}?"
    r"(?:картинк\w*|изображени\w*|рисунок|арт)\b)",
    re.IGNORECASE,
)

# Инструмент, который текстовая модель может вызвать сама
IMAGE_TOOL = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="generate_image",
        description=(
            "Нарисовать картинку и отправить пользователю. Вызывай, только "
            "если пользователь просит нарисовать или изменить картинку."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "prompt": types.Schema(
                    type=types.Type.STRING,
                    description=(
                        "Полное описание картинки со всеми деталями из "
                        "разговора: предыдущие картинки художник не видит."
                    ),
                ),
            },
            required=["prompt"],
        ),
    ),
])


class ContentBlocked(Exception):
    """Фильтр безопасности не пропустил промпт (английский, для FLUX)."""

    def __init__(self, prompt: str):
        self.prompt = prompt
        super().__init__("Фильтр не пропустил запрос")


class QuotaExceeded(Exception):
    """Закончился бесплатный или платный лимит у одного из сервисов."""

    def __init__(self, service: str):
        self.service = service
        super().__init__(f"Лимит запросов исчерпан: {service}")


def is_draw_request(text: str) -> bool:
    return bool(DRAW_REQUEST_RE.match(text))


def error_text(error: Exception) -> str:
    """Текст ошибки для пользователя (HTML)."""
    if isinstance(error, QuotaExceeded):
        return (
            f"😴 Лимит запросов к «{error.service}» на сегодня закончился. "
            "Попробуй завтра."
        )
    if isinstance(error, genai_errors.APIError) and error.code == 429:
        return "😴 Лимит запросов к Gemini закончился. Попробуй позже."
    return f"⚠️ <b>Ошибка:</b> <code>{str(error)[:150]}</code>"


def check_gemini_quota(error: Exception, service: str):
    """Превращает 429 от Gemini в QuotaExceeded, остальное пробрасывает."""
    if isinstance(error, genai_errors.APIError) and error.code == 429:
        raise QuotaExceeded(service) from error
    raise error


def _ask_gemini(client, contents: str, service: str) -> str:
    """Короткий запрос к текстовой модели. Возвращает текст ответа."""
    try:
        response = client.models.generate_content(
            model=DESCRIBE_MODEL_NAME, contents=contents
        )
    except genai_errors.APIError as e:
        check_gemini_quota(e, service)
    return (response.text or "").strip()


def to_flux_prompt(client, request: str, description: str = "") -> str:
    """Переводит запрос в английский промпт для FLUX."""
    photo = PHOTO_HINT.format(description=description) if description else ""
    template = FLUX_PROMPT_TEMPLATE.format(photo=photo)
    text = _ask_gemini(
        client, f"{template}\n\nЗапрос: {request}", "Gemini (промпт)"
    )
    if not text:
        raise ValueError("Не получилось составить промпт для картинки")
    return text


def rephrase_prompt(client, flux_prompt: str) -> tuple:
    """Безопасная формулировка: (русский вариант, английский для FLUX).

    Пара пустых строк, если запрос нельзя переписать безопасно.
    """
    text = _ask_gemini(
        client, f"{REPHRASE_PROMPT}\n\nПромпт: {flux_prompt}",
        "Gemini (переформулировка)",
    )
    if not text or text.upper().startswith("НЕТ"):
        return "", ""
    ru = en = ""
    for line in text.splitlines():
        line = line.strip()
        if line.upper().startswith("RU:"):
            ru = line[3:].strip()
        elif line.upper().startswith("EN:"):
            en = line[3:].strip()
    if not en:
        return "", ""
    return (ru or en)[:DESCRIBE_LIMIT], en[:DESCRIBE_LIMIT]


def describe_photos(client, photos: list) -> str:
    """Просит Gemini описать фото. Возвращает описание."""
    references = [
        types.Part.from_bytes(data=photo, mime_type="image/jpeg")
        for photo in photos
    ]
    try:
        response = client.models.generate_content(
            model=DESCRIBE_MODEL_NAME,
            contents=[*references, DESCRIBE_PROMPT],
        )
    except genai_errors.APIError as e:
        check_gemini_quota(e, "Gemini (описание фото)")
    description = (response.text or "").strip()
    if not description:
        raise ValueError("Не получилось описать фото")
    return description[:DESCRIBE_LIMIT]


def draw_with_flux(prompt: str):
    """Рисует картинку через Cloudflare FLUX. Возвращает (байты, mime_type)."""
    url = FLUX_URL.format(account_id=CLOUDFLARE_ACCOUNT_ID)
    headers = {"Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}"}
    response = httpx.post(
        url,
        headers=headers,
        json={"prompt": prompt[:2048], "steps": 4},
        timeout=FLUX_TIMEOUT,
    )

    if response.status_code in (400, 403) and _looks_blocked(response):
        raise ContentBlocked(prompt)
    if response.status_code == 429:
        codes = {err.get("code") for err in _cf_errors(response)}
        if CF_DAILY_LIMIT_CODE in codes:
            raise QuotaExceeded("Cloudflare (нейроны)")
        if CF_OUT_OF_CAPACITY_CODE in codes:
            raise RuntimeError(
                "Сервера Cloudflare перегружены, попробуй через минуту"
            )
    if response.status_code != 200:
        raise RuntimeError(f"Cloudflare ответил {response.status_code}")

    image_b64 = (response.json().get("result") or {}).get("image")
    if not image_b64:
        # Ответ 200 без картинки: вероятнее всего, фильтр
        raise ContentBlocked(prompt)
    image = base64.b64decode(image_b64)
    mime_type = "image/png" if image.startswith(b"\x89PNG") else "image/jpeg"
    return image, mime_type


def _looks_blocked(response: httpx.Response) -> bool:
    text = response.text.lower()
    return any(marker in text for marker in BLOCKED_MARKERS)


def _cf_errors(response: httpx.Response) -> list:
    """Список ошибок из ответа Cloudflare, если он в ожидаемом формате."""
    try:
        return response.json().get("errors", [])
    except ValueError:
        return []


def generate_image(client, prompt: str, photos: list = ()):
    """Рисует картинку. Возвращает (байты, mime_type).

    photos: байты JPEG-фотографий. Gemini описывает их и вместе с запросом
    переводит в английский промпт, потому что FLUX фото не видит.
    """
    description = describe_photos(client, list(photos)) if photos else ""
    flux_prompt = to_flux_prompt(client, prompt, description)
    return draw_with_flux(flux_prompt)