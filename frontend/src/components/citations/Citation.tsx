// SMART-09 — Citation Component
import React from 'react';
import { Box, Typography } from '@mui/material';
import { FileText, ChevronRight } from 'lucide-react';
import { useTheme } from '@mui/material';

interface CitationProps {
  title: string;
  source_file?: string;
  page_no?: number | null;
  document_id?: string;
}

export function Citation({ title, source_file, page_no }: CitationProps) {
  const theme = useTheme();

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        p: 1.5,
        borderRadius: '8px',
        border: '1px solid',
        borderColor: 'divider',
        bgcolor: 'background.paper',
        cursor: 'pointer',
        '&:hover': { borderColor: 'primary.main', boxShadow: 'sm' },
      }}
    >
      <Box sx={{ color: 'primary.main', minWidth: 20 }}>
        <FileText size={18} />
      </Box>
      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
        <Typography variant="body2" sx={{ fontWeight: 600, color: 'text.primary', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {title}
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {source_file}{page_no != null ? ` · Halaman ${page_no}` : ''}
        </Typography>
      </Box>
      <Box sx={{ color: 'text.secondary' }}>
        <ChevronRight size={16} />
      </Box>
    </Box>
  );
}

interface CitationListProps {
  citations: CitationProps[];
}

export function CitationList({ citations }: CitationListProps) {
  if (!citations || citations.length === 0) return null;

  return (
    <Box sx={{ mt: 2, borderTop: 1, borderColor: 'divider', pt: 2 }}>
      <Typography variant="caption" color="text.secondary" sx={{ textTransform: 'uppercase', letterSpacing: '0.1em', fontWeight: 600, mb: 1.5 }}>
        Sumber
      </Typography>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        {citations.map((c, i) => (
          <Citation key={c.document_id || i} {...c} />
        ))}
      </Box>
    </Box>
  );
}
