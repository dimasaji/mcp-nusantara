// SMART-15 — Knowledge Workspace UI
// SOP search, document list, category filter, status indicator, upload dialog (frontend-only)

import React, { useState } from 'react';
import { Box, Typography, Paper, TextField, Button, Chip, List, ListItem, ListItemIcon, ListItemText, useTheme } from '@mui/material';
import { Search, Filter, FileText, AlertCircle } from 'lucide-react';

const SOP_DATA = [
  { id: 'sop-001', name: 'Penerbitan KTP-el Baru Untuk WNI', service: 'KTP-el', status: 'verified', chunks: 12 },
  { id: 'sop-002', name: 'Pembuatan Kartu Keluarga', service: 'KK', status: 'verified', chunks: 8 },
  { id: 'sop-003', name: 'Pendaftaran KIA', service: 'KIA', status: 'pending', chunks: 5 },
];

export function KnowledgeWorkspace() {
  const theme = useTheme();
  const [searchQuery, setSearchQuery] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');

  const filtered = SOP_DATA.filter((sop) => {
    const matchQuery = sop.name.toLowerCase().includes(searchQuery.toLowerCase()) || sop.service.toLowerCase().includes(searchQuery.toLowerCase());
    const matchStatus = filterStatus === 'all' || sop.status === filterStatus;
    return matchQuery && matchStatus;
  });

  return (
    <Box sx={{ flexGrow: 1, p: 3, minHeight: 'calc(100vh - 56px)' }}>
      <Box sx={{ mb: 3 }}>
        <Typography variant="h5" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>
          Pengetahuan SOP
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Telusuri dan kelola SOP layanan publik.
        </Typography>
      </Box>

      <Box sx={{ display: 'flex', gap: 2, mb: 3 }}>
        <Box sx={{ flexGrow: 1, position: 'relative' }}>
          <Search size={18} sx={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'text.secondary' }} />
          <TextField
            fullWidth
            placeholder="Cari SOP berdasarkan nama layanan…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            sx={{
              borderRadius: '10px',
              border: '1px solid',
              borderColor: 'divider',
              '& .MuiOutlinedInput-input': { py: 1, px: 3.5 },
              '&:hover fieldset': { borderColor: 'text.secondary' },
              '&.Mui-focused fieldset': { borderColor: 'primary.main' },
            }}
            inputProps={{ 'aria-label': 'Cari SOP' }}
          />
        </Box>
        <Box sx={{ display: 'flex', gap: 1 }}>
          {['all', 'verified', 'pending'].map((status) => (
            <Chip
              key={status}
              label={status === 'all' ? 'Semua' : status.charAt(0).toUpperCase() + status.slice(1)}
              onClick={() => setFilterStatus(status)}
              color={filterStatus === status ? 'primary' : 'default'}
              variant={filterStatus === status ? 'filled' : 'outlined'}
              size="small"
            />
          ))}
        </Box>
      </Box>

      <Paper sx={{ borderRadius: '12px', border: `1px solid ${theme.palette.divider}` }}>
        <List dense>
          {filtered.map((sop) => (
            <ListItem key={sop.id} sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}>
              <ListItemIcon sx={{ color: 'text.secondary', minWidth: 40 }}>
                <FileText size={20} />
              </ListItemIcon>
              <ListItemText
                primary={sop.name}
                secondary={`${sop.service} · ${sop.chunks} dokumen`}
              />
              <Chip
                size="small"
                label={sop.status === 'verified' ? 'Terverifikasi' : 'Pending'}
                color={sop.status === 'verified' ? 'success' : 'warning'}
                variant="outlined"
              />
            </ListItem>
          ))}
          {filtered.length === 0 && (
            <Box sx={{ p: 3, textAlign: 'center', color: 'text.secondary' }}>
              Tidak ada SOP yang ditemukan.
            </Box>
          )}
        </List>
      </Paper>
    </Box>
  );
}
