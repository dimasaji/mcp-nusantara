// SMART-06 Design System — Border Radius Tokens

export const borderRadius = {
  none: '0px',
  sm: '4px',
  md: '8px',
  lg: '10px',
  xl: '12px',
  '2xl': '16px',
  full: '9999px',
} as const;

export type BorderRadiusKey = keyof typeof borderRadius;
