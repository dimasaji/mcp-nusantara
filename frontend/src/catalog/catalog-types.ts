/* eslint-disable @typescript-eslint/no-explicit-any */
/**
 * Tipe data Katalog Induk SOP — frontend.
 * Menyesuaikan skema respons dari backend /v1/catalog.
 */

export type IdentityStatus =
  | 'UNREVIEWED'
  | 'OCR_CANDIDATE'
  | 'VISUALLY_VERIFIED'
  | 'AUTHORITATIVELY_VERIFIED'
  | 'IDENTITY_CONFLICT';

export type VerificationMethod = 'OCR' | 'VISUAL' | 'AUTHORITATIVE';

export type Category = 'CAPIL' | 'DAFDUK' | 'PIAK' | 'UNKNOWN';

export type ReadinessStatus = 'NOT_READY' | 'READY' | 'BLOCKED';

export interface SourceFile {
  source_id: string;
  content_id: string;
  source_filename: string;
  archive_path: string;
  source_sha256: string;
  file_size: number;
  page_count: number;
  created_at: string;
}

export interface CatalogDocument {
  document_id: string;
  content_id: string;
  official_sop_number: string | null;
  official_title: string | null;
  category: Category;
  issue_date: string | null;
  revision: string | null;
  identity_status: IdentityStatus;
  verification_method: VerificationMethod | null;
  verification_notes: string | null;
  updated_at: string;
  sources: SourceFile[];
  verification_history: VerificationEvent[];
  ingestion_status: ReadinessStatus | null;
}

export interface VerificationEvent {
  event_id: string;
  document_id: string;
  previous_status: string | null;
  new_status: string;
  verification_method: VerificationMethod | null;
  evidence_reference: string | null;
  actor: string;
  timestamp: string;
  notes: string | null;
}

export interface CatalogSummary {
  total_source_files: number;
  total_unique_content: number;
  total_documents: number;
  total_duplicate_groups: number;
  by_category: Record<string, number>;
  by_identity_status: Record<string, number>;
  by_readiness: Record<string, number>;
}

export interface DuplicateGroup {
  content_sha256: string;
  file_size: number;
  page_count: number;
  source_files: string[];
  alias_count: number;
}

export interface CatalogListResponse {
  items: CatalogDocument[];
  total: number;
  limit: number;
  offset: number;
}

export interface VerifyRequest {
  document_id: string;
  new_status: IdentityStatus;
  verification_method: VerificationMethod;
  evidence_reference?: string | null;
  notes?: string | null;
  actor: string;
}

export interface CatalogDocumentUpdate {
  official_sop_number?: string | null;
  official_title?: string | null;
  category?: Category | null;
  issue_date?: string | null;
  revision?: string | null;
  verification_notes?: string | null;
}
