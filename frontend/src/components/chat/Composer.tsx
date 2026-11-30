// SMART-09 / SMART-10 — Composer Engineering
// Premium composer with attachment support, multi-line input, keyboard shortcuts

import React, { useState, useRef, useCallback, KeyboardEvent } from 'react';
import { Box, TextField, IconButton, CircularProgress, Typography, useTheme } from '@mui/material';
import { Send, Paperclip, X } from 'lucide-react';

interface ChatAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  typeCategory: string;
  file: File;
}

interface ComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSend: (value: string) => void;
  disabled?: boolean;
  placeholder?: string;
  attachments: ChatAttachment[];
  onAddAttachment: () => void;
  onRemoveAttachment: (id: string) => void;
}

const ACCEPTED_TYPES = {
  'application/pdf': 'document',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'document',
  'application/vnd.openxmlformats-spreadsheetml.sheet': 'spreadsheet',
  'application/vnd.ms-excel': 'spreadsheet',
  'text/csv': 'spreadsheet',
  'text/plain': 'document',
  'text/markdown': 'document',
  'image/jpeg': 'image',
  'image/jpg': 'image',
  'image/png': 'image',
  'image/webp': 'image',
};

const ACCEPT_EXTENSIONS = [
  '.pdf', '.docx', '.txt', '.md', '.csv', '.xlsx', '.xls',
  '.jpg', '.jpeg', '.png', '.webp',
];

export function Composer({
  value,
  onChange,
  onSend,
  disabled = false,
  placeholder = 'Ketik pertanyaan Anda di sini…',
  attachments = [],
  onAddAttachment,
  onRemoveAttachment,
}: ChatAttachmentProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        const trimmed = value.trim();
        if (trimmed || attachments.length > 0) {
          onSend(trimmed);
        }
      }
    },
    [value, onSend, attachments.length]
  );

  const handleSend = useCallback(() => {
    const trimmed = value.trim();
    if (trimmed || attachments.length > 0) {
      onSend(trimmed);
    }
  }, [value, onSend, attachments.length]);

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    onChange(e.target.value);
    const ta = textareaRef.current;
    if (ta) {
      ta.style.height = 'auto';
      ta.style.height = `${ta.scrollHeight}px`;
    }
  };

  return (
    <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-end', p: 2, borderTop: 1, borderColor: 'divider', bgcolor: 'background.paper' }}>
      <TextField
        ref={textareaRef as React.Ref<HTMLTextAreaElement>}
        multiline
        rows={1}
        maxRows={4}
        value={value}
        onChange={handleChange}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        disabled={disabled}
        sx={{
          flexGrow: 1,
          borderRadius: '12px',
          border: '1px solid',
          borderColor: 'divider',
          bgcolor: 'background.default',
          color: 'text.primary',
          '& .MuiOutlinedInput-root': {
            borderRadius: '12px',
            '& fieldset': { borderColor: 'divider' },
            '&:hover fieldset': { borderColor: 'text.secondary' },
            '&.Mui-focused fieldset': { borderColor: 'primary.main', boxShadow: '0 0 0 3px rgba(13, 148, 136, 0.15)' },
          },
          '& .MuiOutlinedInput-input': { py: 1, px: 2, minHeight: 40, maxHeight: 160, resize: 'vertical' },
          '&.Mui-disabled': { opacity: 0.6, cursor: 'not-allowed' },
        }}
        inputProps={{ 'aria-label': 'Ketik pertanyaan di sini…' }}
      />
      <Box sx={{ display: 'flex', gap: 0.5 }}>
        <IconButton
          size="small"
          onClick={handleAddAttachment}
          disabled={disabled}
          sx={{ p: 1, color: 'text.secondary', '&:hover': { bgcolor: 'action.hover' } }}
          title="Lampiran"
        >
          <Paperclip size={20} />
        </IconButton>
        <IconButton
          size="small"
          onClick={handleSend}
          disabled={disabled || (!value.trim() && attachments.length === 0)}
          sx={{ p: 1, bgcolor: 'primary.main', color: 'common.white', '&:hover': { bgcolor: 'primary.dark' }, '&:disabled': { opacity: 0.5, cursor: 'not-allowed' } }}
          title="Kirim"
        >
          <Send size={20} />
        </IconButton>
        {disabled && (
          <CircularProgress size={20} sx={{ mx: 0.5 }} />
        )}
      </Box>
    </Box>
  );
}

export default Composer;
