// SMART-07 Application Shell — Header
import React, { useState } from 'react';
import { AppBar, Toolbar, IconButton, Avatar, Typography, Box, Menu, MenuItem } from '@mui/material';
import { Menu as MenuIcon, Sun, Moon, Bell, Search, MoreVertical } from 'lucide-react';

interface HeaderProps {
  onMenuClick: () => void;
  onThemeToggle: () => void;
  themeMode: 'light' | 'dark';
}

export function Header({ onMenuClick, onThemeToggle, themeMode }: HeaderProps) {
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);

  const handleMenuClick = (event: React.MouseEvent<HTMLElement>) => {
    setAnchorEl(event.currentTarget);
  };

  const handleClose = () => {
    setAnchorEl(null);
  };

  const isOpen = Boolean(anchorEl);

  return (
    <AppBar
      position="sticky"
      elevation={0}
      sx={{
        bgcolor: 'background.paper',
        color: 'text.primary',
        borderBottom: '1px solid',
        borderColor: 'divider',
        height: 56,
      }}
    >
      <Toolbar sx={{ px: 2 }}>
        <IconButton
          color="inherit"
          edge="start"
          onClick={onMenuClick}
          sx={{ mr: 2, display: { xs: 'flex', md: 'none' } }}
        >
          <MenuIcon size={24} />
        </IconButton>

        <Box sx={{ flexGrow: 1, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 2 }}>
          <Avatar sx={{ bgcolor: 'primary', color: 'common.white' }} size={36}>N</Avatar>
          <Typography variant="h6" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em', ml: 0.5 }}>
            Nusantara
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Smart ASN
          </Typography>
        </Box>

        <Box sx={{ flexGrow: 1 }} />

        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Box sx={{ position: 'relative', width: 280 }}>
            <Search size={18} sx={{ position: 'absolute', left: 8, top: '50%', transform: 'translateY(-50%)', color: 'text.secondary' }} />
            <input
              type="text"
              placeholder="Cari percakapan..."
              sx={{
                width: '100%',
                py: 1,
                px: 3.5,
                borderRadius: '10px',
                border: '1px solid',
                borderColor: 'divider',
                bgcolor: 'background.paper',
                color: 'text.primary',
                fontSize: 14,
                '&:focus': { borderColor: 'primary.main', outline: 'none', boxShadow: '0 0 0 2px rgba(13, 148, 136, 0.2)' },
              }}
            />
          </Box>
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <IconButton
            color="inherit"
            onClick={onThemeToggle}
            sx={{ p: 1 }}
            title="Ubah tema"
          >
            {themeMode === 'light' ? <Sun size={20} /> : <Moon size={20} />}
          </IconButton>

          <IconButton color="inherit" sx={{ p: 1 }} title="Notifikasi">
            <Bell size={20} />
          </IconButton>

          <IconButton
            onClick={handleMenuClick}
            sx={{ p: 1 }}
            aria-controls="user-menu"
            aria-haspopup="true"
          >
            <Avatar sx={{ bgcolor: 'primary', color: 'common.white' }} size={32}>AS</Avatar>
          </IconButton>

          <Menu
            anchorEl={anchorEl}
            open={isOpen}
            onClose={handleClose}
            anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
            transformOrigin={{ vertical: 'top', horizontal: 'right' }}
          >
            <MenuItem onClick={handleClose}>Profil</MenuItem>
            <MenuItem onClick={handleClose}>Pengaturan</MenuItem>
            <MenuItem divider onClick={handleClose}>Keluar</MenuItem>
          </Menu>
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <IconButton color="inherit" sx={{ p: 1 }}>
            <MoreVertical size={20} />
          </IconButton>
        </Box>
      </Toolbar>
    </AppBar>
  );
}
