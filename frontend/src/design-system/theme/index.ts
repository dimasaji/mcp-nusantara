// SMART-06 Design System — MUI Theme
// Combines all design tokens into a Material UI theme
// Nusantara Smart ASN — Light & Dark mode

import { createTheme } from '@mui/material/styles';
import { colors } from '../tokens/colors';
import { typography } from '../tokens/typography';
import { spacing } from '../tokens/spacing';
import { borderRadius } from '../tokens/borderRadius';
import { shadow } from '../tokens/shadow';
import { motion } from '../tokens/motion';
import { breakpoints } from '../tokens/breakpoints';
import { zIndex } from '../tokens/zIndex';
import { accessibility } from '../tokens/accessibility';

const baseTheme = {
  typography: {
    fontFamily: typography.fontFamily.primary,
    fontSize: typography.fontSize.md,
    fontWeight: typography.fontWeight.regular,
    lineHeight: typography.lineHeight.normal,
    h1: typography.heading.h1,
    h2: typography.heading.h2,
    h3: typography.heading.h3,
    h4: typography.heading.h4,
    h5: typography.heading.h5,
    h6: typography.heading.h6,
    body1: {
      fontSize: typography.fontSize.md,
      lineHeight: typography.lineHeight.relaxed,
    },
    body2: {
      fontSize: typography.fontSize.sm,
      lineHeight: typography.lineHeight.relaxed,
    },
    button: {
      fontSize: typography.fontSize.md,
      fontWeight: typography.fontWeight.medium,
      textTransform: 'none',
    },
  },
  shape: {
    borderRadius: borderRadius.md,
  },
  breakpoints: {
    values: breakpoints as Record<string, number>,
  },
  zIndex,
  spacing: (factor: number) => spacing[4] && `${parseInt(spacing[4], 10) * factor}px`,
  transitions: {
    duration: {
      shortest: motion.duration.instant,
      shorter: motion.duration.micro,
      short: motion.duration.component,
      standard: motion.duration.page,
      complex: motion.duration.welcome,
    },
    easing: {
      easeInOut: motion.easing.easeInOut,
      easeOut: motion.easing.easeOut,
      easeIn: motion.easing.easeIn,
    },
  },
};

export const lightTheme = createTheme({
  ...baseTheme,
  palette: {
    mode: 'light',
    primary: {
      main: colors.light.primary,
      light: colors.light.primaryHover,
      dark: colors.light.primaryActive,
      contrastText: '#FFFFFF',
    },
    secondary: {
      main: colors.light.accent,
      light: colors.light.accentHover,
      dark: colors.light.accentHover,
      contrastText: '#0F172A',
    },
    text: {
      primary: colors.light.textPrimary,
      secondary: colors.light.textSecondary,
      disabled: colors.light.textMuted,
    },
    error: {
      main: colors.light.error,
    },
    warning: {
      main: colors.light.warning,
    },
    info: {
      main: colors.light.info,
    },
    success: {
      main: colors.light.success,
    },
    divider: colors.light.divider,
    action: {
      active: colors.light.textPrimary,
      hover: colors.light.primaryHover,
      selected: colors.light.primary,
      disabled: colors.light.textMuted,
    },
  },
  components: {
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: borderRadius.md,
          textTransform: 'none',
          fontWeight: typography.fontWeight.medium,
          boxShadow: 'none',
          '&:hover': {
            boxShadow: shadow.sm,
          },
        },
        containedPrimary: {
          backgroundColor: colors.light.primary,
          '&:hover': {
            backgroundColor: colors.light.primaryHover,
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: borderRadius.lg,
          border: `1px solid ${colors.light.border}`,
          boxShadow: shadow.sm,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
        },
        elevation1: {
          boxShadow: shadow.sm,
        },
        elevation2: {
          boxShadow: shadow.md,
        },
        elevation3: {
          boxShadow: shadow.lg,
        },
      },
    },
    MuiAppBar: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          boxShadow: '0 1px 2px 0 rgba(15, 23, 42, 0.05)',
        },
      },
    },
    MuiDrawer: {
      styleOverrides: {
        paper: {
          borderRight: `1px solid ${colors.light.border}`,
          boxShadow: shadow.md,
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-root': {
            borderRadius: borderRadius.md,
            '& fieldset': {
              borderColor: colors.light.border,
            },
            '&:hover fieldset': {
              borderColor: colors.light.primary,
            },
            '&.Mui-focused fieldset': {
              borderColor: colors.light.primary,
              boxShadow: `0 0 0 2px ${colors.light.primary}20`,
            },
          },
        },
      },
    },
  },
});

export const darkTheme = createTheme({
  ...baseTheme,
  palette: {
    mode: 'dark',
    primary: {
      main: colors.dark.primary,
      light: colors.dark.primaryHover,
      dark: colors.dark.primaryActive,
      contrastText: '#FFFFFF',
    },
    secondary: {
      main: colors.dark.accent,
      light: colors.dark.accentHover,
      dark: colors.dark.accentHover,
      contrastText: '#0B1120',
    },
    background: {
      default: colors.dark.background,
      paper: colors.dark.surface,
    },
    text: {
      primary: colors.dark.textPrimary,
      secondary: colors.dark.textSecondary,
      disabled: colors.dark.textMuted,
    },
    divider: colors.dark.divider,
    error: {
      main: colors.dark.error,
    },
    warning: {
      main: colors.dark.warning,
    },
    info: {
      main: colors.dark.info,
    },
    success: {
      main: colors.dark.success,
    },
    action: {
      active: colors.dark.textPrimary,
      hover: colors.dark.primaryHover,
      selected: colors.dark.primary,
      disabled: colors.dark.textMuted,
    },
  },
  components: {
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: borderRadius.md,
          textTransform: 'none',
          fontWeight: typography.fontWeight.medium,
          boxShadow: 'none',
          '&:hover': {
            boxShadow: shadow.sm,
          },
        },
        containedPrimary: {
          backgroundColor: colors.dark.primary,
          '&:hover': {
            backgroundColor: colors.dark.primaryHover,
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: borderRadius.lg,
          border: `1px solid ${colors.dark.border}`,
          boxShadow: shadow.sm,
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
        },
        elevation1: {
          boxShadow: shadow.sm,
        },
        elevation2: {
          boxShadow: shadow.md,
        },
        elevation3: {
          boxShadow: shadow.lg,
        },
      },
    },
    MuiAppBar: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.4)',
        },
      },
    },
    MuiDrawer: {
      styleOverrides: {
        paper: {
          borderRight: `1px solid ${colors.dark.border}`,
          boxShadow: shadow.md,
        },
      },
    },
    MuiTextField: {
      styleOverrides: {
        root: {
          '& .MuiOutlinedInput-root': {
            borderRadius: borderRadius.md,
            '& fieldset': {
              borderColor: colors.dark.border,
            },
            '&:hover fieldset': {
              borderColor: colors.dark.primary,
            },
            '&.Mui-focused fieldset': {
              borderColor: colors.dark.primary,
              boxShadow: `0 0 0 2px ${colors.dark.primary}20`,
            },
          },
        },
      },
    },
  },
});

export type ThemeMode = 'light' | 'dark';
export { colors, typography, spacing, borderRadius, shadow, motion, breakpoints, zIndex, accessibility };
