// SMART-07 — Application Shell
// Single backend URL, env-configurable

import React from 'react';
import {
  Box,
  CssBaseline,
  AppBar,
  Toolbar,
  IconButton,
  Typography,
  Button,
  Container,
  useTheme,
} from '@mui/material';
import { MenuIcon } from 'lucide-react';

interface LayoutProps {
  children: React.ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const theme = useTheme();

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <CssBaseline />
      <AppBar position="fixed" sx={{ zIndex: theme.zIndex.drawer + 1 }}>
        <Toolbar>
          <IconButton color="inherit" edge="start" sx={{ mr: 2 }}>
            <MenuIcon />
          </IconButton>
          <Typography component="h1" variant="h6" color="inherit" sx={{ flexGrow: 1, fontWeight: 700 }}>
            Nusantara V1
          </Typography>
          <Box sx={{ flexGrow: 1 }} />
          <Button color="inherit">Masuk</Button>
        </Toolbar>
      </AppBar>
      <Box component="main" sx={{ flexGrow: 1, overflowX: 'hidden', p: 2, bgcolor: 'background.default' }}>
        <Container maxWidth="lg">{children}</Container>
      </Box>
    </Box>
  );
}

export default Layout;
