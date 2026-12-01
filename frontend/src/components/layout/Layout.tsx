// WP-07: Intelligent Conversational Interface
// Main layout wrapper with sidebar and header

import React, { useState } from 'react';
import { Box, Typography, AppBar, Toolbar, IconButton, Drawer, List, ListItem, ListItemButton, ListItemIcon, ListItemText, Divider } from '@mui/material';
import { Menu as MenuIcon, Home, Chat, Library, Dashboard, Settings, Search } from 'lucide-react';

interface LayoutProps {
  children: React.ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleDrawerToggle = () => setMobileOpen((prev) => !prev);

  const drawer = (
    <Box sx={{ width: '260px', flexShrink: 0 }}>
      <List sx={{ width: '260px' }}>
        <ListItemButton component="a" href="/" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Home size={24} />
          </ListItemIcon>
          <ListItemText primary="Beranda" />
        </ListItemButton>
        <ListItemButton component="a" href="/chat" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Chat size={24} />
          </ListItemIcon>
          <ListItemText primary="Chat Nusantara" />
        </ListItemButton>
        <ListItemButton component="a" href="/knowledge" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Library size={24} />
          </ListItemIcon>
          <ListItemText primary="Knowledge Base" />
        </ListItemButton>
        <Divider sx={{ my: 2 }} />
        <ListItemButton component="a" href="/settings" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'text.secondary' }}>
            <Settings size={24} />
          </ListItemIcon>
          <ListItemText primary="Pengaturan" />
        </ListItemButton>
      </List>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar position="fixed" sx={{ zIndex: theme => theme.zIndex.drawer + 1 }}>
        <Toolbar>
          <IconButton
            color="inherit"
            edge="start"
            onClick={() => setMobileOpen((prev) => !prev)}
            sx={{ mr: 2 }}
          >
            <MenuIcon />
          </IconButton>
          <Typography component="h1" variant="h6" color="inherit" sx={{ flexGrow: 1, fontWeight: 700 }}>
            Nusantara V1
          </Typography>
          <Box sx={{ flexGrow: 1 }} />
          <Button color="inherit">Masuk</Button>
        </Toolbar>
      </AppBar>
      <Drawer
        variant="temporary"
        open={mobileOpen}
        onClose={handleDrawerToggle}
        sx={{
          width: '260px',
          boxShadow: '0 4px 30px rgba(0, 0, 0, 0.1)',
        }}
      >
        <Box sx={{ padding: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, borderBottom: 1, borderColor: 'divider' }}>
            <Box sx={{ width: 40, height: 40, borderRadius: 8, background: 'primary.main', color: 'common.white', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 24, fontWeight: 800 }}>N</Box>
            <Typography variant="h6" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>Nusantara V1</Typography>
          </Box>
          <Typography variant="caption" color="text.secondary">Smart ASN</Typography>
        </Box>
        <SessionList />
        <Divider sx={{ my: 2 }} />
        <ListItemButton component="a" href="/" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Home size={24} />
          </ListItemIcon>
          <ListItemText primary="Beranda" />
        </ListItemButton>
        <ListItemButton component="a" href="/chat" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Chat size={24} />
          </ListItemIcon>
          <ListItemText primary="Chat Nusantara" />
        </ListItemButton>
        <ListItemButton component="a" href="/knowledge" sx={{ py: 1.5 }} onClick={() => setMobileOpen(false)}>
          <ListItemIcon sx={{ color: 'primary.main' }}>
            <Library size={24} />
          </ListItemIcon>
          <ListItemText primary="Knowledge Base" />
        </ListItemButton>
      </Box>
    </Box>
    <Box component="main" sx={{ flexGrow: 1, overflowX: 'hidden', p: 2 }}>
      <Container maxWidth="lg">
        {children}
      </Box>
    </Box>
  </Box>
  );
}