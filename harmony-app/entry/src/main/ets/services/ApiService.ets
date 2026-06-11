/**
 * REST API 服务 — 与 CodexSync 云端后端通信
 */

import http from '@ohos.net.http';
import { ThreadModel, EventModel, LoginResponse, UserProfileModel, SyncStatusModel } from '../models/Models';

const DEFAULT_BASE_URL = 'http://10.0.2.2:8000'; // 模拟器 -> 主机
const TOKEN_KEY = 'codex_sync_token';
const BASE_URL_KEY = 'codex_sync_base_url';

export class ApiService {
  private static instance: ApiService;
  private baseUrl: string = DEFAULT_BASE_URL;
  private token: string = '';
  private httpClient: http.HttpRequest;

  private constructor() {
    this.httpClient = http.createHttp();
    this.loadSaved();
  }

  static getInstance(): ApiService {
    if (!ApiService.instance) {
      ApiService.instance = new ApiService();
    }
    return ApiService.instance;
  }

  private loadSaved() {
    try {
      const prefs = AppStorage.get<string>(TOKEN_KEY);
      if (prefs) this.token = prefs;
      const url = AppStorage.get<string>(BASE_URL_KEY);
      if (url) this.baseUrl = url;
    } catch (e) {
      console.warn('ApiService: Failed to load saved prefs', e);
    }
  }

  setBaseUrl(url: string) {
    this.baseUrl = url.replace(/\/+$/, '');
    AppStorage.set<string>(BASE_URL_KEY, this.baseUrl);
  }

  getBaseUrl(): string {
    return this.baseUrl;
  }

  isAuthenticated(): boolean {
    return this.token.length > 0;
  }

  getToken(): string {
    return this.token;
  }

  // ─── Auth ───────────────────────────────────────────────────

  async login(email: string, password: string): Promise<LoginResponse> {
    const resp = await this.request('POST', '/api/auth/login', { email, password });
    const data = new LoginResponse(resp);
    if (data.accessToken) {
      this.token = data.accessToken;
      AppStorage.set<string>(TOKEN_KEY, this.token);
    }
    return data;
  }

  async register(email: string, password: string, displayName?: string): Promise<LoginResponse> {
    const body: Record<string, Object> = { email, password };
    if (displayName) body['display_name'] = displayName;
    const resp = await this.request('POST', '/api/auth/register', body);
    const data = new LoginResponse(resp);
    if (data.accessToken) {
      this.token = data.accessToken;
      AppStorage.set<string>(TOKEN_KEY, this.token);
    }
    return data;
  }

  logout() {
    this.token = '';
    AppStorage.set<string>(TOKEN_KEY, '');
  }

  // ─── Profile ────────────────────────────────────────────────

  async getProfile(): Promise<UserProfileModel> {
    const resp = await this.request('GET', '/api/user/profile');
    return new UserProfileModel(resp);
  }

  // ─── Threads ────────────────────────────────────────────────

  async getThreads(page: number = 1, pageSize: number = 20): Promise<ThreadModel[]> {
    const resp = await this.request('GET', '/api/threads?page=' + page + '&page_size=' + pageSize);
    const threads = resp['threads'] as Array<Record<string, Object>> ?? [];
    return threads.map((t: Record<string, Object>) => new ThreadModel(t));
  }

  async getThread(threadId: string): Promise<ThreadModel> {
    const resp = await this.request('GET', '/api/threads/' + threadId);
    return new ThreadModel(resp);
  }

  // ─── Events ─────────────────────────────────────────────────

  async getEvents(threadId: string, page: number = 1, pageSize: number = 100): Promise<EventModel[]> {
    const resp = await this.request('GET', '/api/threads/' + threadId + '/events?page=' + page + '&page_size=' + pageSize);
    const events = resp['events'] as Array<Record<string, Object>> ?? [];
    return events.map((e: Record<string, Object>) => new EventModel(e));
  }

  // ─── Sync ───────────────────────────────────────────────────

  async getSyncStatus(): Promise<SyncStatusModel> {
    const resp = await this.request('GET', '/api/sync/status');
    return new SyncStatusModel(resp);
  }

  // ─── Devices ────────────────────────────────────────────────

  async registerDevice(deviceName: string, deviceType: string = 'mobile'): Promise<string> {
    const resp = await this.request('POST', '/api/devices/register', {
      device_name: deviceName,
      device_type: deviceType,
    });
    return resp['id'] as string ?? '';
  }

  // ─── HTTP Core ──────────────────────────────────────────────

  private async request(method: string, path: string, body?: Record<string, Object>): Promise<Record<string, Object>> {
    const url = this.baseUrl + path;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (this.token) {
      headers['Authorization'] = 'Bearer ' + this.token;
    }

    return new Promise<Record<string, Object>>((resolve, reject) => {
      const extraOpts: Record<string, Object> = {
        method: method,
        header: headers,
        connectTimeout: 15000,
        readTimeout: 30000,
      };
      if (body) {
        extraOpts['extraData'] = JSON.stringify(body);
      }

      this.httpClient.request(url, extraOpts, (err: Error, data: http.HttpResponse) => {
        if (err) {
          reject(new Error('Network error: ' + JSON.stringify(err)));
          return;
        }
        if (data.responseCode === 401) {
          this.token = '';
          AppStorage.set<string>(TOKEN_KEY, '');
          reject(new Error('Unauthorized'));
          return;
        }
        if (data.responseCode < 200 || data.responseCode >= 300) {
          reject(new Error('HTTP ' + data.responseCode + ': ' + JSON.stringify(data.result)));
          return;
        }
        try {
          const result = JSON.parse(String(data.result));
          resolve(result);
        } catch (e) {
          reject(new Error('Failed to parse response: ' + String(data.result)));
        }
      });
    });
  }
}
