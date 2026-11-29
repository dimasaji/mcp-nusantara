// SMART-06 Design System — Breakpoint Tokens (mobile-first)

export const breakpoints = {
  xs: 0,
  sm: 600,    // 360 × 800
  md: 768,    // 768 × 1024
  lg: 1024,   // 1024 × 768 / 1366 × 768
  xl: 1366,   // 1366 × 768
  xxl: 1920,  // 1920 × 1080
} as const;

export type BreakpointKey = keyof typeof breakpoints;
