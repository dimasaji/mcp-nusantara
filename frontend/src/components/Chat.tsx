import { useState, useCallback, useEffect } from 'react';
import type { ChatMessage, ChatResponse } from '@/types';
import {
  sendChat,
  citationItems,
  uploadDocument,
  listDocuments,
  DocumentInfo,
  checkReadiness,
  generateRequestId,
} from '@/api';
import { MessageBubble } from './MessageBubble';
import { InputArea } from './InputArea';

interface ChatProps {
  sessionId: string;
  messages: ChatMessage[];
  onMessagesChange: (msgs: ChatMessage[]) => void;
  onTouch: () => void;
}

export function Chat({ sessionId, messages, onMessagesChange, onTouch }: ChatProps) {
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [streamText, setStreamText] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<{ name: string; progress: number } | null>(null);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [backendReady, setBackendReady] = useState<boolean | null>(null);

  const abortRef = useState<AbortController | null>(null)[0];

  // Cek kesiapan backend saat komponen mount
  useEffect(() => {
    let mounted = true;
    checkReadiness()
      .then(() => {
        if (mounted) {
          setBackendReady(true);
        }
      })
      .catch(() => {
        if (mounted) {
          setBackendReady(false);
        }
      });
    return () => {
      mounted = false;
    };
  }, []);

  const stop = useCallback(() => {
    if (abortRef) abortRef.abort();
    setSending(false);
    setError(null);
  }, [abortRef]);

  const retry = useCallback(() => {
    setError(null);
    setSending(false);
  }, []);

  const loadDocuments = useCallback(async () => {
    try {
      const docs = await listDocuments();
      setDocuments(docs);
    } catch {
      // Dokumen opsional, tidak mengganggu chat
    }
  }, []);

  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || sending) return;

    // Jika backend belum siap, coba periksa ulang sebelum gagal
    if (backendReady === false) {
      try {
        await checkReadiness();
        setBackendReady(true);
      } catch {
        setError('Backend tidak tersedia. Silakan coba lagi nanti.');
        return;
      }
    }

    setError(null);
    setStreamText('');
    setSending(true);

    const userMsg: ChatMessage = {
      id: crypto.randomUUID?.() ?? Math.random().toString(36),
      role: 'user',
      content: text,
      createdAt: new Date().toISOString(),
    };
    const next = [...messages, userMsg];
    onMessagesChange(next);
    onTouch();
    setInput('');

    const controller = new AbortController();
    try {
      const data: ChatResponse = await sendChat(text, sessionId, {
        signal: controller.signal,
        onDelta: (t: string) => setStreamText((prev) => prev + t),
        requestId: generateRequestId(),
      });

      const citations = citationItems(data.knowledge.items ?? []);
      const assistantMsg: ChatMessage = {
        id: crypto.randomUUID?.() ?? Math.random().toString(36),
        role: 'assistant',
        content: data.answer,
        createdAt: new Date().toISOString(),
        citations,
        mode: data.answer_mode,
        intent: data.intent?.intent ?? null,
        latencyMs: data.latency_ms,
      };
      onMessagesChange([...next, assistantMsg]);
      onTouch();
    } catch (err: any) {
      setError(err.message ?? 'Terjadi kesalahan saat memproses pertanyaan.');
      const failMsg: ChatMessage = {
        id: crypto.randomUUID?.() ?? Math.random().toString(36),
        role: 'assistant',
        content: err.message ?? 'Terjadi kesalahan saat memproses pertanyaan.',
        createdAt: new Date().toISOString(),
        error: true,
      };
      onMessagesChange([...next, failMsg]);
      onTouch();
    } finally {
      setSending(false);
    }
  }, [input, sending, messages, sessionId, onMessagesChange, onTouch, backendReady]);

  const handleUpload = useCallback(async (file: File) => {
    setUploading(true);
    setUploadProgress({ name: file.name, progress: 0 });
    try {
      await uploadDocument(file);
      await loadDocuments();
      setError(null);
    } catch (err: any) {
      setError(err.message ?? 'Gagal mengunggah dokumen.');
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  }, [loadDocuments]);

  return (
    <div className="chat">
      {backendReady === false && (
        <div className="alert error" style={{ marginBottom: 12 }}>
          Backend tidak tersedia. Pastikan server berjalan di port 8020.
        </div>
      )}
      <div className="messages" ref={undefined}>
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {streamText && !sending ? (
          <MessageBubble
            key="streaming"
            message={{
              id: 'streaming',
              role: 'assistant',
              content: streamText,
              createdAt: new Date().toISOString(),
            }}
          />
        ) : null}
        {error && sending ? (
          <div className="alert error">{error}</div>
        ) : null}
      </div>
      <InputArea
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onSend={handleSend}
        disabled={sending || uploading || backendReady === false}
        onStop={stop}
        onRetry={retry}
        onUpload={handleUpload}
        documents={documents}
        uploading={uploading}
        uploadProgress={uploadProgress}
      />
    </div>
  );
}
