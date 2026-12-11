/**
 * Klien API Katalog Induk SOP — frontend.
 * Mengkomunikasikan dengan backend /v1/catalog.
 * Semua endpoint administratif memerlukan token operator (X-Admin-Token).
 */

import {
  type CatalogDocument,
  type CatalogListResponse,
  type CatalogSummary,
  type CatalogDocumentUpdate,
  type DuplicateGroup,
  type VerificationEvent,
  type VerifyRequest,
} from './catalog-types';

const CATALOG_BASE = '/v1/catalog';

async function catalogFetch(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<unknown> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };
  if (token && token.trim()) {
    headers['X-Admin-Token'] = token;
  }
  const response = await fetch(`${CATALOG_BASE}${path}`, {
    credentials: 'omit',
    cache: 'no-store',
    redirect: 'error',
    ...options,
    headers,
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null)) as
      | { detail?: string }
      | undefined;
    throw new Error(
      detail?.detail ||
        `Katalog API gagal (${response.status})`,
    );
  }
  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    return response.json();
  }
  return response.text();
}

export async function fetchCatalogList({
  limit = 50,
  offset = 0,
  category,
  identityStatus,
  search,
  token,
}: {
  limit?: number;
  offset?: number;
  category?: string | null;
  identityStatus?: string | null;
  search?: string | null;
  token?: string;
}): Promise<CatalogListResponse> {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  if (category) params.set('category', category);
  if (identityStatus) params.set('identity_status', identityStatus);
  if (search) params.set('search', search);
  return (await catalogFetch(
    `?${params.toString()}`,
    undefined,
    token,
  )) as CatalogListResponse;
}

export async function fetchCatalogSummary(token?: string): Promise<CatalogSummary> {
  return (await catalogFetch('/summary', undefined, token)) as CatalogSummary;
}

export async function fetchCatalogDuplicates(token?: string): Promise<DuplicateGroup[]> {
  return (await catalogFetch('/duplicates', undefined, token)) as DuplicateGroup[];
}

export async function fetchCatalogDocument(
  documentId: string,
  token?: string,
): Promise<CatalogDocument> {
  return (await catalogFetch(
    `/${encodeURIComponent(documentId)}`,
    undefined,
    token,
  )) as CatalogDocument;
}

export async function fetchCatalogSources(
  documentId: string,
  token?: string,
): Promise<any[]> {
  return (await catalogFetch(
    `/${encodeURIComponent(documentId)}/sources`,
    undefined,
    token,
  )) as any[];
}

export async function fetchCatalogVerification(
  documentId: string,
  token?: string,
): Promise<VerificationEvent[]> {
  return (await catalogFetch(
    `/${encodeURIComponent(documentId)}/verification`,
    undefined,
    token,
  )) as VerificationEvent[];
}

export async function scanCatalog(token: string): Promise<{
  total_pdf: number;
  unique_content: number;
  duplicate_groups: number;
  message: string;
}> {
  return (await catalogFetch(
    '/scan',
    { method: 'POST' },
    token,
  )) as {
    total_pdf: number;
    unique_content: number;
    duplicate_groups: number;
    message: string;
  };
}

export async function updateCatalogDocument(
  documentId: string,
  updates: CatalogDocumentUpdate,
  token: string,
): Promise<CatalogDocument> {
  return (await catalogFetch(
    `/${encodeURIComponent(documentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(updates),
    },
    token,
  )) as CatalogDocument;
}

export async function verifyCatalogDocument(
  documentId: string,
  request: VerifyRequest,
  token: string,
): Promise<VerificationEvent> {
  return (await catalogFetch(
    `/${encodeURIComponent(documentId)}/verify`,
    { method: 'POST', body: JSON.stringify(request) },
    token,
  )) as VerificationEvent;
}

export async function exportCatalog(
  format: 'json' | 'csv' | 'xlsx' = 'json',
  token?: string,
): Promise<Response> {
  const response = await fetch(
    `${CATALOG_BASE}/export?format=${encodeURIComponent(format)}`,
    {
      credentials: 'omit',
      cache: 'no-store',
      redirect: 'error',
      headers: {
        ...(token && token.trim() ? { 'X-Admin-Token': token } : {}),
      },
    },
  );
  if (!response.ok) {
    const detail = (await response.json().catch(() => null)) as
      | { detail?: string }
      | undefined;
    throw new Error(
      detail?.detail || `Ekspor katalog gagal (${response.status})`,
    );
  }
  return response;
}
