// SMART-07 Application Shell — Layout
import React, { useState, useEffect } from 'react';
import { Box, CssBaseline, useTheme, useMediaQuery } from '@mui/material';
import { ThemeProvider, useTheme as useCtxTheme } from '@/design-system/theme/ThemeProvider';
import { Sidebar } from '@/components/layout/Sidebar';
import { Header } from '@/components/layout/Header';

interface LayoutProps {
  children: React.ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const theme = useTheme();
  const ctxTheme = useCtxTheme();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const isMd = useMediaQuery(theme.breakpoints.up('md'));

  useEffect(() => {
    if (isMd) setSidebarOpen(false);
  }, [isMd]);

  const handleDrawerToggle = () => setSidebarOpen((prev) => !prev);

  return (
    <ThemeProvider>
      <CssBaseline />
      <Box sx={{ display: 'flex', minHeight: '100vh' }}>
        {!isMd && sidebarOpen && (
          <Box
            onClick={handleDrawerToggle}
            sx={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              bgcolor: 'rgba(0, 0, 0, 0.3)',
              zIndex: 1000,
            }}
          />
        )}
        <Sidebar
          onClose={handleDrawerToggle}
          onItemClick={() => {
            if (!isMd) setSidebarOpen(false);
          }}
          activeItem="chat"
        />
        <Box component="main" sx={{ flexGrow: 1, height: '100vh', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          <Header onMenuClick={handleDrawerToggle} onThemeToggle={ctxTheme.toggleTheme} themeMode={ctxTheme.mode} />
          <Box component="main" sx={{ flexGrow: 1, overflow: 'auto', p: 2, bgcolor: 'background.default' }} pt={56}>
            {children}
          </Box>
        </Box>
      </Box>
    </ThemeProvider>
  );
}
