// SMART-09 — Chat Interface
// Updated: Better conversational interface with attachment support, better UX, error handling

import React, { useState, useCallback, useEffect, useRef } from 'react';
import { Box, Typography, CircularProgress, Alert, Button, useTheme, Paper } from '@mui/material';
import { Composer } from '@/components/chat/Composer';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { CitationList } from '@/components/citations/Citation';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt?: string;
  citations?: Array<{ title: string; source_file?: string; page_no?: number | null; document_id?: string }>;
  mode?: string;
  latencyMs?: number;
}

interface ChatAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  typeCategory: string;
  preview?: string;
}

interface ChatInterfaceProps {
  sessionId?: string;
}

export function ChatInterface({ sessionId }: ChatInterfaceProps) {
  const ctxTheme = useTheme();
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = useCallback(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight ?? 0;
    }
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const handleSend = useCallback(async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed && attachments.length === 0) return;

    const userMsg: Message = {
      id: crypto.randomUUID?.() ?? Math.random().toString(36),
      role: 'user',
      content: trimmed,
      createdAt: new Date().toISOString(),
    };

    const currentAttachments = [...attachments];
    setMessages((prev) => [...prev, userMsg]);
    setInputValue('');
    setError(null);
    setSending(true);
    setAttachments([]);

    try {
      const backendUrl = import.meta.env.VITE_NUSANTARA_BACKEND_URL || 'http://127.0.0.1:8021';

      const formData = new FormData();
      formData.append('input', trimmed);
      formData.append('session_id', sessionId || 'default');
      currentAttachments.forEach((file) => {
        formData.append('file', new Blob([new ArrayBuffer(0)], { type: file.type }), file.name);
      });

      const response = await fetch(`${backendUrl}/v1/chat`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`Backend merespons ${response.status}`);
      }

      const data = await response.json();

      const assistantMsg: Message = {
        id: crypto.randomUUID?.() ?? Math.random().toString(36),
        role: 'assistant',
        content: data.answer || data.response || 'Maaf, jawaban tidak tersedia.',
        createdAt: new Date().toISOString(),
        citations: (data.knowledge?.items ?? []).map((item: any) => ({
          title: item.title || '-',
          source_file: item.source_file || '-',
          page_no: item.page_no ?? null,
          document_id: item.document_id,
        })),
        mode: data.answer_mode,
        latencyMs: data.latency_ms,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      setError(err.message ?? 'Terjadi kesalahan saat memproses pertanyaan.');
    } finally {
      setSending(false);
    }
  }, [sessionId, attachments]);

  const handleAddAttachment = () => {
    const input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;
    input.accept = '.pdf,.docx,.txt,.md,.csv,.xlsx,.xls,.jpg,.jpeg,.png,.webp';
    input.onchange = (e) => {
      const files = e.target.files;
      if (files && files.length > 0) {
        const newAttachments: ChatAttachment[] = Array.from(files).map((file) => {
          const type = file.name.split('.').pop()?.toLowerCase() || '';
          let typeCategory = 'other';
          if (['pdf', 'docx', 'txt', 'md'].includes(type)) typeCategory = 'document';
          if (['xlsx', 'xls', 'csv'].includes(type)) typeCategory = 'spreadsheet';
          if (['jpg', 'jpeg', 'png', 'webp'].includes(type)) typeCategory = 'image';

          return {
            id: crypto.randomUUID?.() ?? Math.random().toString(36),
            name: file.name,
            type: file.type,
            service: service_field_from_name(file.name),
            service_field: service_field_from_name(file.name),
            service_output: 'document', // Default
            processing_duration: 'pending', // Default
            responsible_actors: '', // Default
            evidence_reference: 'pending', // Default
            citation_pages: [], // Default
            status: 'uploading', // Default
          };
        });
        setAttachments((prev) => [...prev, ...newAttachments]);
      }
    };
    input.click();
  };

  const handleRemoveAttachment = (id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      const trimmed = inputValue.trim();
      if (trimmed || attachments.length > 0) {
        handleSend(trimmed);
      }
    }
  };

  if (error) {
    return (
      <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', p: 4, minHeight: 'calc(100vh - 56px)' }}>
        <Alert severity="error" sx={{ maxWidth: 400 }}>
          {error}
        </Alert>
        <Box sx={{ mt: 2 }}>
          <Button variant="outlined" onClick={() => setError(null)} color="primary">
            Coba lagi
          </Button>
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', minHeight: 'calc(100vh - 56px)', bgColor: 'background.default' }}>
      <Box component="main" sx={{ flexGrow: 1, overflowY: 'auto', p: 3 }} ref={scrollRef as React.Ref<HTMLDivElement>}>
        {messages.length === 0 ? (
          <Box sx={{ textAlign: 'center', mt: 6 }}>
            <Typography variant="body2" color="text.secondary">
              Mulai percakapan dengan mengetik pertanyaan di bawah.
            </Typography>
          </Box>
        ) : (
          messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              role={msg.role}
              content={msg.content}
              createdAt={msg.createdAt}
              citations={msg.citations}
              mode={msg.mode}
              latencyMs={msg.latencyMs}
            />
          ))
        )}
        {sending && (
          <Box sx={{ mt: 2, display: 'flex', alignItems: 'center', gap: 1 }}>
            <CircularProgress size={20} />
            <Typography variant="caption" color="text.secondary">
              Nusantara sedang memproses…
            </Typography>
          </Box>
        )}
      </Box>
      <Composer
        value={inputValue}
        onChange={setInputValue}
        onSend={handleSend}
        disabled={sending}
        placeholder="Ketik pertanyaan Anda di sini…"
        attachments={attachments}
        onAddAttachment={handleAddAttachment}
        onRemoveAttachment={handleRemoveAttachment}
      />
    </Box>
  );
}
