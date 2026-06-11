"""桌面代理配置"""

import os
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

# ─── Codex 本地数据路径 ───────────────────────────────────────────────────────

CODEX_HOME = Path(os.getenv("CODEX_HOME", str(Path.home() / ".codex")))

# SQLite 数据库路径
STATE_DB = CODEX_HOME / "state_5.sqlite"
MEMORIES_DB = CODEX_HOME / "memories_1.sqlite"
GOALS_DB = CODEX_HOME / "goals_1.sqlite"
LOGS_DB = CODEX_HOME / "logs_2.sqlite"

# 会话数据路径
SESSIONS_DIR = CODEX_HOME / "sessions"

# ─── 云端后端配置 ─────────────────────────────────────────────────────────────

CLOUD_BASE_URL = os.getenv("CLOUD_BASE_URL", "http://localhost:8000")
CLOUD_WS_URL = CLOUD_BASE_URL.replace("http://", "ws://").replace("https://", "wss://")

# 认证
EMAIL = os.getenv("CODEX_SYNC_EMAIL", "")
PASSWORD = os.getenv("CODEX_SYNC_PASSWORD", "")

# ─── 代理行为 ─────────────────────────────────────────────────────────────────

POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL", "30"))  # 轮询间隔
SYNC_BATCH_SIZE = int(os.getenv("SYNC_BATCH_SIZE", "200"))     # 每批同步事件数
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "5"))
RETRY_DELAY_SECONDS = int(os.getenv("RETRY_DELAY", "60"))

# ─── 状态跟踪 ─────────────────────────────────────────────────────────────────

STATE_FILE = Path(os.getenv("AGENT_STATE_FILE", str(Path.cwd() / "agent_state.json")))

# ─── 日志 ─────────────────────────────────────────────────────────────────────

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "")
