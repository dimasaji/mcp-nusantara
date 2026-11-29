// SMART-09 — Message Bubble Component
// Updated: Typography, citations, message styling per WP-03 contract

import React from 'react';
import { Box, Typography, Avatar, useTheme } from '@mui/material';
import { CitationList } from '../../components/citations/Citation';

interface MessageProps {
  role: 'user' | 'assistant';
  content: string;
  createdAt?: string;
  citations?: Array<{ title: string; source_file?: string; page_no?: number | null; document_id?: string }>;
  mode?: string;
  latencyMs?: number;
}

export function MessageBubble({ role, content, createdAt, citations, mode, latencyMs }: MessageProps) {
  const theme = useTheme();
  const isUser = role === 'user';
  const time = createdAt ? new Date(createdAt).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }) : '';

  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: isUser ? 'row-reverse' : 'row',
        alignItems: 'flex-start',
        gap: 2,
        mb: 3,
        maxWidth: '80%',
        mx: isUser ? 'auto' : 0,
      }}
    >
      {!isUser && (
        <Avatar sx={{ width: 32, height: 32, fontSize: 16, bgcolor: 'primary.main', color: 'common.white' }} size={32}>
          N
        </Avatar>
      )}
      <Box
        sx={{
          p: theme.spacing(3),
          borderRadius: isUser ? '12px 12px 4px 12px' : '12px 12px 12px 4px',
          bgcolor: isUser ? 'background.paper' : 'background.default',
          color: isUser ? 'text.primary' : 'text.primary',
          border: isUser ? 'none' : `1px solid ${theme.palette.divider}`,
          maxWidth: '80%',
          whiteSpace: 'pre-wrap',
          wordWrap: 'break-word',
        }}
      >
        {/* Content with markdown-like rendering */}
        <div className="message-content">
          {content}
        </div>
        {!isUser && (
          <>
            <Box sx={{ mb: 1 }}>
              <Typography variant="caption" sx={{ color: 'text.secondary', fontSize: '0.75rem', fontWeight: 600, mb: 0.5, display: 'block' }}>
                {mode || 'Nusantara'}
              </Typography>
              <CitationList citations={citations ?? []} />
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography variant="caption" color="text.secondary">
                {time}
              </Typography>
              <Box sx={{ display: 'flex', gap: 1 }}>
                <button
                  type="button"
                  sx={{ p: 0.5, color: 'text.secondary', '&:hover': { color: 'primary.main' }, borderRadius: '6px', '&:hover': { bgcolor: 'action.hover' } }}
                  title="Salin balasan"
                >
                  <Typography variant="caption">Salin</Typography>
                </button>
              </Box>
            </Box>
          </>
        )}
      </Box>
      {isUser && (
        <Avatar sx={{ width: 32, height: 32, fontSize: 16, bgcolor: 'background.paper', color: 'text.primary', border: `1px solid ${theme.palette.divider}` }} size={32}>
          A
        </Avatar>
      )}
    </Box>
  );
}
