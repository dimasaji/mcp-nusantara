// SMART-06 Design System — Elevation Tokens

export const elevation = {
  0: 'none',
  1: '0 1px 2px 0 rgba(15, 23, 42, 0.05)',
  2: '0 4px 6px -1px rgba(15, 23, 42, 0.08)',
  3: '0 10px 15px -3px rgba(15, 23, 42, 0.08)',
  4: '0 20px 25px -5px rgba(15, 23, 42, 0.08)',
} as const;

export type ElevationKey = keyof typeof elevation;
