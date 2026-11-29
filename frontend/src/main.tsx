// SMART-17 — Main App Router (state-based, frontend-only)
// Routes: chat, knowledge, documents, data, settings

import React from 'react';
import ReactDOM from 'react-dom/client';
import { App } from './App';
import './styles/index.css';
import { ThemeProvider } from '@/design-system/theme/ThemeProvider';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </React.StrictMode>,
);
