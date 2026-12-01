// WP-07: Intelligent Conversational Interface
// Input area component

import React from 'react';
import { Box, TextField, IconButton, CircularProgress, Typography } from '@mui/material';
import { Send, Paperclip } from 'lucide-react';

interface InputAreaProps {
  value: string;
  onChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
  disabled: boolean;
  onRetry?: () => void;
  onStop?: () => void;
}

export function InputArea({ value, onChange, onSend, disabled, onRetry, onStop }: InputAreaProps) {
  return (
    <Box sx={{ padding: 12, paddingRight: 16, background: '#ffffff', borderTop: '1px solid', borderColor: '#e5e7eb' }}>
      <Box sx={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <TextField
          flex="1"
          minRows={1}
          maxRows={4}
          value={value}
          onChange={(e) => onChange(e)}
          disabled={disabled}
          rows={1}
          sx={{
            padding: '8px 12px',
            border: '1px solid #e5e7eb',
            borderRadius: '8px',
            fontSize: 14,
            fontFamily: 'system-ui, -apple-system, sans-serif',
          }}
          placeholder="Ketik pertanyaan Anda (Contoh: persyaratan pembuatan KTP-el)..."
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <Box sx={{ display: 'flex', gap: 6, flexShrink: 0 }}>
          {disabled && onStop ? (
            <IconButton
              className="btn stop"
              title="Hentikan"
              onClick={onStop}
              sx={{ background: '#dc2626', color: '#fff', '&:hover': { background: '#b91c1c' } }}
            >
              Hentikan
            </button>
          ) : disabled && onRetry ? (
            <button className="btn retry" title="Coba lagi" onClick={onRetry}>
              Coba lagi
            </button>
          ) : (
            <button className="btn primary" title="Kirim" onClick={onSend} disabled={disabled}>
              Kirim
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
