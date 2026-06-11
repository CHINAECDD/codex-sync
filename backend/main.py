"""CodexSync Cloud Backend — FastAPI 主应用"""

import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, jwt
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from dotenv import load_dotenv
load_dotenv()

from database import init_db, get_session, User, Device, Thread, Event, SyncLog
from schemas import (
    RegisterRequest, LoginRequest, TokenResponse,
    DeviceRegisterRequest, DeviceResponse,
    ThreadResponse, ThreadListResponse,
    EventResponse, EventListResponse,
    SyncUploadRequest, SyncUploadResponse,
    SyncStatusResponse, UserProfileResponse,
)
from auth import (
    verify_password, create_access_token, get_password_hash,
    get_current_user, create_user, SECRET_KEY, ALGORITHM,
)
from websocket_manager import handle_websocket

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("codex-sync")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database...")
    await init_db()
    logger.info("Database ready.")
    yield


app = FastAPI(
    title="CodexSync API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════════════════════════
#  Health
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/health")
async def health():
    return {"status": "ok", "service": "codex-sync", "version": "1.0.0"}


# ═══════════════════════════════════════════════════════════════════════════════
#  Auth
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/auth/register", response_model=TokenResponse)
async def register(req: RegisterRequest, session: AsyncSession = Depends(get_session)):
    user = await create_user(session, req.email, req.password, req.display_name)
    token = create_access_token({"sub": user.id})
    logger.info(f"New user registered: {user.id[:8]} ({req.email})")
    return TokenResponse(access_token=token)


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(req: LoginRequest, session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(User).where(User.email == req.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")

    user.last_login_at = datetime.now(timezone.utc)
    await session.commit()

    token = create_access_token({"sub": user.id})
    return TokenResponse(access_token=token)


# ═══════════════════════════════════════════════════════════════════════════════
#  User Profile
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/user/profile", response_model=UserProfileResponse)
async def get_profile(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    device_count_result = await session.execute(
        select(func.count(Device.id)).where(Device.user_id == user.id)
    )
    thread_count_result = await session.execute(
        select(func.count(Thread.id)).where(Thread.user_id == user.id)
    )
    user.device_count = device_count_result.scalar() or 0
    user.thread_count = thread_count_result.scalar() or 0
    return user


# ═══════════════════════════════════════════════════════════════════════════════
#  Device Registration
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/devices/register", response_model=DeviceResponse)
async def register_device(
    req: DeviceRegisterRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    device = Device(
        id=str(uuid.uuid4()),
        user_id=user.id,
        device_name=req.device_name,
        device_type=req.device_type,
        push_token=req.push_token,
        last_seen_at=datetime.now(timezone.utc),
    )
    session.add(device)
    await session.commit()
    await session.refresh(device)
    logger.info(f"Device registered: {device.id[:8]} ({req.device_name}) for user {user.id[:8]}")
    return device


@app.get("/api/devices", response_model=list[DeviceResponse])
async def list_devices(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Device).where(Device.user_id == user.id).order_by(Device.last_seen_at.desc())
    )
    return result.scalars().all()


# ═══════════════════════════════════════════════════════════════════════════════
#  Threads
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/threads", response_model=ThreadListResponse)
async def list_threads(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    offset = (page - 1) * page_size
    result = await session.execute(
        select(Thread).where(Thread.user_id == user.id)
        .order_by(Thread.updated_at.desc())
        .offset(offset).limit(page_size)
    )
    total_result = await session.execute(
        select(func.count(Thread.id)).where(Thread.user_id == user.id)
    )
    return ThreadListResponse(
        threads=result.scalars().all(),
        total=total_result.scalar() or 0,
    )


@app.get("/api/threads/{thread_id}", response_model=ThreadResponse)
async def get_thread(
    thread_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Thread).where(Thread.id == thread_id, Thread.user_id == user.id)
    )
    thread = result.scalar_one_or_none()
    if not thread:
        raise HTTPException(status_code=404, detail="会话不存在")
    return thread


# ═══════════════════════════════════════════════════════════════════════════════
#  Events
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/threads/{thread_id}/events", response_model=EventListResponse)
async def list_events(
    thread_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    # Verify thread belongs to user
    thread_result = await session.execute(
        select(Thread).where(Thread.id == thread_id, Thread.user_id == user.id)
    )
    if not thread_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")

    offset = (page - 1) * page_size
    result = await session.execute(
        select(Event).where(Event.thread_id == thread_id)
        .order_by(Event.seq)
        .offset(offset).limit(page_size)
    )
    total_result = await session.execute(
        select(func.count(Event.id)).where(Event.thread_id == thread_id)
    )
    events = result.scalars().all()

    # Parse payload_json back to dict
    parsed_events = []
    for e in events:
        parsed_events.append(EventResponse(
            id=e.id,
            thread_id=e.thread_id,
            event_type=e.event_type,
            sub_type=e.sub_type,
            payload_json=json.loads(e.payload_json) if e.payload_json else {},
            seq=e.seq,
            client_timestamp=e.client_timestamp,
        ))

    return EventListResponse(events=parsed_events, total=total_result.scalar() or 0)


# ═══════════════════════════════════════════════════════════════════════════════
#  Sync (REST fallback)
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/sync/upload", response_model=SyncUploadResponse)
async def sync_upload(
    req: SyncUploadRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """REST 方式上传事件（桌面代理使用）"""
    thread_id = req.thread_id
    events_data = req.events or []

    if not thread_id or not events_data:
        raise HTTPException(status_code=400, detail="缺少 thread_id 或 events")

    # Upsert thread
    result = await session.execute(select(Thread).where(Thread.id == thread_id))
    thread = result.scalar_one_or_none()
    if not thread:
        thread = Thread(
            id=thread_id,
            user_id=user.id,
            title=thread_id,
            created_at=int(datetime.now(timezone.utc).timestamp()),
            updated_at=int(datetime.now(timezone.utc).timestamp()),
        )
        session.add(thread)
        await session.flush()

    accepted = 0
    for i, evt in enumerate(events_data):
        event_type = evt.get("type", "unknown")
        sub_type = None
        if event_type == "event_msg":
            p = evt.get("payload", {})
            sub_type = p.get("type") if isinstance(p, dict) else None

        db_event = Event(
            thread_id=thread_id,
            event_type=event_type,
            sub_type=sub_type,
            payload_json=json.dumps(evt.get("payload", {}), ensure_ascii=False),
            seq=evt.get("_seq", i),
            client_timestamp=evt.get("timestamp"),
        )
        session.add(db_event)
        accepted += 1

    await session.commit()

    sync_log = SyncLog(user_id=user.id, action="push_events", status="success",
                       items_count=accepted, thread_id=thread_id)
    session.add(sync_log)
    await session.commit()

    return SyncUploadResponse(accepted=accepted, thread_updated=True, message=f"已同步 {accepted} 条事件")


@app.get("/api/sync/status", response_model=SyncStatusResponse)
async def sync_status(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    thread_count_result = await session.execute(
        select(func.count(Thread.id)).where(Thread.user_id == user.id)
    )
    pending_result = await session.execute(
        select(func.count(Event.id))  # all events are synced
    )
    return SyncStatusResponse(
        synced_threads=thread_count_result.scalar() or 0,
        pending_events=0,
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  WebSocket
# ═══════════════════════════════════════════════════════════════════════════════

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 入口 — 携带 token 进行认证"""
    token = websocket.query_params.get("token")
    if not token:
        await websocket.accept()
        await websocket.send_json({"type": "error", "payload": {"message": "缺少 token"}})
        await websocket.close()
        return

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            await websocket.accept()
            await websocket.send_json({"type": "error", "payload": {"message": "无效的 token"}})
            await websocket.close()
            return
    except JWTError:
        await websocket.accept()
        await websocket.send_json({"type": "error", "payload": {"message": "无效的 token"}})
        await websocket.close()
        return

    async with async_session() as session:
        await handle_websocket(websocket, user_id, session)


# ═══════════════════════════════════════════════════════════════════════════════
#  Entry
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("SERVER_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
