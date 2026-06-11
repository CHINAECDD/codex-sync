# CodexSync - 华为手机端 Codex 同步助手

## 系统架构

```
+-------------------+       +------------------+       +-------------------+
|   Desktop Agent   | <-->  |  Cloud Backend   | <--> |  HarmonyOS App    |
| (Python, 本地)    |       | (FastAPI, 云端)  |       | (ArkTS + ArkUI)   |
+-------------------+       +------------------+       +-------------------+
| 监听 Codex SQLite |       | REST API + WS    |       | 对话列表/详情     |
| 读取 JSONL 会话   |       | JWT 认证         |       | 任务状态/通知     |
| 增量同步到云端    |       | 数据持久化       |       | 消息推送/WS通信   |
+-------------------+       +------------------+       +-------------------+
```

## 组件

| 组件 | 技术栈 | 职责 |
|------|--------|------|
| 云端后端 | Python FastAPI + SQLite/PostgreSQL | REST API、WebSocket 实时通信、用户认证、数据持久化 |
| 桌面代理 | Python (watchdog + aiohttp) | 监听 Codex 本地数据变更，增量同步到云端 |
| 鸿蒙 App | ArkTS + ArkUI + @ohos.net.http | 实时查看对话、接收通知、发起任务指令 |

## 快速开始

详见各子目录的 README。
