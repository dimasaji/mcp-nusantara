import type {
  BackendHealth,
  BackendReadiness,
  ChatResponse,
  Citation,
} from '@/types';

const BACKEND_URL =
  import.meta.env.VITE_NUSANTARA_BACKEND_URL ||
  (typeof window !== 'undefined'
    ? window.location.origin
    : 'http://127.0.0.1:8020');

export function backendChatUrl(): string {
  return BACKEND_URL.replace(/\/$/, '') + '/v1/chat';
}

export function backendDocumentsUrl(): string {
  return BACKEND_URL.replace(/\/$/, '') + '/v1/documents';
}

export function backendHealthUrl(): string {
  return BACKEND_URL.replace(/\/$/, '') + '/v1/health';
}

export function backendReadinessUrl(): string {
  return BACKEND_URL.replace(/\/$/, '') + '/v1/readiness';
}

export interface ChatOptions {
  onDelta?: (text: string) => void;
  signal?: AbortSignal;
  timeoutMs?: number;
  requestId?: string;
}

export interface DocumentUploadResult {
  document_id: string;
  title: string;
  source_file: string;
  chunk_count: number;
  status: string;
}

export interface DocumentInfo {
  document_id: string;
  title: string;
  source_file: string;
  service: string;
  source_status: string;
  authority: string;
  verified: boolean;
  chunk_count: number;
  ingested_at: string;
  active: boolean;
  content_type: string;
}

export function generateRequestId(): string {
  return `req-${crypto.randomUUID?.() ?? Math.random().toString(36).slice(2, 18)}`;
}

export async function sendChat(
  user_input: string,
  session_id: string,
  options: ChatOptions = {},
): Promise<ChatResponse> {
  const controller = new AbortController();
  const signal = options.signal ?? controller.signal;

  const requestId = options.requestId ?? generateRequestId();
  const timeoutMs = options.timeoutMs ?? 120000;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const deadline = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      reject(new Error(`Batas waktu ${Math.floor(timeoutMs / 1000)} detik tercapai.`));
      controller.abort();
    }, timeoutMs);
  });

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    'X-Request-ID': requestId,
  };

  try {
    const response = await Promise.race([
      fetch(backendChatUrl(), {
        method: 'POST',
        credentials: 'omit',
        cache: 'no-store',
        headers,
        body: JSON.stringify({ input: user_input, session_id }),
        signal,
      }),
      deadline,
    ]);

    if (!response.ok) {
      throw new Error(`Backend merespons ${response.status}.`);
    }

    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/x-ndjson')) {
      return readNdjson(response, options.onDelta, requestId);
    }
    const data = (await response.json()) as ChatResponse;
    return { ...data, request_id: data.request_id ?? requestId };
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export async function uploadDocument(
  file: File,
): Promise<DocumentUploadResult> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(backendDocumentsUrl(), {
    method: 'POST',
    credentials: 'omit',
    cache: 'no-store',
    body: formData,
  });

  if (!response.ok) {
    const text = await response.text().catch(() => '');
    throw new Error(`Gagal mengunggah dokumen (${response.status}): ${text}`);
  }

  return (await response.json()) as DocumentUploadResult;
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const response = await fetch(backendDocumentsUrl(), {
    method: 'GET',
    credentials: 'omit',
    cache: 'no-store',
  });

  if (!response.ok) {
    throw new Error(`Gagal memuat daftar dokumen (${response.status}).`);
  }

  return (await response.json()) as DocumentInfo[];
}

export async function checkHealth(): Promise<BackendHealth> {
  const response = await fetch(backendHealthUrl(), {
    method: 'GET',
    credentials: 'omit',
    cache: 'no-store',
  });

  if (!response.ok) {
    throw new Error(`Health check gagal (${response.status}).`);
  }

  return (await response.json()) as BackendHealth;
}

export async function checkReadiness(): Promise<BackendReadiness> {
  const response = await fetch(backendReadinessUrl(), {
    method: 'GET',
    credentials: 'omit',
    cache: 'no-store',
  });

  if (!response.ok) {
    throw new Error(`Readiness check gagal (${response.status}).`);
  }

  return (await response.json()) as BackendReadiness;
}

export async function waitForBackend(
  maxRetries: number = 10,
  retryIntervalMs: number = 1000,
): Promise<BackendReadiness> {
  let lastError: Error | null = null;
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await checkReadiness();
    } catch (err) {
      lastError = err as Error;
      await new Promise((resolve) =>
        setTimeout(resolve, retryIntervalMs),
      );
    }
  }
  throw lastError ?? new Error('Backend tidak tersedia setelah beberapa kali coba.');
}

async function readNdjson(
  response: Response,
  onDelta?: (text: string) => void,
  requestId?: string,
): Promise<ChatResponse> {
  if (!response.body) throw new Error('Aliran jawaban tidak tersedia.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalAnswer = '';
  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? '';
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line) as {
          type: string;
          text?: string;
          answer?: unknown;
          message?: string;
          request_id?: string;
        };
        if (event.type === 'error') {
          throw new Error(event.message ?? 'Chat gagal.');
        }
        if (event.type === 'final') {
          finalAnswer = String(event.answer ?? '');
        } else if (event.type === 'delta' && event.text && onDelta) {
          onDelta(event.text);
        }
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
  return {
    status: 'ok',
    answer: finalAnswer,
    answer_mode: 'stream',
    session_id: '',
    intent: {},
    context: {},
    knowledge: { count: 0, items: [] },
    verification: { citation_valid: true, evidence_count: 0, verified: true, issues: [] },
    processing_status: 'completed',
    latency_ms: 0,
    request_id: requestId,
  };
}

export function citationItems(items: any[]): Citation[] {
  const seen = new Set<string>();
  return items
    .filter((it) => {
      const key = `${it.document_id}|${it.chunk_id}|${it.page_no}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .map((it) => ({
      title: it.title ?? '-',
      source_file: it.source_file ?? '-',
      page_no: it.page_no ?? null,
      document_id: it.document_id,
      service: it.service,
    }));
}
