# PosilatorBot

Telegram-бот (репозиторий: `MinecraftBE369/PosilatorBot`).

## Точки входа и конфиг
- `main.py` — запуск бота и регистрация роутеров/хендлеров.
- `config.py` — загрузка настроек и `tg_id` из `.env`.
- `functions.py` — общие вспомогательные функции.
- `data/database.py` — работа с базой данных.
- `requirements.txt` — зависимости (запуск из `.venv`).

## Структура модулей
- `commands/user/` — пользовательские команды (`council.py`, `fun.py`, `profile.py`).
- `commands/admin/` — админка и модерация (`mute.py`, `ban.py`, `ranks.py`).
- `donate/` — логика донатов (`donate.py`).
- `economy/` — экономика.
- `keyboards/` — inline и reply клавиатуры (`inline_keyboards.py`, `reply_keyboards.py`).
- `utils/` — утилиты (`convocation.py`, `file_id.py`, `gemini.py`, `hello.py`, `mode.py`, `user.py`).

## Локальные / игнорируемые файлы
Не добавлять в git и не завязывать на них логику при рефакторинге:
`.env`, `.venv/`, `info/`, `media/`, `gemini_chats.json`, `donate_progress.json`, `da_bosh.py`.

## Переменные окружения (`.env`)
- Токен бота, ключи API и `tg_id` (конкретные названия см. в `config.py`).

## Правила для рефакторинга (для ИИ)
- Не хардкодить `tg_id`, токены и пути — брать из `config.py` / `.env`.
- Не менять публичные контракты функций между `commands/`, `data/`, `economy/`, `donate/` без явного указания.
- При предложении правок сразу давать готовый дифф/код только изменённых файлов, без переписывания всего проекта.