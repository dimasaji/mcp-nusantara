// WP-06 — Evidence and Answer Verifier
// Citation rendering component

import React from 'react';
import { Box, Typography } from '@mui/material';

interface CitationProps {
  citations: Array<{ title: string; source_file?: string; page_no?: number | null; document_id?: string; service?: string }>;
}

export function CitationList({ citations }: CitationProps) {
  if (!citations || citations.length === 0) return null;

  return (
    <Box sx={{ mt: 2, borderTop: 1, borderColor: 'divider', pt: 2 }}>
      <Typography variant="caption" sx={{ textTransform: 'uppercase', letterSpacing: '0.1em', fontWeight: 600, mb: 1.5 }}>
        Sumber / Sitasi
      </Typography>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        {citations.map((c, i) => (
          <Box key={`${c.document_id}-${i}`} sx={{ padding: 8, borderRadius: 8, background: '#fbfdfd', border: '1px solid #e5e7eb' }}>
            <Typography variant="body2" sx={{ fontSize: 12.5, color: '#6b7280', marginBottom: 2 }}>
              {c.title}{c.source_file && ` (${c.source_file})`}{c.page_no != null ? ` — halaman ${c.page_no}` : ''}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}

export default CitationList;
