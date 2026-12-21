import re
from aiogram import Router, F
from aiogram.types import Message
from aiogram.utils.markdown import hlink
from sqlalchemy import func
from data.database import Session, Member, RankName

router = Router()

# Твои ID для мастер-доступа
OWNER_IDS = [5097709263, 1172550236]

# Дефолтные названия (на случай, если база пустая)
DEFAULT_RANKS = {
    5: {"nom": "⭐️⭐️⭐️⭐️⭐️ Создатель", "plu": "⭐️⭐️⭐️⭐️⭐️ Создатели"},
    4: {"nom": "⭐️⭐️⭐️⭐️ Старший админ", "plu": "⭐️⭐️⭐️⭐️ Старшие админы"},
    3: {"nom": "⭐️⭐️⭐️ Младший админ", "plu": "⭐️⭐️⭐️ Младшие админы"},
    2: {"nom": "⭐️⭐️ Старший модератор", "plu": "⭐️⭐️ Старшие модераторы"},
    1: {"nom": "⭐️ Младший модератор", "plu": "⭐️ Младшие модераторы"},
    0: {"nom": "Простой участник", "plu": "Простые участники"}
}

ADMIN_ACTIONS = ["pповысить", "pпонизить", "pразжаловать", "pназначить"]

# --- 1. УПРАВЛЕНИЕ ЗВЕЗДАМИ ---
@router.message(F.text.lower().split()[0].in_(ADMIN_ACTIONS))
async def manage_stars(message: Message):
    sender_id = message.from_user.id
    with Session() as session:
        admin = session.query(Member).filter_by(user_id=sender_id).first()
        is_owner = sender_id in OWNER_IDS
        
        if not is_owner and (not admin or admin.stars < 5):
            return await message.reply("У тебя маловато звёзд для управления правами! ⭐")

        parts = message.text.lower().split()
        action, target_user_id, change_value = parts[0], None, None

        if message.reply_to_message:
            target_user_id = message.reply_to_message.from_user.id
            if len(parts) > 1 and parts[1].isdigit(): change_value = int(parts[1])
        else:
            username = next((p.replace("@", "") for p in parts if p.startswith("@")), None)
            if not username: return await message.reply("Ответь на сообщение или тегни @юз")
            db_target = session.query(Member).filter(func.lower(Member.username) == username.lower()).first()
            if not db_target: return await message.reply(f"Челика @{username} нет в моей базе!")
            target_user_id = db_target.user_id
            for p in parts[1:]:
                if p.isdigit(): change_value = int(p); break

        user = session.query(Member).filter_by(user_id=target_user_id).first()
        if not user: return await message.reply("Пользователь не найден.")

        if action == "разжаловать": user.stars = 0
        elif action == "назначить" and change_value is not None: user.stars = change_value
        elif action == "повысить": user.stars += (change_value if change_value else 1)
        elif action == "понизить": user.stars -= (change_value if change_value else 1)

        user.stars = max(0, min(5, user.stars))
        session.commit()
        name = user.nick if user.nick else user.first_name
        await message.reply(f"📈 <b>{name}</b>\nТеперь звезд: {user.stars}/5 ⭐", parse_mode="HTML")

# --- 2. НАСТРОЙКА ТЕМ (ПАДЕЖЕЙ) ---
@router.message(F.text.lower().startswith("!pмодераторы названия"))
async def setup_custom_ranks(message: Message):
    if message.from_user.id not in OWNER_IDS: return
    lines = message.text.split('\n')[1:]
    with Session() as session:
        for line in lines:
            if not line.strip(): continue
            try:
                target_part, forms_part = line.split(' ', maxsplit=1)
                forms = dict(re.findall(r'(\w+)=([^;]+)', forms_part))
                rank = session.query(RankName).filter_by(id=target_part.lower()).first()
                if not rank:
                    rank = RankName(id=target_part.lower())
                    session.add(rank)
                rank.nom, rank.gen, rank.dat, rank.acc, rank.plu = \
                    forms.get('и'), forms.get('р'), forms.get('д'), forms.get('т'), forms.get('мн')
            except: continue
        session.commit()
    await message.reply("🎨 <b>Мастерская тем:</b> Названия рангов обновлены!", parse_mode="HTML")

# --- 3. СПИСОК АДМИНОВ (ТОЛЬКО 1-5 РАНГИ) ---
@router.message(F.text.lower() == "админы")
async def cmd_show_admins(message: Message):
    with Session() as session:
        # Фильтруем: берем только тех, у кого СТРОГО БОЛЬШЕ 0 звезд
        admins = session.query(Member).filter(Member.stars > 0).order_by(Member.stars.desc()).all()
        
        title_rank = session.query(RankName).filter_by(id="должность").first()
        title_text = title_rank.plu if title_rank and title_rank.plu else "Администрация"

        response = [f"<b>📋 {title_text}:</b>\n"]
        
        found_any = False
        for level in range(5, 0, -1): # Цикл до 1 включительно, 0 пропускаем
            level_admins = [a for a in admins if a.stars == level]
            if level_admins:
                found_any = True
                rank_db = session.query(RankName).filter_by(id=str(level)).first()
                
                # Если один — ед. число, если много — мн. число
                if len(level_admins) == 1:
                    header = rank_db.nom if rank_db and rank_db.nom else DEFAULT_RANKS[level]["nom"]
                else:
                    header = rank_db.plu if rank_db and rank_db.plu else DEFAULT_RANKS[level]["plu"]
                
                response.append(f"<b>{header}</b>")
                for admin in level_admins:
                    name = admin.nick if admin.nick else admin.first_name
                    link = f"https://t.me/{admin.username}" if admin.username else f"tg://user?id={admin.user_id}"
                    response.append(f"🏐 {hlink(name, link)}")
                response.append("")

        if not found_any:
            return await message.answer("📋 В списке администрации пока пусто... (звезды 1-5)")

        await message.answer("\n".join(response), parse_mode="HTML", disable_web_page_preview=True)