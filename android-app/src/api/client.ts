/**
 * HTTP client: base URL from settings, bearer token, automatic refresh,
 * friendly errors. Never contains API keys — all AI keys stay on the server.
 */
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import type { Tokens } from '../types';

export class ApiError extends Error {
  status: number;
  code: string;
  retryable: boolean;
  constructor(status: number, code: string, message: string, retryable = false) {
    super(message);
    this.status = status;
    this.code = code;
    this.retryable = retryable;
  }
}

export class OfflineError extends ApiError {
  constructor(message = 'Cannot reach the Suno Saathi server. Check that the backend is running and the server address in Settings is correct.') {
    super(0, 'offline', message, true);
  }
}

export function baseUrl(): string {
  return useApp.getState().serverUrl.replace(/\/+$/, '');
}

export function absoluteUrl(path: string): string {
  return path.startsWith('http') ? path : `${baseUrl()}${path}`;
}

let refreshing: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  const rt = useAuth.getState().refreshToken;
  if (!rt) return false;
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const r = await fetchWithTimeout(`${baseUrl()}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: rt }),
        });
        if (!r.ok) {
          if (r.status === 401) await useAuth.getState().clear();
          return false;
        }
        await useAuth.getState().saveTokens((await r.json()) as Tokens);
        return true;
      } catch {
        return false;
      } finally {
        setTimeout(() => (refreshing = null), 0);
      }
    })();
  }
  return refreshing;
}

async function fetchWithTimeout(url: string, init: RequestInit, timeoutMs = 60000): Promise<Response> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: ctrl.signal });
  } catch (e: any) {
    if (e?.name === 'AbortError') throw new ApiError(0, 'timeout', 'The server took too long to respond. Please try again.', true);
    throw new OfflineError();
  } finally {
    clearTimeout(timer);
  }
}

export interface RequestOpts {
  method?: string;
  body?: any;
  form?: FormData;
  auth?: boolean;
  timeoutMs?: number;
  raw?: boolean;
}

export async function api<T = any>(path: string, opts: RequestOpts = {}): Promise<T> {
  const { method = 'GET', body, form, auth = true, timeoutMs = 60000, raw = false } = opts;
  const doFetch = async () => {
    const headers: Record<string, string> = { Accept: 'application/json' };
    const token = useAuth.getState().accessToken;
    if (auth && token) headers.Authorization = `Bearer ${token}`;
    let payload: any;
    if (form) payload = form;
    else if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    return fetchWithTimeout(`${baseUrl()}${path}`, { method, headers, body: payload }, timeoutMs);
  };
  let res = await doFetch();
  if (res.status === 401 && auth && (await tryRefresh())) res = await doFetch();
  if (raw) return res as unknown as T;
  if (res.status === 204) return undefined as T;
  let data: any = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    const d = data?.detail;
    const msg = typeof d === 'string' ? d : d?.message || `Request failed (${res.status})`;
    throw new ApiError(res.status, d?.code || 'error', msg, !!d?.retryable);
  }
  return data as T;
}

/** Multipart file field for React Native's FormData. */
export function fileField(uri: string, name: string, type: string) {
  return { uri, name, type } as any;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return 'Something went wrong.';
}
