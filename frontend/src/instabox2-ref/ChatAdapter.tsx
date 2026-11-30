import { useState, useCallback } from 'react';
import type { ChatMessage, Citation } from './types';
import { MessageBubble } from './components/MessageBubble';
import { InputArea } from './components/InputArea';

interface ChatAdapterProps {
  sessionId: string;
  messages: ChatMessage[];
  onMessagesChange: (msgs: ChatMessage[]) => void;
  onTouch: () => void;
  adminToken?: string;
}

export function ChatAdapter({ sessionId, messages, onMessagesChange, onTouch, adminToken }: ChatAdapterProps) {
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || sending) return;
    setError(null);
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

    try {
      const resp = await fetch('/v1/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(adminToken ? { 'X-Admin-Token': adminToken } : {}),
        },
        body: JSON.stringify({ session_id: sessionId, user_input: text, model: 'llama3.2:1b' }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();

      const citations: Citation[] = (data.evidence ?? []).map((e: any) => ({
        title: e.title ?? '',
        source_file: e.document_id ?? '',
        page_no: (e.pages ?? [])[0] ?? null,
        document_id: e.document_id,
      }));

      const assistantMsg: ChatMessage = {
        id: crypto.randomUUID?.() ?? Math.random().toString(36),
        role: 'assistant',
        content: data.response ?? '',
        createdAt: new Date().toISOString(),
        citations,
        mode: data.grounding?.reason ?? '',
        intent: data.understanding?.intent ?? null,
        latencyMs: data.latency_ms,
      };
      onMessagesChange([...next, assistantMsg]);
      onTouch();
    } catch (err: any) {
      setError(err.message ?? 'Terjadi kesalahan.');
      const failMsg: ChatMessage = {
        id: crypto.randomUUID?.() ?? Math.random().toString(36),
        role: 'assistant',
        content: err.message ?? 'Terjadi kesalahan.',
        createdAt: new Date().toISOString(),
        error: true,
      };
      onMessagesChange([...next, failMsg]);
      onTouch();
    } finally {
      setSending(false);
    }
  }, [input, sending, messages, sessionId, onMessagesChange, onTouch, adminToken]);

  return (
    <div className="chat">
      <div className="messages">
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {error && <div className="alert error">{error}</div>}
      </div>
      <InputArea
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onSend={handleSend}
        disabled={sending}
      />
    </div>
  );
}
