"""CodexSync 桌面代理 — 主入口"""

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# 确保能找到 config
sys.path.insert(0, str(Path(__file__).parent))

import config
from codex_monitor import (
    get_threads_from_state, get_session_files, read_session_events,
    get_thread_rollout_path, extract_events_for_thread,
)
from sync_client import SyncClient

# 配置日志
log_level = getattr(logging, config.LOG_LEVEL.upper(), logging.INFO)
logging.basicConfig(
    level=log_level,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    filename=config.LOG_FILE if config.LOG_FILE else None,
)
if not config.LOG_FILE:
    logging.getLogger().addHandler(logging.StreamHandler())
logger = logging.getLogger("codex-sync.agent")


class AgentState:
    """跟踪同步状态"""

    def __init__(self, state_path: Path):
        self.path = state_path
        self.data: dict = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                with open(str(self.path), "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logger.warning(f"State file corrupt, resetting: {e}")
                self.data = {}
        else:
            self.data = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(str(self.path), "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def get_thread_seq(self, thread_id: str) -> int:
        return self.data.get("threads", {}).get(thread_id, {}).get("last_seq", -1)

    def set_thread_seq(self, thread_id: str, seq: int):
        if "threads" not in self.data:
            self.data["threads"] = {}
        if thread_id not in self.data["threads"]:
            self.data["threads"][thread_id] = {}
        self.data["threads"][thread_id]["last_seq"] = seq
        self.data["threads"][thread_id]["synced_at"] = datetime.now(timezone.utc).isoformat()
        self.save()

    def get_last_full_sync(self) -> float:
        return self.data.get("last_full_sync", 0.0)

    def set_last_full_sync(self, ts: float):
        self.data["last_full_sync"] = ts
        self.save()

    def add_sync_log(self, action: str, thread_id: str, count: int):
        if "sync_logs" not in self.data:
            self.data["sync_logs"] = []
        self.data["sync_logs"].append({
            "time": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "thread_id": thread_id,
            "count": count,
        })
        # 只保留最近 100 条
        if len(self.data["sync_logs"]) > 100:
            self.data["sync_logs"] = self.data["sync_logs"][-100:]
        self.save()


async def full_sync(client: SyncClient, state: AgentState):
    """全量同步：遍历所有 thread，上传新事件"""
    logger.info("Starting full sync...")
    threads = get_threads_from_state(config.STATE_DB)
    total_events = 0
    synced_threads = 0

    for thread in threads:
        thread_id = thread["id"]
        rollout_path = get_thread_rollout_path(thread)
        if not rollout_path or not Path(rollout_path).exists():
            continue

        last_seq = state.get_thread_seq(thread_id)
        new_events, max_seq = extract_events_for_thread(thread, last_seq)
        if not new_events:
            continue

        try:
            result = await client.upload_events(thread_id, new_events, seq_base=last_seq + 1)
            accepted = result.get("accepted", 0)
            if accepted > 0:
                state.set_thread_seq(thread_id, max_seq)
                state.add_sync_log("push", thread_id, accepted)
                total_events += accepted
                synced_threads += 1
                logger.info(f"  Synced thread {thread_id[:8]}: {accepted} events")
        except Exception as e:
            logger.error(f"  Failed to sync thread {thread_id[:8]}: {e}")

    state.set_last_full_sync(time.time())
    logger.info(f"Full sync complete: {synced_threads} threads, {total_events} events")


async def incremental_sync(client: SyncClient, state: AgentState):
    """增量同步：检查最新的会话文件"""
    logger.debug("Running incremental sync...")
    session_files = get_session_files(config.SESSIONS_DIR)
    if not session_files:
        return

    # 只看最新的几个文件
    recent = session_files[:5]
    for session_path in recent:
        # 从文件名提取 thread_id
        # rollout-2026-06-12T01-04-51-019eb7a4-ccab-7d81-beeb-63c3be5eab24.jsonl
        parts = session_path.stem.split("-")
        # thread_id 是最后一部分
        thread_id = parts[-1] if len(parts) > 1 else session_path.stem

        last_seq = state.get_thread_seq(thread_id)
        events = read_session_events(str(session_path))
        if not events:
            continue

        max_seq = len(events) - 1
        if last_seq >= max_seq:
            continue

        new_events = events[last_seq + 1:]
        try:
            result = await client.upload_events(thread_id, new_events, seq_base=last_seq + 1)
            accepted = result.get("accepted", 0)
            if accepted > 0:
                state.set_thread_seq(thread_id, max_seq)
                state.add_sync_log("push", thread_id, accepted)
                logger.info(f"Incremental sync: {thread_id[:8]} -> {accepted} events")
        except Exception as e:
            logger.error(f"Incremental sync failed for {thread_id[:8]}: {e}")


async def main():
    logger.info("=" * 40)
    logger.info("CodexSync Desktop Agent starting...")
    logger.info(f"  Codex home: {config.CODEX_HOME}")
    logger.info(f"  Cloud URL: {config.CLOUD_BASE_URL}")
    logger.info(f"  Poll interval: {config.POLL_INTERVAL_SECONDS}s")

    state = AgentState(config.STATE_FILE)
    client = SyncClient()

    # 健康检查
    healthy = await client.health_check()
    if not healthy:
        logger.warning(f"Cloud backend not reachable at {config.CLOUD_BASE_URL}")
        logger.warning("Agent will retry periodically...")
    else:
        logger.info("Cloud backend is reachable")

    # 认证
    if config.EMAIL and config.PASSWORD:
        authed = await client.authenticate(config.EMAIL, config.PASSWORD)
        if authed:
            device_id = await client.register_device(
                device_name=f"codex-desktop-{config.CODEX_HOME.name}",
                device_type="desktop",
            )
            logger.info(f"Device ID: {device_id}")
    else:
        logger.warning("No credentials configured. Set CODEX_SYNC_EMAIL and CODEX_SYNC_PASSWORD")

    # 初次全量同步
    if healthy:
        await full_sync(client, state)

    # 轮询循环
    logger.info(f"Entering poll loop (every {config.POLL_INTERVAL_SECONDS}s)...")
    while True:
        await asyncio.sleep(config.POLL_INTERVAL_SECONDS)

        # 先检查健康状态
        healthy = await client.health_check()
        if not healthy:
            logger.debug("Backend unreachable, skipping sync cycle")
            continue

        # 确保已认证
        if not client.token and config.EMAIL and config.PASSWORD:
            await client.authenticate(config.EMAIL, config.PASSWORD)

        try:
            await incremental_sync(client, state)
        except Exception as e:
            logger.error(f"Sync cycle error: {e}", exc_info=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Agent stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
