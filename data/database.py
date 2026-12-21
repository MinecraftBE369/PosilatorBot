from sqlalchemy import create_engine, Column, BigInteger, Integer, String, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from datetime import datetime

Base = declarative_base()

# 1. Глобальный профиль (Данные, которые не меняются от чата к чату)
class Member(Base):
    __tablename__ = "members"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, primary_key=True)
    username = Column(String, nullable=True)
    first_name = Column(String)
    first_seen = Column(DateTime, default=datetime.utcnow)
    stars = Column(Integer, default=0) # 0 - юзер, 5 - @Saury369
    chat_stats = relationship("ChatMember", back_populates="user")
    ideas = relationship("UserIdea", back_populates="author")
    nick = Column(String, nullable=True)

# 2. Локальная статистика (Для каждого чата своя)
class ChatMember(Base):
    __tablename__ = "chat_members"
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("members.user_id"))
    chat_id = Column(BigInteger)
    # Статистика сообщений
    msg_count = Column(BigInteger, default=0)
    # Счетчики команд (п. 1 из функций)
    piss_count = Column(Integer, default=0)  # Обоссал
    shit_count = Column(Integer, default=0)  # Обосрал
    send_count = Column(Integer, default=0)  # Послал
    cum_count = Column(Integer, default=0)   # Кончил
    wash_count = Column(Integer, default=0)  # Мойка
    # Локальные настройки чата
    tone_mode = Column(String, default="lite") # lite/hard/ultra_hard
    wilk_subscription = Column(Boolean, default=False) # Тот самый "sub на Вилку"
    user = relationship("Member", back_populates="chat_stats")
    is_active = Column(Boolean, default=True)
    
# 3. Хранилище Идей и Цитат
class UserIdea(Base):
    __tablename__ = "user_ideas"
    id = Column(Integer, primary_key=True)
    author_id = Column(BigInteger, ForeignKey("members.user_id"))
    text = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    author = relationship("Member", back_populates="ideas")

class Quote(Base):
    __tablename__ = "quotes"
    id = Column(Integer, primary_key=True)
    text = Column(Text)
    author_id = Column(BigInteger) # Чья цитата
    added_by = Column(BigInteger)  # Кто добавил
    chat_id = Column(BigInteger)

class RankName(Base):
    __tablename__ = "rank_names"
    id = Column(String, primary_key=True)  # Тут будет "0", "1"..."5", "ранг", "должность"
    nom = Column(String)  # именительный (и)
    gen = Column(String)  # родительный (р)
    dat = Column(String)  # дательный (д)
    acc = Column(String)  # творительный (т) - по классике ТГ ботов
    plu = Column(String)  # множественное (мн)

# Создаем движок (теперь это будет наша основная мега-база)
engine = create_engine("sqlite:///database.db")
Session = sessionmaker(bind=engine)

def init_db():
    Base.metadata.create_all(engine)