/**
 * CodexSync 鸿蒙 App 页面 — 包含所有视图
 */

import router from '@ohos.router';
import { ApiService } from '../services/ApiService';
import { WebSocketService } from '../services/WebSocketService';
import { ThreadModel, EventModel } from '../models/Models';

// ═══════════════════════════════════════════════════════════════
// Login / Register Page
// ═══════════════════════════════════════════════════════════════

@Component
export struct LoginView {
  @State email: string = ''
  @State password: string = ''
  @State displayName: string = ''
  @State isRegister: boolean = false
  @State isLoading: boolean = false
  @State errorMsg: string = ''
  @State serverUrl: string = 'http://10.0.2.2:8000'
  private api: ApiService = ApiService.getInstance()
  callback?: (page: string) => void

  build() {
    Column() {
      // Title
      Text('CodexSync')
        .fontSize(32)
        .fontWeight(FontWeight.Bold)
        .margin({ top: 48, bottom: 8 })

      Text('手机上的 Codex 助手')
        .fontSize(14)
        .fontColor('#888888')
        .margin({ bottom: 32 })

      // Server URL
      TextInput({ placeholder: '服务器地址', text: this.serverUrl })
        .width('85%')
        .height(48)
        .margin({ bottom: 12 })
        .onChange((v) => { this.serverUrl = v })

      // Email
      TextInput({ placeholder: '邮箱', text: this.email })
        .width('85%')
        .height(48)
        .margin({ bottom: 12 })
        .onChange((v) => { this.email = v })

      // Password
      TextInput({ placeholder: '密码', text: this.password })
        .width('85%')
        .height(48)
        .type(InputType.Password)
        .margin({ bottom: 12 })
        .onChange((v) => { this.password = v })

      // Display name (register only)
      if (this.isRegister) {
        TextInput({ placeholder: '显示名称（可选）', text: this.displayName })
          .width('85%')
          .height(48)
          .margin({ bottom: 12 })
          .onChange((v) => { this.displayName = v })
      }

      // Error message
      if (this.errorMsg.length > 0) {
        Text(this.errorMsg)
          .fontSize(12)
          .fontColor('#E53935')
          .margin({ bottom: 8 })
      }

      // Login/Register button
      Button(this.isRegister ? '注册并登录' : '登录')
        .width('85%')
        .height(48)
        .backgroundColor('#007AFF')
        .fontColor('white')
        .borderRadius(8)
        .margin({ top: 8, bottom: 12 })
        .onClick(() => { this.handleAuth() })

      // Toggle
      Text(this.isRegister ? '已有账号？登录' : '没有账号？注册')
        .fontSize(14)
        .fontColor('#007AFF')
        .onClick(() => { this.isRegister = !this.isRegister })
    }
    .width('100%')
    .height('100%')
    .justifyContent(FlexAlign.Start)
  }

  async handleAuth() {
    if (!this.email || !this.password) {
      this.errorMsg = '请填写邮箱和密码'
      return
    }
    this.isLoading = true
    this.errorMsg = ''

    this.api.setBaseUrl(this.serverUrl)

    try {
      if (this.isRegister) {
        await this.api.register(this.email, this.password, this.displayName)
      } else {
        await this.api.login(this.email, this.password)
      }
      // 成功后导航到主页面
      AppStorage.set<string>('auto_connect', 'true')
      if (this.callback) this.callback('allThreads')
    } catch (e: Error) {
      this.errorMsg = e.message ?? '连接失败，请检查服务器地址'
    } finally {
      this.isLoading = false
    }
  }
}

// ═══════════════════════════════════════════════════════════════
// All Threads (Chat List) View
// ═══════════════════════════════════════════════════════════════

@Component
export struct AllThreadsView {
  @State threads: ThreadModel[] = []
  @State isLoading: boolean = true
  @State errorMsg: string = ''
  @StorageLink('auth_token') authToken: string = ''
  private api: ApiService = ApiService.getInstance()
  callback?: (page: string) => void

  aboutToAppear() {
    this.loadThreads()
    this.connectWebSocket()
  }

  connectWebSocket() {
    if (!this.api.isAuthenticated()) return
    const ws = WebSocketService.getInstance()
    ws.connect(this.api.getBaseUrl(), this.api.getToken())
    ws.on('thread_updated', () => { this.loadThreads() })
  }

  async loadThreads() {
    this.isLoading = true
    this.errorMsg = ''
    try {
      this.threads = await this.api.getThreads(1, 50)
    } catch (e: Error) {
      if (e.message?.includes('Unauthorized')) {
        if (this.callback) this.callback('login')
        return
      }
      this.errorMsg = '加载失败: ' + (e.message ?? '')
    } finally {
      this.isLoading = false
    }
  }

  formatTokens(count: number): string {
    if (count >= 1000000) return (count / 1000000).toFixed(1) + 'M'
    if (count >= 1000) return (count / 1000).toFixed(0) + 'K'
    return String(count)
  }

  build() {
    Column() {
      // Header
      Row() {
        Text('CodexSync')
          .fontSize(20)
          .fontWeight(FontWeight.Bold)
        Blank()
        Image(('app.media.ic_settings'))
          .width(24)
          .height(24)
          .onClick(() => { if (this.callback) this.callback('about') })
      }
      .width('100%')
      .padding({ left: 16, right: 16, top: 12, bottom: 8 })

      if (this.errorMsg.length > 0) {
        Text(this.errorMsg)
          .fontSize(12)
          .fontColor('#E53935')
          .margin({ left: 16, bottom: 8 })
      }

      if (this.isLoading) {
        LoadingProgress()
          .width(32).height(32)
          .margin({ top: 48 })
      } else if (this.threads.length === 0) {
        Column() {
          Text('暂无对话记录')
            .fontSize(16)
            .fontColor('#999999')
          Text('请确保桌面代理正在运行并已完成同步')
            .fontSize(12)
            .fontColor('#BBBBBB')
            .margin({ top: 8 })
        }
        .margin({ top: 48 })
      } else {
        List({ space: 8 }) {
          ForEach(this.threads, (thread: ThreadModel, index: number) => {
            ListItem() {
              ThreadCard({
                thread: thread,
                onClick: () => {
                  AppStorage.set<string>('current_thread_id', thread.id)
                  if (this.callback) this.callback('threadDetail')
                }
              })
            }
          })
        }
        .width('100%')
        .padding({ left: 12, right: 12 })
      }

      // Pull to refresh (简单的重新加载按钮)
      Button('刷新')
        .width('90%')
        .height(40)
        .fontSize(14)
        .backgroundColor('#F0F0F0')
        .fontColor('#333333')
        .borderRadius(8)
        .margin({ top: 8, bottom: 16 })
        .onClick(() => { this.loadThreads() })
    }
    .width('100%')
    .height('100%')
    .backgroundColor('#F5F5F5')
  }
}

// ─── Thread Card Component ────────────────────────────────────

@Component
struct ThreadCard {
  thread: ThreadModel = new ThreadModel()
  onClick?: () => void

  build() {
    Row() {
      // Status indicator
      Column() {
        Circle()
          .width(10)
          .height(10)
          .fill(this.thread.status === 'active' ? '#4CAF50' : '#BDBDBD')
      }
      .width(24)
      .height(24)
      .justifyContent(FlexAlign.Center)

      Column() {
        Text(this.thread.title || '无标题')
          .fontSize(15)
          .fontWeight(FontWeight.Medium)
          .maxLines(1)
          .textOverflow({ overflow: TextOverflow.Ellipsis })
          .width('100%')

        if (this.thread.preview) {
          Text(this.thread.preview)
            .fontSize(12)
            .fontColor('#888888')
            .maxLines(2)
            .textOverflow({ overflow: TextOverflow.Ellipsis })
            .margin({ top: 4 })
            .width('100%')
        }

        Row() {
          Text(this.thread.model || '')
            .fontSize(11)
            .fontColor('#AAAAAA')
          Blank()
          Text(this.formatTokens(this.thread.tokensUsed) + ' tokens')
            .fontSize(11)
            .fontColor('#AAAAAA')
          Text(this.thread.displayTime)
            .fontSize(11)
            .fontColor('#AAAAAA')
            .margin({ left: 8 })
        }
        .width('100%')
        .margin({ top: 4 })
      }
      .layoutWeight(1)
      .margin({ left: 8 })

      Image(('app.media.ic_chevron_right'))
        .width(16)
        .height(16)
        .fillColor('#CCCCCC')
    }
    .width('100%')
    .padding(12)
    .backgroundColor('white')
    .borderRadius(10)
    .shadow({ radius: 2, color: '#10000000', offsetX: 0, offsetY: 1 })
    .onClick(() => { if (this.onClick) this.onClick() })
  }

  formatTokens(count: number): string {
    if (count >= 1000000) return (count / 1000000).toFixed(1) + 'M'
    if (count >= 1000) return (count / 1000).toFixed(0) + 'K'
    return String(count)
  }
}

// ═══════════════════════════════════════════════════════════════
// Thread Detail View
// ═══════════════════════════════════════════════════════════════

@Component
export struct ThreadDetailView {
  @StorageLink('current_thread_id') threadId: string = ''
  @State thread: ThreadModel = new ThreadModel()
  @State events: EventModel[] = []
  @State isLoading: boolean = true
  private api: ApiService = ApiService.getInstance()
  callback?: (page: string) => void

  aboutToAppear() {
    this.loadData()
  }

  async loadData() {
    if (!this.threadId) return
    this.isLoading = true
    try {
      this.thread = await this.api.getThread(this.threadId)
      this.events = await this.api.getEvents(this.threadId, 1, 200)
    } catch (e) {
      console.error('Failed to load thread data', e)
    } finally {
      this.isLoading = false
    }
  }

  build() {
    Column() {
      // Header
      Row() {
        Image(('app.media.ic_back'))
          .width(24)
          .height(24)
          .onClick(() => { if (this.callback) this.callback('allThreads') })
          .margin({ right: 8 })

        Text(this.thread.title || '对话详情')
          .fontSize(18)
          .fontWeight(FontWeight.Bold)
          .maxLines(1)
          .textOverflow({ overflow: TextOverflow.Ellipsis })
          .layoutWeight(1)
      }
      .width('100%')
      .padding({ left: 12, right: 16, top: 12, bottom: 8 })

      if (this.isLoading) {
        LoadingProgress()
          .width(32).height(32)
          .margin({ top: 48 })
      } else if (this.events.length === 0) {
        Text('该对话没有事件记录')
          .fontSize(14)
          .fontColor('#999999')
          .margin({ top: 48 })
      } else {
        List({ space: 6 }) {
          ForEach(this.events, (event: EventModel, index: number) => {
            ListItem() {
              EventBubble({ event: event })
            }
          })
        }
        .width('100%')
        .padding({ left: 12, right: 12 })
      }
    }
    .width('100%')
    .height('100%')
    .backgroundColor('#F5F5F5')
  }
}

// ─── Event Bubble Component ───────────────────────────────────

@Component
struct EventBubble {
  event: EventModel = new EventModel()

  build() {
    if (this.event.isUserMessage) {
      // User message bubble (right aligned)
      Row() {
        Blank()
        Column() {
          Text(this.event.messageText)
            .fontSize(14)
            .fontColor('white')
          Text('你')
            .fontSize(10)
            .fontColor('#D0D0FF')
            .margin({ top: 4 })
        }
        .backgroundColor('#007AFF')
        .borderRadius(12)
        .padding(12)
        .maxWidth('75%')
      }
      .width('100%')
      .padding({ left: 24, right: 8 })

    } else if (this.event.isAgentMessage) {
      // Agent message bubble (left aligned)
      Row() {
        Column() {
          Text(this.event.messageText)
            .fontSize(14)
          Text('Codex')
            .fontSize(10)
            .fontColor('#888888')
            .margin({ top: 4 })
        }
        .backgroundColor('white')
        .borderRadius(12)
        .padding(12)
        .maxWidth('75%')
        Blank()
      }
      .width('100%')
      .padding({ left: 8, right: 24 })

    } else if (this.event.isAgentReasoning) {
      // Reasoning text (subtle, italic)
      Row() {
        Text('思考中... ' + (this.event.messageText || '').slice(0, 100))
          .fontSize(12)
          .fontColor('#999999')
          .fontStyle(FontStyle.Italic)
          .maxLines(3)
          .textOverflow({ overflow: TextOverflow.Ellipsis })
        Blank()
      }
      .width('100%')
      .padding({ left: 24, right: 24 })

    } else {
      // Other events (system info)
      Row() {
        Text(this.event.eventType + (this.event.subType ? ' / ' + this.event.subType : ''))
          .fontSize(11)
          .fontColor('#AAAAAA')
        Blank()
      }
      .width('100%')
      .padding({ left: 16, right: 16 })
    }
  }
}

// ═══════════════════════════════════════════════════════════════
// Add Server View
// ═══════════════════════════════════════════════════════════════

@Component
export struct AddServerView {
  @State serverUrl: string = ''
  @StorageLink('api_base_url') savedUrl: string = ''
  @State testResult: string = ''
  private api: ApiService = ApiService.getInstance()
  callback?: (page: string) => void

  build() {
    Column() {
      // Header
      Row() {
        Image(('app.media.ic_back'))
          .width(24)
          .height(24)
          .onClick(() => { if (this.callback) this.callback('allThreads') })
          .margin({ right: 8 })
        Text('服务器设置')
          .fontSize(18)
          .fontWeight(FontWeight.Bold)
      }
      .width('100%')
      .padding({ left: 12, right: 16, top: 12, bottom: 16 })

      Text('当前服务器')
        .fontSize(14)
        .fontColor('#666666')
        .width('100%')
        .padding({ left: 16 })

      Text(this.savedUrl || '未设置')
        .fontSize(16)
        .width('100%')
        .padding({ left: 16, top: 8, bottom: 16 })

      Text('修改服务器地址')
        .fontSize(14)
        .fontColor('#666666')
        .width('100%')
        .padding({ left: 16, top: 8 })

      TextInput({ placeholder: 'http://your-server:8000', text: this.serverUrl })
        .width('90%')
        .height(48)
        .margin({ top: 8, bottom: 12 })

      Button('测试连接')
        .width('90%')
        .height(44)
        .backgroundColor('#007AFF')
        .fontColor('white')
        .borderRadius(8)
        .onClick(async () => {
          if (!this.serverUrl) return
          try {
            this.api.setBaseUrl(this.serverUrl)
            const resp = await this.api.request
            this.testResult = '连接成功！'
          } catch (e) {
            this.testResult = '连接失败: ' + String(e)
          }
        })

      if (this.testResult.length > 0) {
        Text(this.testResult)
          .fontSize(12)
          .fontColor(this.testResult.includes('成功') ? '#4CAF50' : '#E53935')
          .margin({ top: 8 })
      }

      Button('保存并返回')
        .width('90%')
        .height(44)
        .backgroundColor('#34C759')
        .fontColor('white')
        .borderRadius(8)
        .margin({ top: 16 })
        .onClick(() => {
          if (this.serverUrl) {
            this.api.setBaseUrl(this.serverUrl)
          }
          if (this.callback) this.callback('allThreads')
        })
    }
    .width('100%')
    .height('100%')
    .backgroundColor('#F5F5F5')
  }
}

// ═══════════════════════════════════════════════════════════════
// About / Settings View
// ═══════════════════════════════════════════════════════════════

@Component
export struct AboutView {
  @State profile: Record<string, Object> = {}
  @State deviceCount: number = 0
  private api: ApiService = ApiService.getInstance()
  callback?: (page: string) => void

  aboutToAppear() {
    this.loadProfile()
  }

  async loadProfile() {
    try {
      const p = await this.api.getProfile()
      this.profile = {
        'email': p.email,
        'display_name': p.displayName,
        'thread_count': p.threadCount,
        'device_count': p.deviceCount
      }
      this.deviceCount = p.deviceCount
    } catch (e) {
      console.error('Failed to load profile', e)
    }
  }

  build() {
    Column() {
      // Header
      Row() {
        Image(('app.media.ic_back'))
          .width(24)
          .height(24)
          .onClick(() => { if (this.callback) this.callback('allThreads') })
          .margin({ right: 8 })
        Text('设置')
          .fontSize(18)
          .fontWeight(FontWeight.Bold)
        Blank()
        Text('退出登录')
          .fontSize(14)
          .fontColor('#E53935')
          .onClick(() => {
            this.api.logout()
            if (this.callback) this.callback('login')
          })
      }
      .width('100%')
      .padding({ left: 12, right: 16, top: 12, bottom: 8 })

      // Profile card
      Column() {
        Text('账号信息')
          .fontSize(16)
          .fontWeight(FontWeight.Medium)
          .width('100%')

        ProfileRow('邮箱', String(this.profile['email'] ?? ''))
        ProfileRow('显示名称', String(this.profile['display_name'] ?? ''))
        ProfileRow('关联设备', String(this.deviceCount) + ' 台')
        ProfileRow('同步对话', String(this.profile['thread_count'] ?? 0) + ' 个')
      }
      .width('90%')
      .backgroundColor('white')
      .borderRadius(12)
      .padding(16)
      .margin({ top: 16 })

      // Help section
      Column() {
        Text('帮助')
          .fontSize(16)
          .fontWeight(FontWeight.Medium)
          .width('100%')
          .margin({ bottom: 8 })

        Text('1. 在电脑上部署云端后端')
          .fontSize(13)
          .fontColor('#666666')
          .width('100%')
        Text('2. 运行桌面代理同步数据')
          .fontSize(13)
          .fontColor('#666666')
          .width('100%')
        Text('3. 在此 App 中登录并查看')
          .fontSize(13)
          .fontColor('#666666')
          .width('100%')
      }
      .width('90%')
      .backgroundColor('white')
      .borderRadius(12)
      .padding(16)
      .margin({ top: 12 })

      // Server
      Button('服务器设置')
        .width('90%')
        .height(44)
        .backgroundColor('white')
        .fontColor('#333333')
        .borderRadius(8)
        .margin({ top: 12 })
        .onClick(() => { if (this.callback) this.callback('addServer') })

      Text('CodexSync v1.0.0')
        .fontSize(12)
        .fontColor('#CCCCCC')
        .margin({ top: 24 })
    }
    .width('100%')
    .height('100%')
    .backgroundColor('#F5F5F5')
  }
}

// ─── Profile Row Component ────────────────────────────────────

@Component
struct ProfileRow {
  label: string = ''
  value: string = ''

  build() {
    Row() {
      Text(this.label)
        .fontSize(14)
        .fontColor('#666666')
      Blank()
      Text(this.value)
        .fontSize(14)
        .fontColor('#333333')
    }
    .width('100%')
    .margin({ top: 6, bottom: 6 })
  }
}

// ═══════════════════════════════════════════════════════════════
// 导出所有视图
// ═══════════════════════════════════════════════════════════════

export default { LoginView, AllThreadsView, ThreadDetailView, AddServerView, AboutView }
