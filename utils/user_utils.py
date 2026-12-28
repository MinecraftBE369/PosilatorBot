from data.database import get_session, Member

def get_user_mention(user_id: int, first_name: str = None, username: str = None) -> str:
    """
    Формирует HTML-гиперссылку на пользователя.
    Логика выбора текста ссылки:
    1. Кастомный ник из БД (member.nick)
    2. First_name (если есть username, ссылка будет на t.me/username)
    3. First_name или user_id (если нет ни ника, ни username, ссылка будет на tg://user?id=...)
    
    Примечание: tg://user?id= — это самый надежный способ упоминания в Telegram, 
    он работает даже если у пользователя нет @username или он его сменил.
    """
    session = get_session()
    try:
        member = session.query(Member).filter_by(user_id=user_id).first()
        
        if member:
            db_nick = member.nick
            db_username = member.username
            db_first_name = member.first_name
        else:
            db_nick = None
            db_username = username
            db_first_name = first_name

        # Если есть кастомный ник
        if db_nick:
            text = db_nick
            url = f"https://t.me/{db_username}" if db_username else f"tg://user?id={user_id}"
        
        # Если ника нет, но есть username
        elif db_username:
            text = db_first_name or f"@{db_username}"
            url = f"https://t.me/{db_username}"
            
        # Если нет ни ника, ни username
        else:
            text = db_first_name or str(user_id)
            url = f"tg://user?id={user_id}"
            
        return f'<a href="{url}">{text}</a>'
        
    except Exception:
        # Фоллбэк при ошибке БД
        text = first_name or str(user_id)
        return f'<a href="tg://user?id={user_id}">{text}</a>'
    finally:
        session.close()