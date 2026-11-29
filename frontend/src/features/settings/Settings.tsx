// SMART-18 — Settings Experience
// Appearance, theme, reduced motion, language (frontend-only preferences)

import React, { useState } from 'react';
import { Box, Typography, Paper, FormControlLabel, Switch, MenuItem, List, ListItemButton, useTheme } from '@mui/material';
import { ThemeProvider, useTheme as useCtxTheme } from '../../design-system/theme/ThemeProvider';

interface SettingsProps {}

export function Settings() {
  const theme = useTheme();
  const ctxTheme = useCtxTheme();
  const [reducedMotion, setReducedMotion] = useState(false);
  const [language, setLanguage] = useState('id-ID');

  return (
    <Box sx={{ flexGrow: 1, p: 3, minHeight: 'calc(100vh - 56px)' }}>
      <Box sx={{ mb: 3 }}>
        <Typography variant="h5" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>
          Pengaturan
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Sesuaikan pengantar tampilan dan preferensi antarmuka.
        </Typography>
      </Box>

      <Paper sx={{ borderRadius: '12px', border: `1px solid ${theme.palette.divider}` }}>
        <Box sx={{ p: 3 }}>
          <Typography variant="subtitle2" component="div" sx={{ fontWeight: 600, mb: 2 }}>
            Tampilan
          </Typography>
          <List dense disablePadding>
            <ListItemButton
              sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}
              onClick={() => ctxTheme.setTheme('light')}
            >
              <FormControlLabel
                control={
                  <Switch
                    checked={ctxTheme.mode === 'light'}
                    onChange={() => ctxTheme.setTheme('light')}
                    inputProps={{ 'aria-label': 'Tema terang' }}
                  />
                }
                label="Tema Terang"
              />
            </ListItemButton>
            <ListItemButton
              sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}
              onClick={() => ctxTheme.setTheme('dark')}
            >
              <FormControlLabel
                control={
                  <Switch
                    checked={ctxTheme.mode === 'dark'}
                    onChange={() => ctxTheme.setTheme('dark')}
                    inputProps={{ 'aria-label': 'Tema gelap' }}
                  />
                }
                label="Tema Gelap"
              />
            </ListItemButton>
          </List>
        </Box>
        <Box sx={{ pt: 2, pb: 2, borderTop: 1, borderColor: 'divider' }}>
          <Typography variant="subtitle2" component="div" sx={{ fontWeight: 600, mb: 2 }}>
            Aksesibilitas
          </Typography>
          <List dense disablePadding>
            <ListItemButton sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}>
              <FormControlLabel
                control={
                  <Switch
                    checked={reducedMotion}
                    onChange={setReducedMotion}
                    inputProps={{ 'aria-label': 'Gerakan dikurangi' }}
                  />
                }
                label="Kurangi gerakan"
              />
            </ListItemButton>
          </List>
        </Box>
        <Box sx={{ pt: 2, pb: 2, borderTop: 1, borderColor: 'divider' }}>
          <Typography variant="subtitle2" component="div" sx={{ fontWeight: 600, mb: 2 }}>
            Bahasa
          </Typography>
          <List dense disablePadding>
            <ListItemButton
              sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}
              onClick={() => setLanguage('id-ID')}
            >
              <FormControlLabel
                control={
                  <Switch checked={language === 'id-ID'} onChange={() => setLanguage('id-ID')} inputProps={{ 'aria-label': 'Bahasa Indonesia' }} />
                }
                label="Bahasa Indonesia"
              />
            </ListItemButton>
          </List>
        </Box>
      </Paper>
    </Box>
  );
}
