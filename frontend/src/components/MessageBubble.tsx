import type { ChatMessage } from '@/types';
import { CitationList } from './Citation';

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const time = message.createdAt
    ? new Date(message.createdAt).toLocaleTimeString('id-ID', {
        hour: '2-digit',
        minute: '2-digit',
      })
    : '';
  return (
    <div className={`message ${isUser ? 'user' : 'assistant'}`}>
      <div className="bubble">
        <div className="content" style={{ whiteSpace: 'pre-wrap' }}>
          {message.content}
        </div>
        {!isUser && (
          <>
            {message.mode && (
              <span className="meta">
                Mode: {message.mode}
                {message.latencyMs != null ? ` • ${message.latencyMs} ms` : ''}
              </span>
            )}
            <CitationList citations={message.citations ?? []} />
            <div className="actions">
              <button
                className="icon-btn"
                title="Salin balasan"
                onClick={() => copy(message.content)}
              >
                Salin
              </button>
              {!message.error && (
                <button
                  className="icon-btn"
                  title="Buat ulang balasan"
                  onClick={() => {}}
                >
                  Buat ulang
                </button>
              )}
            </div>
          </>
        )}
      </div>
      <div className="meta-row">
        <span className="role">{isUser ? 'Anda' : 'Nusantara'}</span>
        <span className="time">{time}</span>
      </div>
      {message.error && (
        <div className="alert error" style={{ marginTop: 4, maxWidth: '760px', alignSelf: 'flex-start' }}>
          {message.content}
        </div>
      )}
    </div>
  );
}

function copy(text: string) {
  navigator.clipboard.writeText(text).catch(() => {});
}
