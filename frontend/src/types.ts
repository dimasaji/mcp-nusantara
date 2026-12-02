export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
  citations?: Citation[];
  mode?: string;
  intent?: string;
  latencyMs?: number;
  error?: boolean;
}

export interface Citation {
  title: string;
  source_file: string;
  page_no?: number | null;
  document_id?: string;
  service?: string;
}

export interface ChatResponse {
  status: string;
  answer: string;
  answer_mode: string;
  session_id: string;
  intent: any;
  context: any;
  knowledge: { count: number; items: any[] };
  verification: { citation_valid: boolean; evidence_count: number; verified: boolean; issues: string[] };
  processing_status: string;
  latency_ms: number;
  request_id?: string;
}

export interface Session {
  id: string;
  name: string;
  updatedAt: string;
}

export interface BackendHealth {
  status: string;
  service: string;
  version: string;
  master_port: number;
  knowledge: {
    database: string;
    database_exists: boolean;
    documents: number;
    official_verified_documents: number;
    fail_closed: boolean;
  };
  ollama: {
    url: string;
    model: string;
    available: boolean;
  };
  config: {
    host: string;
    port: number;
    knowledge_db: string;
    extracted_dir: string;
    developer_mode: boolean;
  };
  memory: {
    rss_mb: number | null;
  };
}

export interface BackendReadiness {
  status: string;
  service: string;
  version: string;
  port: number;
  checks: {
    knowledge_database: string;
    ollama_available: boolean;
    llm_functional: boolean;
    circuit_breaker: string;
    deep_path_available: boolean;
    fast_path_available: boolean;
  };
  memory: {
    rss_mb: number | null;
  };
  timestamp: string;
}
