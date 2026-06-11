"""Codex 本地数据读取与监控"""

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

logger = logging.getLogger("codex-sync.monitor")


def get_threads_from_state(state_db: Path) -> List[Dict[str, Any]]:
    """从 state_5.sqlite 读取所有 thread 元数据"""
    if not state_db.exists():
        logger.warning(f"State DB not found: {state_db}")
        return []

    conn = sqlite3.connect(str(state_db))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT id, title, created_at, updated_at, tokens_used,
                   first_user_message, preview, model, model_provider,
                   thread_source, rollout_path
            FROM threads
            ORDER BY updated_at DESC
        """)
        threads = []
        for row in cursor.fetchall():
            thread = dict(row)
            # rollout_path 指向 session JSONL 文件
            threads.append(thread)
        return threads
    finally:
        conn.close()


def read_session_events(rollout_path: str, max_events: int = 0) -> List[Dict[str, Any]]:
    """从 JSONL 会话文件读取事件列表"""
    path = Path(rollout_path)
    if not path.exists():
        logger.warning(f"Session file not found: {path}")
        return []

    events = []
    try:
        with open(str(path), "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    events.append(event)
                except json.JSONDecodeError as e:
                    logger.warning(f"JSON parse error in {path}: {e}")
                    continue
    except Exception as e:
        logger.error(f"Error reading session file {path}: {e}")
        return []

    if max_events > 0:
        return events[:max_events]
    return events


def get_session_files(sessions_dir: Path) -> List[Path]:
    """递归获取所有 JSONL 会话文件，按修改时间倒序"""
    if not sessions_dir.exists():
        logger.warning(f"Sessions directory not found: {sessions_dir}")
        return []

    files = list(sessions_dir.rglob("*.jsonl"))
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return files


def get_thread_rollout_path(thread: Dict[str, Any]) -> Optional[str]:
    """从 thread 数据中获取 rollout_path"""
    return thread.get("rollout_path")


def extract_events_for_thread(
    thread: Dict[str, Any],
    last_synced_seq: int = -1,
) -> Tuple[List[Dict[str, Any]], int]:
    """读取 thread 的事件列表，从 last_synced_seq 之后开始返回"""
    rollout_path = get_thread_rollout_path(thread)
    if not rollout_path:
        return [], -1

    all_events = read_session_events(rollout_path)
    if not all_events:
        return [], -1

    max_seq = len(all_events) - 1
    if last_synced_seq >= max_seq:
        return [], max_seq

    new_events = all_events[last_synced_seq + 1:]
    return new_events, max_seq


def get_session_files_since(sessions_dir: Path, since: float = 0) -> List[Path]:
    """获取 since 时间戳之后修改过的会话文件"""
    all_files = get_session_files(sessions_dir)
    return [f for f in all_files if f.stat().st_mtime > since]


def get_threads_with_events(state_db: Path) -> Generator[Dict[str, Any], None, None]:
    """获取所有非空的 thread（有 session 文件）"""
    threads = get_threads_from_state(state_db)
    for thread in threads:
        rp = get_thread_rollout_path(thread)
        if rp and Path(rp).exists():
            yield thread


def compute_session_summary(session_path: Path) -> Dict[str, Any]:
    """从 session 文件中提取摘要信息"""
    meta = {"event_count": 0, "user_messages": 0, "agent_messages": 0, "token_usages": []}
    if not session_path.exists():
        return meta

    try:
        with open(str(session_path), "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                meta["event_count"] += 1
                try:
                    event = json.loads(line)
                    if event.get("type") == "event_msg":
                        sub = event.get("payload", {})
                        if isinstance(sub, dict):
                            st = sub.get("type")
                            if st == "user_message":
                                meta["user_messages"] += 1
                            elif st == "agent_message":
                                meta["agent_messages"] += 1
                            elif st == "token_count":
                                info = sub.get("info", {})
                                meta["token_usages"].append(info.get("total_token_usage", {}))
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        logger.warning(f"Error reading {session_path}: {e}")

    return meta
