/**
 * CodexSync 数据模型
 */

// 会话线程
export class ThreadModel {
  id: string = ''
  title: string = ''
  preview: string = ''
  model: string = ''
  tokensUsed: number = 0
  firstUserMessage: string = ''
  status: string = 'active'
  createdAt: number = 0
  updatedAt: number = 0

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.id = data['id'] as string ?? ''
      this.title = data['title'] as string ?? ''
      this.preview = data['preview'] as string ?? ''
      this.model = data['model'] as string ?? ''
      this.tokensUsed = data['tokens_used'] as number ?? 0
      this.firstUserMessage = data['first_user_message'] as string ?? ''
      this.status = data['status'] as string ?? 'active'
      this.createdAt = data['created_at'] as number ?? 0
      this.updatedAt = data['updated_at'] as number ?? 0
    }
  }

  get displayTime(): string {
    if (!this.updatedAt) return ''
    const d = new Date(this.updatedAt * 1000)
    const now = new Date()
    const diff = now.getTime() - d.getTime()
    if (diff < 3600000) return Math.floor(diff / 60000) + '分钟前'
    if (diff < 86400000) return Math.floor(diff / 3600000) + '小时前'
    return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
  }
}

// 会话事件
export class EventModel {
  id: number = 0
  threadId: string = ''
  eventType: string = ''
  subType: string = ''
  payload: Record<string, Object> = {}
  seq: number = 0
  clientTimestamp: string = ''

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.id = data['id'] as number ?? 0
      this.threadId = data['thread_id'] as string ?? ''
      this.eventType = data['event_type'] as string ?? ''
      this.subType = data['sub_type'] as string ?? ''
      this.payload = data['payload'] as Record<string, Object> ?? {}
      this.seq = data['seq'] as number ?? 0
      this.clientTimestamp = data['client_timestamp'] as string ?? ''
    }
  }

  get isUserMessage(): boolean {
    return this.subType === 'user_message'
  }

  get isAgentMessage(): boolean {
    return this.subType === 'agent_message'
  }

  get isAgentReasoning(): boolean {
    return this.subType === 'agent_reasoning'
  }

  get isTokenCount(): boolean {
    return this.subType === 'token_count'
  }

  get messageText(): string {
    const msg = this.payload['message'] as string
    return msg ?? ''
  }
}

// 同步状态
export class SyncStatusModel {
  syncedThreads: number = 0
  pendingEvents: number = 0
  lastSyncAt: string = ''

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.syncedThreads = data['synced_threads'] as number ?? 0
      this.pendingEvents = data['pending_events'] as number ?? 0
      this.lastSyncAt = data['last_sync_at'] as string ?? ''
    }
  }
}

// 用户资料
export class UserProfileModel {
  id: string = ''
  email: string = ''
  displayName: string = ''
  createdAt: string = ''
  deviceCount: number = 0
  threadCount: number = 0

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.id = data['id'] as string ?? ''
      this.email = data['email'] as string ?? ''
      this.displayName = data['display_name'] as string ?? ''
      this.createdAt = data['created_at'] as string ?? ''
      this.deviceCount = data['device_count'] as number ?? 0
      this.threadCount = data['thread_count'] as number ?? 0
    }
  }
}

// WebSocket 消息
export class WSMessage {
  type: string = ''
  payload: Record<string, Object> = {}

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.type = data['type'] as string ?? ''
      this.payload = data['payload'] as Record<string, Object> ?? {}
    }
  }
}

// 登录响应
export class LoginResponse {
  accessToken: string = ''
  tokenType: string = 'bearer'

  constructor(data?: Record<string, Object>) {
    if (data) {
      this.accessToken = data['access_token'] as string ?? ''
      this.tokenType = data['token_type'] as string ?? 'bearer'
    }
  }
}
