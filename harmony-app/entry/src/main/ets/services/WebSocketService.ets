/**
 * WebSocket 服务 — 实时接收推送通知和数据同步
 */

import webSocket from '@ohos.net.webSocket';

export class WebSocketService {
  private static instance: WebSocketService;
  private ws: webSocket.WebSocket | null = null;
  private baseWsUrl: string = '';
  private token: string = '';
  private reconnectTimer: number = -1;
  private listeners: Map<string, Function[]> = new Map();

  private constructor() {}

  static getInstance(): WebSocketService {
    if (!WebSocketService.instance) {
      WebSocketService.instance = new WebSocketService();
    }
    return WebSocketService.instance;
  }

  connect(baseUrl: string, token: string) {
    this.baseWsUrl = baseUrl.replace('http://', 'ws://').replace('https://', 'wss://');
    this.token = token;
    this.doConnect();
  }

  private doConnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }

    const url = this.baseWsUrl + '/ws?token=' + this.token;
    console.info('WebSocket: connecting to ' + url.replace(this.token, '***'));

    this.ws = webSocket.createWebSocket();
    this.ws.on('open', () => {
      console.info('WebSocket: connected');
      this.emit('connected', {});
    });
    this.ws.on('message', (data: string | ArrayBuffer) => {
      try {
        const msg = JSON.parse(String(data));
        this.handleMessage(msg);
      } catch (e) {
        console.error('WebSocket: parse error', e);
      }
    });
    this.ws.on('close', () => {
      console.info('WebSocket: closed');
      this.emit('disconnected', {});
      this.scheduleReconnect();
    });
    this.ws.on('error', (err: Error) => {
      console.error('WebSocket: error', JSON.stringify(err));
      this.scheduleReconnect();
    });

    this.ws.connect(url, (err: Error) => {
      if (err) {
        console.error('WebSocket: connect error', JSON.stringify(err));
        this.scheduleReconnect();
      }
    });
  }

  private handleMessage(msg: Record<string, Object>) {
    const type = msg['type'] as string ?? '';
    console.info('WebSocket: received type=' + type);
    this.emit(type, msg['payload'] ?? msg);
  }

  private scheduleReconnect() {
    if (this.reconnectTimer > 0) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = -1;
      if (this.token) {
        console.info('WebSocket: reconnecting...');
        this.doConnect();
      }
    }, 5000); // 5秒后重连
  }

  disconnect() {
    if (this.reconnectTimer > 0) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = -1;
    }
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.token = '';
  }

  // ─── 事件监听 ─────────────────────────────────────────────

  on(event: string, callback: Function) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, []);
    }
    this.listeners.get(event)!.push(callback);
  }

  off(event: string, callback: Function) {
    const cbs = this.listeners.get(event);
    if (cbs) {
      const idx = cbs.indexOf(callback);
      if (idx >= 0) cbs.splice(idx, 1);
    }
  }

  private emit(event: string, data: Object) {
    const cbs = this.listeners.get(event);
    if (cbs) {
      cbs.forEach(cb => {
        try { cb(data); } catch (e) { console.error('WebSocket: listener error', e); }
      });
    }
    // also emit 'all'
    const allCbs = this.listeners.get('*');
    if (allCbs) {
      allCbs.forEach(cb => {
        try { cb(event, data); } catch (e) { console.error('WebSocket: listener error', e); }
      });
    }
  }
}
