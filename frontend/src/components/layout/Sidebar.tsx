// WP-07: Intelligent Conversational Interface
// Sidebar component with SOP list navigation

import React, { useState } from 'react';
import {
  Box, List, ListItem, ListItemButton, ListItemIcon, ListItemText,
  Divider, Avatar, Typography, useTheme, useMediaQuery
} from '@mui/material';
import { Chat, Library, Settings, ChevronLeft, ChevronRight } from 'lucide-react';

interface SessionProps {
  id: string;
  name: string;
  updatedAt: string;
}

interface SidebarProps {
  sessions: SessionProps[];
  activeId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
}

export function SessionList({ sessions, activeId, onSelect, onNew }: SidebarProps) {
  return (
    <Box sx={{ width: '260px', flexShrink: 0, borderRight: 1, borderColor: '#e5e7eb', background: '#fbfdfb', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      <div style={{ padding: 12, borderBottom: '1px solid #e5e7eb', background: '#fbfdfb' }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 2 }}>
          <Box sx={{ width: 40, height: 40, borderRadius: 8, background: 'primary.main', color: 'common.white', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 24, fontWeight: 800 }}>N</Box>
          <Box>
            <Typography variant="h6" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>Nusantara V1</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ fontSize: 11 }}>Smart ASN</Typography>
          </Box>
          <Box sx={{ ml: 'auto' }}>
            <IconButton size="small" onClick={onNew} sx={{ p: 1, color: 'text.secondary', '&:hover': { bgcolor: 'action.hover' } }} title="Percakapan baru">
              <Chat size={20} />
            </IconButton>
          </Box>
        </Box>
        <Divider sx={{ my: 2 }} />
        <List>
          {sessions.map((s) => (
            <ListItem key={s.id} sx={{ borderRadius: '8px', mx: 1, my: 0.25, '&:hover': { bgcolor: 'action.hover' } }}>
              <ListItemButton component="a" href={`/chat/${s.id}`} sx={{ padding: '8px 12px', '&:hover': { bgcolor: 'action.hover' }, '&.Mui-selected': { bgcolor: '#eef2ff', fontWeight: 600, color: 'primary.main' } }} onClick={() => onSelect(s.id)}>
                <ListItemIcon sx={{ color: 'primary.main', minWidth: 40 }}>
                  <Chat size={20} />
                </ListItemIcon>
                <ListItemText primary={s.name} secondary={s.updatedAt} />
              </ListItemButton>
            </ListItem>
          ))}
          <Divider sx={{ my: 2 }} />
          <ListItemButton component="a" href="/" sx={{ padding: 8 }} onClick={() => setActiveSessionId(null)}>
            <ListItemIcon sx={{ color: 'primary.main', minWidth: 40 }}>
              <Home size={20} />
            </ListItemIcon>
            <ListItemText primary="Seluruh SOP" />
          </ListItemButton>
        </List>
      </Box>
    </Box>
  );
}