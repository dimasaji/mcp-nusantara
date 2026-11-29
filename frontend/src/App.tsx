// SMART-17 — Main App Router (state-based, frontend-only)
// Routes: chat, knowledge, documents, data, settings

import React, { useState } from 'react';
import { CssBaseline, Box } from '@mui/material';
import { Layout } from '@/components/layout/Layout';
import { ChatInterface } from '@/components/chat/ChatInterface';
import { KnowledgeWorkspace } from '@/features/knowledge/KnowledgeWorkspace';
import { DocumentWorkspace } from '@/features/documents/DocumentWorkspace';
import { DataVisualization } from '@/features/documents/DataVisualization';
import { Settings } from '@/features/settings/Settings';
import { WelcomeScreen } from '@/features/conversation/WelcomeScreen';

type View = 'welcome' | 'chat' | 'knowledge' | 'documents' | 'data' | 'settings';

export function App() {
  const [view, setView] = useState<View>('welcome');

  return (
    <Layout>
      {view === 'welcome' ? (
        <WelcomeScreen onNewChat={() => setView('chat')} onSelectPrompt={() => setView('chat')} />
      ) : view === 'chat' ? (
        <ChatInterface sessionId="default" />
      ) : view === 'knowledge' ? (
        <KnowledgeWorkspace />
      ) : view === 'documents' ? (
        <DocumentWorkspace />
      ) : view === 'data' ? (
        <DataVisualization />
      ) : (
        <Settings />
      )}
    </Layout>
  );
}

export default App;
