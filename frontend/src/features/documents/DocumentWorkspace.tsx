// SMART-07 — Document Workspace UI
// File browser, PDF preview placeholder, document metadata, attachment list (frontend-only)

import React from 'react';
import { Box, Typography, Paper, List, ListItem, ListItemIcon, ListItemText, Chip, Button } from '@mui/material';
import { FileText, CloudUpload, AlertCircle } from 'lucide-react';

const DOCUMENTS = [
  { id: 'doc-001', name: 'SOP KTP-el.pdf', type: 'PDF', pages: 2, status: 'processed' },
  { id: 'doc-002', name: 'Panduan Administrasi.docx', type: 'DOCX', pages: 5, status: 'processed' },
  { id: 'doc-003', name: 'Data Pelayanan.xlsx', type: 'XLSX', pages: null, status: 'pending' },
];

export function DocumentWorkspace() {
  return (
    <Box sx={{ flexGrow: 1, p: 3, minHeight: 'calc(100vh - 56px)' }}>
      <Box sx={{ mb: 3 }}>
        <Typography variant="h5" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>
          Dokumen Kerja
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Kelola dan tinjau dokumen yang telah diunggah.
        </Typography>
      </Box>

      <Box sx={{ display: 'flex', gap: 2, mb: 3 }}>
        <Button
          sx={{ borderRadius: '10px', fontWeight: 600 }}
          startIcon={<CloudUpload size={20} />}
        >
          Unggah dokumen
        </Button>
      </Box>

      <Paper sx={{ borderRadius: '12px', border: `1px solid #E2E8F0` }}>
        <List dense>
          {DOCUMENTS.map((doc) => (
            <ListItem key={doc.id} sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: '#F1F5F9' } }}>
              <ListItemIcon sx={{ color: 'text.secondary', minWidth: 40 }}>
                <FileText size={20} />
              </ListItemIcon>
              <ListItemText
                primary={doc.name}
                secondary={`${doc.type} · ${doc.pages ? doc.pages + ' halaman' : 'Proses upload…'}`}
              />
              <Chip
                size="small"
                label={doc.status === 'processed' ? 'Siap' : 'Sedang diproses'}
                color={doc.status === 'processed' ? 'success' : 'warning'}
                variant="outlined"
              />
            </ListItem>
          ))}
        </List>
      </Paper>

      <Box sx={{ mt: 3 }}>
        <Typography variant="subtitle2" color="text.secondary" sx={{ textTransform: 'uppercase', letterSpacing: '0.1em', fontWeight: 600, mb: 1 }}>
          Catatan
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Dokumen yang diunggah akan diproses oleh Knowledge Engine. Fungsi ini tersedia sebagai preview frontend; integrasi backend akan tersedia pada tahap berikutnya.
        </Typography>
      </Box>
    </Box>
  );
}
