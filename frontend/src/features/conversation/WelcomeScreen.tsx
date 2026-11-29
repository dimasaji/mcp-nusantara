// SMART-08 — Premium Welcome Experience
// Welcome screen with brand mark, tagline, suggested prompts, and entrance animation

import React from 'react';
import { Box, Typography, Paper, InputAdornment, CircularProgress, useTheme } from '@mui/material';
import { Search, Sparkles, FileText, BarChart3, File, HelpCircle } from 'lucide-react';
import { motion } from 'framer-motion';

interface WelcomeScreenProps {
  onNewChat: () => void;
  onSelectPrompt: (prompt: string) => void;
}

const SUGGESTED_PROMPTS = [
  { label: 'Pelajari SOP pelayanan', icon: FileText },
  { label: 'Kajian peraturan', icon: File },
  { label: 'Analisis data', icon: BarChart3 },
  { label: 'Analisis dokumen', icon: Sparkles },
  { label: 'Susun laporan', icon: HelpCircle },
  { label: 'Bantu pekerjaan administrasi', icon: File },
];

export function WelcomeScreen({ onNewChat, onSelectPrompt }: WelcomeScreenProps) {
  const theme = useTheme();

  return (
    <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', p: 4, minHeight: 'calc(100vh - 56px)' }}>
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: 'easeOut' }}
        sx={{ textAlign: 'center', mb: 6 }}
      >
        <Box
          sx={{
            width: 72,
            height: 72,
            borderRadius: '16px',
            bgcolor: 'primary.main',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            mx: 'auto',
            mb: 3,
            boxShadow: '0 4px 20px rgba(13, 148, 136, 0.3)',
          }}
        >
          <Box sx={{ fontSize: 36 }}>N</Box>
        </Box>
        <Typography variant="h3" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em', mb: 1 }}>
          Selamat datang di Nusantara
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 420, mx: 'auto', lineHeight: 1.6 }}>
          Ruang kerja cerdas untuk ASN Indonesia. Temukan pengetahuan, susun laporan, dan analisis dokumen dengan bantuan Nusantara.
        </Typography>
      </motion.div>

      {/* Central chat composer */}
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.8, delay: 0.2, ease: 'easeOut' }}
        sx={{ width: '100%', maxWidth: 560, mb: 4 }}
      >
        <Paper sx={{ p: 3, borderRadius: '16px', boxShadow: 'sm', bgcolor: 'background.paper' }}>
          <Box sx={{ position: 'relative', width: '100%' }}>
            <Search size={18} sx={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'text.secondary' }} />
            <input
              type="text"
              placeholder="Ketik pertanyaan Anda di sini…"
              sx={{
                width: '100%',
                py: 1.5,
                px: 3.5,
                borderRadius: '12px',
                border: '1px solid',
                borderColor: 'divider',
                bgcolor: 'background.default',
                color: 'text.primary',
                fontSize: 15,
                '&:focus': { borderColor: 'primary.main', outline: 'none', boxShadow: '0 0 0 3px rgba(13, 148, 136, 0.15)' },
              }}
            />
          </Box>
          <Typography variant="caption" color="text.secondary" sx={{ mt: 1, textAlign: 'right' }}>
            Mulai percakapan baru
          </Typography>
        </Paper>
      </motion.div>

      {/* Suggested prompts */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.6, delay: 0.4 }}
        sx={{ width: '100%', maxWidth: 720, mx: 'auto', p: 2 }}
      >
        <Typography variant="subtitle2" color="text.secondary" sx={{ mb: 2, textTransform: 'uppercase', letterSpacing: '0.1em', fontWeight: 600, fontSize: '0.75rem' }}>
          Prompt saran
        </Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 2 }}>
          {SUGGESTED_PROMPTS.map((item) => (
            <motion.button
              key={item.label}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => onSelectPrompt(item.label)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 1.5,
                p: 2,
                borderRadius: '12px',
                border: '1px solid',
                borderColor: 'divider',
                bgcolor: 'background.paper',
                cursor: 'pointer',
                '&:hover': { borderColor: 'primary.main', bgcolor: 'action.hover' },
              }}
            >
              <item.icon size={18} sx={{ color: 'primary.main' }} />
              <Typography variant="body2" sx={{ fontWeight: 500, color: 'text.primary', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {item.label}
              </Typography>
            </motion.button>
          ))}
        </Box>
      </motion.div>
    </Box>
  );
}
