// SMART-06 Design System — Accessibility Tokens (WCAG 2.2 AA)

export const accessibility = {
  focusRing: {
    color: '#0D9488',
    width: '2px',
    offset: '2px',
  },
  contrast: {
    minimum: 4.5,    // WCAG AA for normal text
    enhanced: 7.0,   // WCAG AAA for large text
  },
  touchTarget: '44px',  // Minimum touch target
  reduceMotion: '@media (prefers-reduced-motion: reduce)',
} as const;
