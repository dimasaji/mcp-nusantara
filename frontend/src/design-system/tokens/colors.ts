// SMART-06 Design System — Color Tokens
// Nusantara Smart ASN — Primary palette per contract Article 06

export const colors = {
  // Primary palette
  deepNavy: '#0F172A',
  nusantaraTeal: '#0D9488',
  refinedGold: '#D4AF37',
  lightCanvas: '#F8FAFC',
  whiteSurface: '#FFFFFF',
  slateNeutral: '#64748B',
  darkCanvas: '#0B1120',

  // Semantic colors (light mode)
  light: {
    background: '#F8FAFC',
    surface: '#FFFFFF',
    surfaceSecondary: '#F1F5F9',
    textPrimary: '#0F172A',
    textSecondary: '#64748B',
    textMuted: '#94A3B8',
    border: '#E2E8F0',
    divider: '#CBD5E1',
    primary: '#0D9488',
    primaryHover: '#0F766E',
    primaryActive: '#115E59',
    accent: '#D4AF37',
    accentHover: '#B4941F',
    success: '#10B981',
    warning: '#F59E0B',
    error: '#EF4444',
    info: '#3B82F6',
    shadow: 'rgba(15, 23, 42, 0.08)',
  },

  // Semantic colors (dark mode)
  dark: {
    background: '#0B1120',
    surface: '#111827',
    surfaceSecondary: '#1F2937',
    textPrimary: '#F8FAFC',
    textSecondary: '#94A3B8',
    textMuted: '#64748B',
    border: '#334155',
    divider: '#475569',
    primary: '#0D9488',
    primaryHover: '#14B8A6',
    primaryActive: '#14B8A6',
    accent: '#D4AF37',
    accentHover: '#F2CC3A',
    success: '#34D399',
    warning: '#FBBF24',
    error: '#F87171',
    info: '#60A5FA',
    shadow: 'rgba(0, 0, 0, 0.4)',
  },
} as const;

export type ColorKey = keyof typeof colors.light;
