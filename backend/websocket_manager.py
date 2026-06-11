"""WebSocket 连接管理 — 实时双向同步"""

import json
import logging
from typing import Dict, Set

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import Event, SyncLog, Thread

logger = logging.getLogger("codex-sync.ws")


class ConnectionManager:
    """管理 WebSocket 连接，按 user_id 分组"""

    def __init__(self):
        # user_id -> set of WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        self.active_connections[user_id].add(websocket)
        logger.info(f"WS connected: user={user_id[:8]}... total={len(self.active_connections[user_id])}")

    def disconnect(self, websocket: WebSocket, user_id: str):
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

    async def send_personal_message(self, user_id: str, message: dict):
        """向指定用户的所有连接发送消息"""
        if user_id not in self.active_connections:
            return
        dead = set()
        for ws in self.active_connections[user_id]:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.active_connections[user_id].discard(ws)

    async def broadcast_to_device(self, user_id: str, event_type: str, data: dict):
        """向用户的所有设备广播事件"""
        await self.send_personal_message(user_id, {
            "type": event_type,
            "payload": data,
        })


manager = ConnectionManager()


# ─── WebSocket 端点处理 ────────────────────────────────────────────────────────

async def handle_websocket(websocket: WebSocket, user_id: str, session: AsyncSession):
    """处理用户的 WebSocket 生命周期"""
    await manager.connect(websocket, user_id)
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "payload": {"message": "无效的 JSON"}})
                continue

            msg_type = msg.get("type")

            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})

            elif msg_type == "sync_events":
                # 客户端同步事件
                await handle_sync_events(websocket, user_id, msg.get("payload", {}), session)

            elif msg_type == "request_sync":
                # 客户端请求增量同步
                await handle_request_sync(websocket, user_id, msg.get("payload", {}), session)

            else:
                await websocket.send_json({
                    "type": "error",
                    "payload": {"message": f"未知消息类型: {msg_type}"}
                })

    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id)
        logger.info(f"WS disconnected: user={user_id[:8]}")
    except Exception as e:
        logger.error(f"WS error: {e}")
        manager.disconnect(websocket, user_id)


async def handle_sync_events(websocket: WebSocket, user_id: str,
                              payload: dict, session: AsyncSession):
    """接收来自桌面客户端的事件推送"""
    thread_id = payload.get("thread_id")
    events = payload.get("events", [])

    if not thread_id or not events:
        await websocket.send_json({
            "type": "sync_result",
            "payload": {"accepted": 0, "message": "缺少 thread_id 或 events"}
        })
        return

    # 确保 thread 存在
    result = await session.execute(select(Thread).where(Thread.id == thread_id))
    thread = result.scalar_one_or_none()
    if not thread:
        meta = events[0].get("payload", {}) if events[0].get("type") == "session_meta" else {}
        thread = Thread(
            id=thread_id,
            user_id=user_id,
            title=meta.get("id", thread_id),
            created_at=payload.get("created_at"),
            updated_at=payload.get("updated_at"),
        )
        session.add(thread)
        await session.flush()

    accepted = 0
    for i, evt in enumerate(events):
        event_type = evt.get("type", "unknown")
        sub_type = None
        if event_type == "event_msg":
            payload_data = evt.get("payload", {})
            sub_type = payload_data.get("type") if isinstance(payload_data, dict) else None

        db_event = Event(
            thread_id=thread_id,
            event_type=event_type,
            sub_type=sub_type,
            payload_json=json.dumps(evt.get("payload", {}), ensure_ascii=False),
            seq=payload.get("seq_base", 0) + i,
            client_timestamp=evt.get("timestamp"),
        )
        session.add(db_event)
        accepted += 1

    # 更新线程信息
    thread.tokens_used = payload.get("tokens_used", thread.tokens_used)
    thread.model = payload.get("model", thread.model)
    thread.preview = payload.get("preview", thread.preview)
    thread.updated_at = payload.get("updated_at", thread.updated_at)

    await session.commit()

    # 记录同步日志
    sync_log = SyncLog(
        user_id=user_id,
        action="push_events",
        status="success",
        items_count=accepted,
        thread_id=thread_id,
    )
    session.add(sync_log)
    await session.commit()

    # 广播通知给该用户的其他设备
    await manager.broadcast_to_device(user_id, "thread_updated", {
        "thread_id": thread_id,
        "new_events": accepted,
    })

    await websocket.send_json({
        "type": "sync_result",
        "payload": {"accepted": accepted, "thread_updated": True}
    })


async def handle_request_sync(websocket: WebSocket, user_id: str,
                               payload: dict, session: AsyncSession):
    """处理来自鸿蒙 App 的同步请求 — 返回增量数据"""
    since_id = payload.get("since_id", 0)
    thread_id = payload.get("thread_id")

    if thread_id:
        # 同步特定 thread 的 events
        query = select(Event).where(
            Event.thread_id == thread_id,
            Event.id > since_id
        ).order_by(Event.seq).limit(500)
    else:
        # 同步所有新 events
        query = select(Event).where(Event.id > since_id).order_by(Event.id).limit(500)

    result = await session.execute(query)
    events = result.scalars().all()

    # 获取线程列表
    threads_result = await session.execute(
        select(Thread).where(Thread.user_id == user_id).order_by(Thread.updated_at.desc()).limit(50)
    )
    threads = threads_result.scalars().all()

    await websocket.send_json({
        "type": "sync_data",
        "payload": {
            "threads": [
                {
                    "id": t.id,
                    "title": t.title,
                    "preview": t.preview,
                    "model": t.model,
                    "tokens_used": t.tokens_used,
                    "status": t.status,
                    "created_at": t.created_at,
                    "updated_at": t.updated_at,
                }
                for t in threads
            ],
            "events": [
                {
                    "id": e.id,
                    "thread_id": e.thread_id,
                    "event_type": e.event_type,
                    "sub_type": e.sub_type,
                    "payload": json.loads(e.payload_json) if e.payload_json else {},
                    "seq": e.seq,
                    "client_timestamp": e.client_timestamp,
                }
                for e in events
            ],
            "last_id": max((e.id for e in events), default=since_id),
        }
    })
