// SMART-06 Design System — Motion Tokens
// Standard durations per contract Article 13

export const motion = {
  // Durations (ms)
  duration: {
    instant: '80ms',
    micro: '120ms',
    component: '180ms',
    page: '250ms',
    welcome: '500ms',
  },
  // Easings
  easing: {
    easeOut: 'cubic-bezier(0.16, 1, 0.3, 1)',
    easeIn: 'cubic-bezier(0.4, 0, 0.2, 1)',
    easeInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
    spring: 'cubic-bezier(0.34, 1.56, 0.64, 1)',
  },
  // Transitions
  transition: {
    all: 'all 180ms cubic-bezier(0.16, 1, 0.3, 1)',
    opacity: 'opacity 180ms cubic-bezier(0.16, 1, 0.3, 1)',
    transform: 'transform 180ms cubic-bezier(0.16, 1, 0.3, 1)',
    color: 'color 180ms cubic-bezier(0.16, 1, 0.3, 1)',
    background: 'background-color 180ms cubic-bezier(0.16, 1, 0.3, 1)',
    height: 'height 250ms cubic-bezier(0.16, 1, 0.3, 1)',
    width: 'width 250ms cubic-bezier(0.16, 1, 0.3, 1)',
  },
} as const;
