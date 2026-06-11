"""CodexSync 数据库配置与模型"""

import os
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Integer, BigInteger,
    Float, Boolean, DateTime, ForeignKey, JSON, create_engine
)
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

from dotenv import load_dotenv

load_dotenv()

# Auto-detect protocol for Railway/cloud deployment
raw_url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./codex_sync.db")
if raw_url.startswith("postgres"):
    if "+asyncpg" not in raw_url:
        raw_url = raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
        raw_url = raw_url.replace("postgres://", "postgres+asyncpg://", 1)
DATABASE_URL = raw_url

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()


# ─── Users ────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    display_name = Column(String(128))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_login_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)

    devices = relationship("Device", back_populates="user", cascade="all, delete-orphan")


# ─── Devices ──────────────────────────────────────────────────────────────────

class Device(Base):
    __tablename__ = "devices"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    device_name = Column(String(128))
    device_type = Column(String(32))  # "desktop" | "mobile"
    push_token = Column(Text, nullable=True)
    last_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="devices")


# ─── Threads ──────────────────────────────────────────────────────────────────

class Thread(Base):
    __tablename__ = "threads"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    title = Column(Text)
    preview = Column(Text)
    model = Column(String(64))
    model_provider = Column(String(32))
    tokens_used = Column(BigInteger, default=0)
    first_user_message = Column(Text)
    thread_source = Column(String(32), default="user")
    status = Column(String(16), default="active")  # active | archived

    created_at = Column(BigInteger)
    updated_at = Column(BigInteger)
    synced_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    events = relationship("Event", back_populates="thread", cascade="all, delete-orphan",
                          order_by="Event.seq")


# ─── Events (Session JSONL 中的事件) ─────────────────────────────────────────

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    thread_id = Column(String(36), ForeignKey("threads.id"), nullable=False, index=True)
    event_type = Column(String(32), nullable=False)   # session_meta, event_msg, response_item, turn_context
    sub_type = Column(String(64))                      # task_started, user_message, agent_message, etc.
    payload_json = Column(Text, nullable=False)        # 原始 payload 的 JSON 字符串
    seq = Column(Integer, default=0)                   # 事件序号
    client_timestamp = Column(String(32))              # 原始时间戳
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    thread = relationship("Thread", back_populates="events")


# ─── Sync Log ─────────────────────────────────────────────────────────────────

class SyncLog(Base):
    __tablename__ = "sync_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    device_id = Column(String(36), ForeignKey("devices.id"), nullable=True)
    thread_id = Column(String(36), nullable=True)
    action = Column(String(32))      # "push" | "pull" | "push_events"
    status = Column(String(16))      # "success" | "failed"
    items_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ─── Database helpers ─────────────────────────────────────────────────────────

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    async with async_session() as session:
        yield session
