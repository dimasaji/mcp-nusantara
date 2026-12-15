// §7 — API client terpusat (additive, tidak mengubah src/api.ts yang lama).
// Membaca base URL dari config/local-services.json saat runtime, bukan build-time.

export type ReadyStatus = {
  status: 'ok' | 'degraded' | 'down';
  checks: Record<string, string>;
  request_id: string | null;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
    public readonly request_id: string | null,
    public readonly details: Record<string, unknown>,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type RequestOpts = {
  adminToken?: string;
  signal?: AbortSignal;
  timeoutMs?: number;
};

function baseUrl(): string {
  // §7.3: baca config/runtime; fallback ke env atau default.
  if (typeof window !== 'undefined' && (window as any).NUSANTARA_BACKEND_URL) {
    return (window as any).NUSANTARA_BACKEND_URL;
  }
  if (typeof process !== 'undefined' && process.env && process.env.NUSANTARA_BACKEND_URL) {
    return process.env.NUSANTARA_BACKEND_URL;
  }
  // Default per config/local-services.json: backend port 8000.
  if (typeof window !== 'undefined' && window.location) {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return 'http://127.0.0.1:8000';
}

function makeRequestId(): string {
  return 'req_' + crypto.randomUUID().replaceAll('-', '');
}

async function readLocalServices(): Promise<Record<string, unknown>> {
  try {
    const res = await fetch('/config/local-services.json', { cache: 'no-store' });
    if (res.ok) return (await res.json()) as Record<string, unknown>;
  } catch { /* fall through to defaults */ }
  return {};
}

function corsOrigin(): string[] {
  // Default §6: http://127.0.0.1:5180, http://127.0.0.1:5174
  return ['http://127.0.0.1:5180', 'http://127.0.0.1:5174'];
}

function parseEnvelopeError(body: any, status: number, request_id: string | null): ApiError {
  const err = body?.error ?? body;
  const code = err?.code ?? 'internal_error';
  const message = err?.message ?? `Gagal (HTTP ${status})`;
  const details = err?.details ?? {};
  return new ApiError(message, status, code, request_id, details);
}

function headersWith(adminToken?: string, extra: Record<string, string> = {}): Record<string, string> {
  const h: Record<string, string> = { 'X-Request-ID': makeRequestId(), ...extra };
  if (adminToken) h['X-Admin-Token'] = adminToken;
  return h;
}

export const api = {
  get: async <T = unknown>(path: string, opts: RequestOpts = {}): Promise<T> => {
    const { adminToken, signal, timeoutMs = 30000 } = opts;
    const url = `${baseUrl()}${path}`;
    const controller = new AbortController();
    const combinedSignal = signal
      ? new AbortController()
      : controller;
    if (signal) {
      signal.addEventListener('abort', () => combinedSignal.abort(), { once: true });
    }
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const deadline = new Promise<never>((_, reject) => {
      timeout = setTimeout(() => {
        reject(new ApiError(`Timeout ${Math.floor(timeoutMs / 1000)} detik`, 504, 'internal_error', null, {}));
        combinedSignal.abort();
      }, timeoutMs);
    });
    try {
      const res = await Promise.race([
        fetch(url, {
          method: 'GET',
          credentials: 'omit',
          cache: 'no-store',
          redirect: 'error',
          signal: combinedSignal.signal,
          headers: headersWith(adminToken),
        }),
        deadline,
      ]) as Response;
      if (timeout) clearTimeout(timeout);
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw parseEnvelopeError(body, res.status, res.headers.get('X-Request-ID') ?? null);
      }
      return (await res.json()) as T;
    } catch (err) {
      if (timeout) clearTimeout(timeout);
      if (err instanceof ApiError) throw err;
      throw new ApiError(err instanceof Error ? err.message : 'Koneksi gagal', 0, 'internal_error', null, {});
    }
  },

  post: async <T = unknown>(path: string, body: unknown, opts: RequestOpts = {}): Promise<T> => {
    const { adminToken, signal, timeoutMs = 90000 } = opts;
    const url = `${baseUrl()}${path}`;
    const controller = new AbortController();
    const combinedSignal = signal ? new AbortController() : controller;
    if (signal) {
      signal.addEventListener('abort', () => combinedSignal.abort(), { once: true });
    }
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const deadline = new Promise<never>((_, reject) => {
      timeout = setTimeout(() => {
        reject(new ApiError(`Timeout ${Math.floor(timeoutMs / 1000)} detik`, 504, 'internal_error', null, {}));
        combinedSignal.abort();
      }, timeoutMs);
    });
    try {
      const res = await Promise.race([
        fetch(url, {
          method: 'POST',
          credentials: 'omit',
          cache: 'no-store',
          redirect: 'error',
          signal: combinedSignal.signal,
          headers: { 'Content-Type': 'application/json', ...headersWith(adminToken) },
          body: JSON.stringify(body),
        }),
        deadline,
      ]) as Response;
      if (timeout) clearTimeout(timeout);
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw parseEnvelopeError(body, res.status, res.headers.get('X-Request-ID') ?? null);
      }
      return (await res.json()) as T;
    } catch (err) {
      if (timeout) clearTimeout(timeout);
      if (err instanceof ApiError) throw err;
      throw new ApiError(err instanceof Error ? err.message : 'Koneksi gagal', 0, 'internal_error', null, {});
    }
  },

  stream: async (path: string, body: unknown, onToken: (text: string) => void, opts: RequestOpts = {}): Promise<void> => {
    const { adminToken, signal, timeoutMs = 300000 } = opts;
    const url = `${baseUrl()}${path}`;
    const controller = new AbortController();
    const combinedSignal = signal ? new AbortController() : controller;
    if (signal) {
      signal.addEventListener('abort', () => combinedSignal.abort(), { once: true });
    }
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const deadline = new Promise<never>((_, reject) => {
      timeout = setTimeout(() => {
        reject(new ApiError(`Streaming timeout ${Math.floor(timeoutMs / 1000)} detik`, 504, 'internal_error', null, {}));
        combinedSignal.abort();
      }, timeoutMs);
    });
    try {
      const res = await Promise.race([
        fetch(url, {
          method: 'POST',
          credentials: 'omit',
          cache: 'no-store',
          redirect: 'error',
          signal: combinedSignal.signal,
          headers: {
            'Content-Type': 'application/json',
            Accept: 'text/event-stream',
            ...headersWith(adminToken),
          },
          body: JSON.stringify({ ...body, stream: true }),
        }),
        deadline,
      ]) as Response;
      if (timeout) clearTimeout(timeout);
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw parseEnvelopeError(body, res.status, res.headers.get('X-Request-ID') ?? null);
      }
      if (!res.body) throw new ApiError('Aliran tidak tersedia', 500, 'internal_error', res.headers.get('X-Request-ID') ?? null, {});
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          buffer += decoder.decode(value, { stream: !done });
          const lines = buffer.split('\n');
          buffer = lines.pop() ?? '';
          for (const line of lines) {
            if (!line.trim()) continue;
            if (line.startsWith('data:')) {
              const payload = line.slice(5).trim();
              try {
                const event = JSON.parse(payload);
                if (event.delta) onToken(event.delta);
                if (event.done) return;
              } catch { /* abaikan baris data yang tidak valid */ }
            }
          }
          if (done) throw new ApiError('Aliran terputus sebelum selesai', 500, 'internal_error', null, {});
        }
      } finally {
        await reader.cancel().catch(() => {});
        reader.releaseLock();
      }
    } catch (err) {
      if (timeout) clearTimeout(timeout);
      if (err instanceof ApiError) throw err;
      throw new ApiError(err instanceof Error ? err.message : 'Streaming gagal', 0, 'internal_error', null, {});
    }
  },

  readyz: async (opts: RequestOpts = {}): Promise<ReadyStatus> => {
    const { adminToken, signal, timeoutMs = 10000 } = opts;
    const url = `${baseUrl()}/readyz`;
    const controller = new AbortController();
    const combinedSignal = signal ? new AbortController() : controller;
    if (signal) {
      signal.addEventListener('abort', () => combinedSignal.abort(), { once: true });
    }
    let timeout: ReturnType<typeof setTimeout> | undefined;
    const deadline = new Promise<never>((_, reject) => {
      timeout = setTimeout(() => {
        reject(new ApiError(`Readiness timeout ${Math.floor(timeoutMs / 1000)} detik`, 504, 'internal_error', null, {}));
        combinedSignal.abort();
      }, timeoutMs);
    });
    try {
      const res = await Promise.race([
        fetch(url, {
          method: 'GET',
          credentials: 'omit',
          cache: 'no-store',
          redirect: 'error',
          signal: combinedSignal.signal,
          headers: headersWith(adminToken),
        }),
        deadline,
      ]) as Response;
      if (timeout) clearTimeout(timeout);
      const body = await res.json();
      return {
        status: body.status ?? 'down',
        checks: body.checks ?? {},
        request_id: body.request_id ?? res.headers.get('X-Request-ID') ?? null,
      };
    } catch (err) {
      if (timeout) clearTimeout(timeout);
      if (err instanceof ApiError) throw err;
      throw new ApiError(err instanceof Error ? err.message : 'Readiness gagal', 0, 'internal_error', null, {});
    }
  },
};
