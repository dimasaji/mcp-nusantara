// SMART-07 Application Shell — Sidebar
import React, { useState, useEffect } from 'react';
import {
  Box, List, ListItem, ListItemButton, ListItemIcon, ListItemText,
  Divider, Avatar, Typography,
} from '@mui/material';
import { useTheme, useMediaQuery } from '@mui/material';
import { MessageCircle as Chat, Library, FileText as Assignment, Settings, ChevronLeft } from 'lucide-react';

interface SidebarProps {
  onClose: () => void;
  onItemClick: (key: string) => void;
  activeItem: string;
}

const NAV_ITEMS = [
  { key: 'chat', label: 'Obrolan', Icon: Chat },
  { key: 'knowledge', label: 'Pengetahuan', Icon: Library },
  { key: 'documents', label: 'Dokumen', Icon: Assignment },
  { key: 'settings', label: 'Pengaturan', Icon: Settings },
];

const NavItem = ({ item, active, onClick }: { item: typeof NAV_ITEMS[number]; active: boolean; onClick: () => void }) => {
  const Icon = item.Icon;
  return (
    <ListItem disablePadding>
      <ListItemButton
        selected={active}
        onClick={onClick}
        sx={{
          borderRadius: '10px', mx: 1, my: 0.5,
          '&:hover': { bgcolor: 'action.hover' },
          '&.Mui-selected': {
            bgcolor: 'primary.main', color: 'common.white',
            '&:hover': { bgcolor: 'primary.dark' },
            '& .MuiListItemIcon-root': { color: 'common.white' },
          },
        }}
      >
        <ListItemIcon sx={{ color: active ? 'common.white' : 'inherit', minWidth: 40 }}>
          <Icon size={20} />
        </ListItemIcon>
        <ListItemText primary={item.label} />
      </ListItemButton>
    </ListItem>
  );
};

export function Sidebar({ onClose, onItemClick, activeItem }: SidebarProps) {
  const theme = useTheme();
  const isMd = useMediaQuery(theme.breakpoints.up('md'));
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (isMd) setMobileOpen(false);
  }, [isMd]);

  const handleDrawerToggle = () => setMobileOpen((prev) => !prev);

  // Desktop sidebar
  const desktop = (
    <Box sx={{ width: 260, flexShrink: 0, borderRight: 1, borderColor: 'divider', display: isMd ? 'block' : 'none' }}>
      <Box sx={{ bgcolor: 'background.paper', height: '100vh', width: 260, borderRight: 1, borderColor: 'divider', display: 'flex', flexDirection: 'column' }}>
        <Box sx={{ px: 3, py: 3, display: 'flex', alignItems: 'center', gap: 2, borderBottom: 1, borderColor: 'divider' }}>
          <Avatar sx={{ bgcolor: 'primary', color: 'common.white' }} size={40}>N</Avatar>
          <Box>
            <Typography variant="h6" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>Nusantara</Typography>
            <Typography variant="caption" color="text.secondary">Smart ASN</Typography>
          </Box>
        </Box>
        <List>
          {NAV_ITEMS.map((item) => (
            <NavItem key={item.key} item={item} active={activeItem === item.key} onClick={() => onItemClick(item.key)} />
          ))}
        </List>
        <Divider sx={{ my: 2, mx: 2 }} />
        <ListItemButton
          onClick={() => onItemClick('settings')}
          sx={{ borderRadius: '10px', mx: 1, my: 0.5, color: 'text.secondary', '&:hover': { bgcolor: 'action.hover' } }}
        >
          <ListItemIcon sx={{ minWidth: 40, color: 'inherit' }}>
            <Settings size={20} />
          </ListItemIcon>
          <ListItemText primary="Pengaturan" />
        </ListItemButton>
      </Box>
      </Box>
  );

  // Mobile drawer
  const mobile = isMd ? null : (
    <Box sx={{ '& .MuiDrawer-paper': { width: 260, borderRight: 1, borderColor: 'divider' } }}>
      <Box sx={{ px: 3, py: 3, display: 'flex', alignItems: 'center', gap: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Avatar sx={{ bgcolor: 'primary', color: 'common.white' }} size={40}>N</Avatar>
        <Box>
          <Typography variant="h6" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>Nusantara</Typography>
          <Typography variant="caption" color="text.secondary">Smart ASN</Typography>
        </Box>
        <Box sx={{ ml: 'auto' }}>
          <button onClick={handleDrawerToggle} sx={{ p: 1, '&:hover': { bgcolor: 'action.hover' }, borderRadius: '8px' }}>
            <ChevronLeft size={24} />
          </button>
        </Box>
      </Box>
      <Box component="div" sx={{ height: '100vh', overflow: 'auto', borderRight: 1, borderColor: 'divider', display: 'flex', flexDirection: 'column' }}>
        <List>
          {NAV_ITEMS.map((item) => (
            <NavItem key={item.key} item={item} active={activeItem === item.key} onClick={() => { onItemClick(item.key); setMobileOpen(false); }} />
          ))}
        </List>
        <Divider sx={{ my: 2, mx: 2 }} />
        <ListItemButton
          onClick={() => { onItemClick('settings'); setMobileOpen(false); }}
          sx={{ borderRadius: '10px', mx: 1, my: 0.5, color: 'text.secondary', '&:hover': { bgcolor: 'action.hover' } }}
        >
          <ListItemIcon sx={{ minWidth: 40, color: 'inherit' }}>
            <Settings size={20} />
          </ListItemIcon>
          <ListItemText primary="Pengaturan" />
          </ListItemButton>
        </Box>
      </Box>
  );

  return (
    <>
      {desktop}
      {mobile}
    </>
  );
}
