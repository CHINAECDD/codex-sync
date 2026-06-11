/**
 * CodexSync 鸿蒙 App — 入口
 * 各页面通过 router 导航
 */

// AppStorage 全局存储
AppStorage.setOrCreate<string>('api_base_url', 'http://10.0.2.2:8000');
AppStorage.setOrCreate<string>('auth_token', '');
AppStorage.setOrCreate<string>('current_thread_id', '');
AppStorage.setOrCreate<number>('last_sync_event_id', 0);

@Entry
@Component
struct CodexSyncApp {
  @State currentPage: string = 'login'

  build() {
    Row() {
      if (this.currentPage === 'allThreads') {
        AllThreadsView({ onNavigate: (page) => { this.currentPage = page } })
      } else if (this.currentPage === 'threadDetail') {
        ThreadDetailView({ onNavigate: (page) => { this.currentPage = page } })
      } else if (this.currentPage === 'addServer') {
        AddServerView({ onNavigate: (page) => { this.currentPage = page } })
      } else if (this.currentPage === 'about') {
        AboutView({ onNavigate: (page) => { this.currentPage = page } })
      } else {
        LoginView({ onNavigate: (page) => { this.currentPage = page } })
      }
    }
    .width('100%')
    .height('100%')
  }
}
