/**
 * Katalog Induk SOP — halaman pengelolaan katalog (Tahap 4).
 * Diintegrasi dengan UI Nusantara V1. Tidak membuat aplikasi terpisah.
 * Tidak menghilangkan fungsi chat Nusantara.
 */

import {
  useState,
  useEffect,
  useMemo,
  type ReactNode,
} from 'react';
import {Link, useLocation} from '@tanstack/react-router';
import {useAdminAuth} from '../auth';
import {
  fetchCatalogList,
  fetchCatalogSummary,
  fetchCatalogDuplicates,
  fetchCatalogDocument,
  fetchCatalogSources,
  fetchCatalogVerification,
  scanCatalog,
  updateCatalogDocument,
  verifyCatalogDocument,
  exportCatalog,
} from './catalog-api';
import type {
  CatalogDocument,
  CatalogSummary,
  IdentityStatus,
  Category,
  VerificationMethod,
  ReadinessStatus,
  SourceFile,
  VerificationEvent,
} from './catalog-types';

const STATUS_COLORS: Record<IdentityStatus, string> = {
  UNREVIEWED: '#9aa7b0',
  OCR_CANDIDATE: '#d9a443',
  VISUALLY_VERIFIED: '#4a9e73',
  AUTHORITATIVELY_VERIFIED: '#1f7a46',
  IDENTITY_CONFLICT: '#c45353',
};

const CATEGORY_LABELS: Record<Category, string> = {
  CAPIL: 'CAPIL',
  DAFDUK: 'DAFDUK',
  PIAK: 'PIAK',
  UNKNOWN: 'Tidak diketahui',
};

const STATUS_LABELS: Record<IdentityStatus, string> = {
  UNREVIEWED: 'Belum ditinjau',
  OCR_CANDIDATE: 'Kandidat OCR',
  VISUALLY_VERIFIED: 'Terverifikasi visual',
  AUTHORITATIVELY_VERIFIED: 'Terverifikasi otoritatif',
  IDENTITY_CONFLICT: 'Konflik identitas',
};

function Badge({status}:{status:string}) {
  const color = STATUS_COLORS[status as IdentityStatus] ?? '#66707a';
  return (
    <span
      className="catalog-badge"
      style={{
        background: color,
        color: '#ffffff',
        fontSize: '11px',
        fontWeight: 600,
        padding: '2px 8px',
        borderRadius: '4px',
        textTransform: 'uppercase',
        letterSpacing: '0.5px',
      }}
    >
      {status}
    </span>
  );
}

export function CatalogPage() {
  const {token} = useAdminAuth();
  const location = useLocation();

  // State
  const [documents, setDocuments] = useState<CatalogDocument[]>([]);
  const [total, setTotal] = useState(0);
  const [limit, setLimit] = useState(50);
  const [offset, setOffset] = useState(0);
  const [categoryFilter, setCategoryFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [summary, setSummary] = useState<CatalogSummary | null>(null);
  const [duplicates, setDuplicates] = useState<any[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<CatalogDocument | null>(null);
  const [view, setView] = useState<'list' | 'detail'>('list');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<{
    total_pdf: number;
    unique_content: number;
    duplicate_groups: number;
    message: string;
  } | null>(null);
  const [verifyOpen, setVerifyOpen] = useState(false);
  const [verifyDocId, setVerifyDocId] = useState<string>('');
  const [verifyStatus, setVerifyStatus] = useState<IdentityStatus>('UNREVIEWED');
  const [verifyMethod, setVerifyMethod] = useState<VerificationMethod>('OCR');
  const [verifyActor, setVerifyActor] = useState<string>('');
  const [verifyEvidence, setVerifyEvidence] = useState<string>('');
  const [verifyNotes, setVerifyNotes] = useState<string>('');
  const [metadataEditOpen, setMetadataEditOpen] = useState(false);
  const [editDocId, setEditDocId] = useState<string>('');
  const [exportFormat, setExportFormat] = useState<'json' | 'csv' | 'xlsx'>('json');

  // Initialize from URL params
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    setCategoryFilter(params.get('category') ?? '');
    setStatusFilter(params.get('status') ?? '');
    setSearchQuery(params.get('q') ?? '');
  }, [location.search]);

  // Load data
  useEffect(() => {
    loadData();
  }, [categoryFilter, statusFilter, searchQuery, limit, offset, token]);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [listData, summaryData, dupData] = await Promise.all([
        fetchCatalogList({
          limit,
          offset,
          category: categoryFilter || undefined,
          identityStatus: statusFilter || undefined,
          search: searchQuery || undefined,
          token: token?.trim() || undefined,
        }),
        fetchCatalogSummary(token?.trim() || undefined),
        fetchCatalogDuplicates(token?.trim() || undefined),
      ]);
      setDocuments(listData.items);
      setTotal(listData.total);
      setSummary(summaryData);
      setDuplicates(dupData);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Gagal memuat data katalog.',
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleScan() {
    if (!token?.trim()) {
      setError('Token operator diperlukan untuk memulai inventarisasi.');
      return;
    }
    setLoading(true);
    try {
      const result = await scanCatalog(token);
      setScanResult(result);
      await loadData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Gagal menjalankan inventarisasi.',
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleVerify() {
    if (!verifyDocId) return;
    try {
      await verifyCatalogDocument(verifyDocId, {
        document_id: verifyDocId,
        new_status: verifyStatus,
        verification_method: verifyMethod,
        evidence_reference: verifyEvidence || undefined,
        notes: verifyNotes || undefined,
        actor: verifyActor || 'operator',
      }, token);
      setVerifyOpen(false);
      await loadData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Gagal mencatat verifikasi.',
      );
    }
  }

  async function handleUpdateMetadata(doc: CatalogDocument, updates: any) {
    try {
      await updateCatalogDocument(doc.document_id, updates, token);
      await loadData();
      setMetadataEditOpen(false);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Gagal memperbarui metadata.',
      );
    }
  }

  const filteredCategories = useMemo(() => {
    const cats = new Set<string>();
    documents.forEach((d) => cats.add(d.category));
    return Array.from(cats).sort();
  }, [documents]);

  const filteredStatuses = useMemo(() => {
    const stats = new Set<string>();
    documents.forEach((d) => stats.add(d.identity_status));
    return Array.from(stats).sort();
  }, [documents]);

  if (view === 'detail' && selectedDoc) {
    return <CatalogDetailView
      doc={selectedDoc}
      onBack={() => setView('list')}
      onUpdate={handleUpdateMetadata}
      onVerify={(doc) => {
        setVerifyDocId(doc.document_id);
        setVerifyStatus(doc.identity_status);
        setVerifyMethod(doc.verification_method ?? 'OCR');
        setVerifyActor('');
        setVerifyEvidence('');
        setVerifyNotes('');
        setVerifyOpen(true);
      }}
      token={token}
    />;
  }

  return (
    <div className="catalog-page">
      <header>
        <div>
          <div className="eyebrow">KATALOG INDUK SOP · NUSANTARA V1</div>
          <h1>Katalog SOP</h1>
        </div>
        <div style={{display:'flex',gap:10,alignItems:'center'}}>
          <button onClick={handleScan} disabled={loading || !token?.trim()}>
            {loading ? 'Memindai…' : 'Mulai Inventarisasi'}
          </button>
          <button onClick={() => setExportFormat('json')}>
            Ekspor JSON
          </button>
          <button onClick={() => setExportFormat('csv')}>
            Ekspor CSV
          </button>
          <button onClick={() => setExportFormat('xlsx')}>
            Ekspor XLSX
          </button>
        </div>
      </header>

      {scanResult && (
        <section className="panel scan-result">
          <h2>Hasil Inventarisasi</h2>
          <div className="metrics">
            <div className="metric">
              <strong>{scanResult.total_pdf}</strong><span>File sumber PDF</span>
            </div>
            <div className="metric">
              <strong>{scanResult.unique_content}</strong><span>Konten unik</span>
            </div>
            <div className="metric">
              <strong>{scanResult.duplicate_groups}</strong><span>Kelompok duplikat</span>
            </div>
          </div>
          <p>{scanResult.message}</p>
        </section>
      )}

      {error && <section className="panel error" role="alert">{error}</section>}

      <section className="panel dashboard">
        <h2>Dashboard Katalog</h2>
        <div className="dashboard-grid">
          <div className="card">
            <h3>File Sumber</h3>
            <div className="big-number">{summary?.total_source_files ?? '-'}</div>
          </div>
          <div className="card">
            <h3>Konten Unik</h3>
            <div className="big-number">{summary?.total_unique_content ?? '-'}</div>
          </div>
          <div className="card">
            <h3>Dokumen Teridentifikasi</h3>
            <div className="big-number">{summary?.total_documents ?? '-'}</div>
          </div>
          <div className="card">
            <h3>Kelompok Duplikat</h3>
            <div className="big-number">{summary?.total_duplicate_groups ?? '-'}</div>
          </div>
        </div>

        <div className="dashboard-grid category-grid">
          <h3>Distribusi Kategori</h3>
          {summary?.by_category && Object.entries(summary.by_category).map(
            ([cat, count]) => (
              <div key={cat} className="stat-item">
                <span>{CATEGORY_LABELS[cat as Category] ?? cat}</span>
                <strong>{count}</strong>
              </div>
            ),
          )}
        </div>

        <div className="dashboard-grid status-grid">
          <h3>Distribusi Status Identitas</h3>
          {summary?.by_identity_status && Object.entries(summary.by_identity_status).map(
            ([status, count]) => (
              <div key={status} className="stat-item">
                <Badge status={status} />
                <strong>{count}</strong>
              </div>
            ),
          )}
        </div>
      </section>

      <section className="panel list-panel">
        <h2>Daftar Dokumen SOP</h2>

        <div className="toolbar">
          <div className="search-box">
            <input
              type="text"
              placeholder="Cari nomor, judul, atau nama file…"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setOffset(0);
              }}
            />
          </div>
          <div className="filter-group">
            <label>Kategori</label>
            <select
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">Semua</option>
              {['CAPIL','DAFDUK','PIAK','UNKNOWN'].map((cat) => (
                <option key={cat} value={cat}>{CATEGORY_LABELS[cat as Category]}</option>
              ))}
            </select>
          </div>
          <div className="filter-group">
            <label>Status Verifikasi</label>
            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">Semua</option>
              {Object.entries(STATUS_LABELS).map(([key, label]) => (
                <option key={key} value={key}>{label}</option>
              ))}
            </select>
          </div>
          <div className="pagination">
            <button
              disabled={offset === 0 || loading}
              onClick={() => setOffset(Math.max(0, offset - limit))}
            >
              Sebelumnya
            </button>
            <span>
              {offset + 1} – {Math.min(offset + limit, total)} dari {total}
            </span>
            <button
              disabled={offset + limit >= total || loading}
              onClick={() => setOffset(offset + limit)}
            >
              Selanjutnya
            </button>
          </div>
        </div>

        {loading && <p role="status">Memuat data katalog…</p>}

        <table className="catalog-table">
          <thead>
            <tr>
              <th>Nomor SOP</th>
              <th>Judul</th>
              <th>Kategori</th>
              <th>Status Identitas</th>
              <th>File Sumber</th>
              <th>SHA-256</th>
              <th>Tindakan</th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => (
              <tr key={doc.document_id}>
                <td>
                  {doc.official_sop_number ? (
                    <span>{doc.official_sop_number}</span>
                  ) : (
                    <span className="muted">Belum diidentifikasi</span>
                  )}
                </td>
                <td>
                  {doc.official_title ? (
                    <span>{doc.official_title}</span>
                  ) : (
                    <span className="muted">Belum diketahui</span>
                  )}
                </td>
                <td>{CATEGORY_LABELS[doc.category]}</td>
                <td><Badge status={doc.identity_status} /></td>
                <td>
                  {doc.sources.length > 0 ? (
                    <span title={doc.sources.map(s => s.source_filename).join(', ')}>
                      {doc.sources[0].source_filename}
                      {doc.sources.length > 1 && (
                        <span className="alias-count"> +{doc.sources.length - 1}</span>
                      )}
                    </span>
                  ) : (
                    <span className="muted">-</span>
                  )}
                </td>
                <td>
                  <code className="sha256">
                    {doc.content_id.slice(0, 16)}…
                  </code>
                </td>
                <td>
                  <button
                    onClick={() => {
                      setSelectedDoc(doc);
                      setView('detail');
                    }}
                  >
                    Detail
                  </button>
                </td>
              </tr>
            ))}
            {documents.length === 0 && (
              <tr>
                <td colSpan={7} className="empty">
                  Tidak ada dokumen yang cocok dengan filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>

        {duplicates.length > 0 && (
          <div className="duplicate-alert">
            <h3>⚠ Duplikasi Terdeteksi</h3>
            <p>
              {duplicates.length} kelompok konten memiliki lebih dari satu nama file.
              Gunakan halaman detail untuk melihat semua alias sumber.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}

interface CatalogDetailViewProps {
  doc: CatalogDocument;
  onBack: () => void;
  onUpdate: (doc: CatalogDocument, updates: any) => Promise<void>;
  onVerify: (doc: CatalogDocument) => void;
  token: string | undefined;
}

function CatalogDetailView({
  doc,
  onBack,
  onUpdate,
  onVerify,
  token,
}: CatalogDetailViewProps) {
  const [sources, setSources] = useState<SourceFile[]>([]);
  const [history, setHistory] = useState<VerificationEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [editDraft, setEditDraft] = useState({
    official_sop_number: doc.official_sop_number ?? '',
    official_title: doc.official_title ?? '',
    category: doc.category,
    revision: doc.revision ?? '',
    verification_notes: doc.verification_notes ?? '',
  });

  useEffect(() => {
    loadDetail();
  }, [doc.document_id]);

  async function loadDetail() {
    setLoading(true);
    try {
      const [docData, srcData, histData] = await Promise.all([
        fetchCatalogDocument(doc.document_id, token?.trim() || undefined),
        fetchCatalogSources(doc.document_id, token?.trim() || undefined),
        fetchCatalogVerification(doc.document_id, token?.trim() || undefined),
      ]);
      setSources(srcData);
      setHistory(histData);
      setEditDraft({
        official_sop_number: docData.official_sop_number ?? '',
        official_title: docData.official_title ?? '',
        category: docData.category,
        revision: docData.revision ?? '',
        verification_notes: docData.verification_notes ?? '',
      });
    } catch (err) {
      // Detail view will still show basic info
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="catalog-detail">
      <header>
        <button onClick={onBack} className="back-button">← Kembali ke daftar</button>
        <div>
          <div className="eyebrow">DETAIL DOKUMEN SOP</div>
          <h1>{doc.official_sop_number ?? 'Belum diidentifikasi'}</h1>
        </div>
      </header>

      {loading && <p role="status">Memuat detail dokumen…</p>}

      {!loading && (
        <>
          <section className="panel detail-section">
            <h2>Identitas Dokumen</h2>
            <dl className="detail-list">
              <div className="detail-row">
                <dt>Nomor SOP Resmi</dt>
                <dd>{doc.official_sop_number ? (
                  <span>{doc.official_sop_number}</span>
                ) : (
                  <span className="muted">Belum diidentifikasi</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Judul Resmi</dt>
                <dd>{doc.official_title ? (
                  <span>{doc.official_title}</span>
                ) : (
                  <span className="muted">Belum diketahui</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Kategori</dt>
                <dd>{CATEGORY_LABELS[doc.category]}</dd>
              </div>
              <div className="detail-row">
                <dt>Tanggal Terbit</dt>
                <dd>{doc.issue_date ? (
                  <span>{doc.issue_date}</span>
                ) : (
                  <span className="muted">Belum diketahui</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Revisi</dt>
                <dd>{doc.revision ? (
                  <span>{doc.revision}</span>
                ) : (
                  <span className="muted">Belum diketahui</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Status Identitas</dt>
                <dd><Badge status={doc.identity_status} /></dd>
              </div>
              <div className="detail-row">
                <dt>Metode Verifikasi</dt>
                <dd>{doc.verification_method ? (
                  <span>{doc.verification_method}</span>
                ) : (
                  <span className="muted">Belum diverifikasi</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Catatan Verifikasi</dt>
                <dd>{doc.verification_notes ? (
                  <span>{doc.verification_notes}</span>
                ) : (
                  <span className="muted">-</span>
                )}</dd>
              </div>
              <div className="detail-row">
                <dt>Diperbarui</dt>
                <dd>{doc.updated_at}</dd>
              </div>
            </dl>

            {doc.identity_status === 'IDENTITY_CONFLICT' && (
              <div className="conflict-warning">
                ⚠ Konflik identitas terdeteksi. Dokumen ini tidak boleh masuk ke
                ingestion final hingga konflik resolved.
              </div>
            )}
          </section>

          <section className="panel detail-section">
            <h2>Alias Sumber</h2>
            <p>
              Semua nama file yang merujuk pada konten SHA-256 yang sama.
              Nama file bukan nomor SOP resmi.
            </p>
            <table className="sources-table">
              <thead>
                <tr>
                  <th>Nama File Sumber</th>
                  <th>Arsip Path</th>
                  <th>SHA-256</th>
                  <th>Ukuran (byte)</th>
                  <th>Halaman</th>
                </tr>
              </thead>
              <tbody>
                {sources.map((src) => (
                  <tr key={src.source_id}>
                    <td>{src.source_filename}</td>
                    <td><code>{src.archive_path}</code></td>
                    <td><code className="sha256">{src.source_sha256}</code></td>
                    <td>{src.file_size}</td>
                    <td>{src.page_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="panel detail-section">
            <h2>Riwayat Verifikasi</h2>
            <table className="history-table">
              <thead>
                <tr>
                  <th>Waktu</th>
                  <th>Status Sebelumnya</th>
                  <th>Status Baru</th>
                  <th>Metode</th>
                  <th>Aktor</th>
                  <th>Catatan</th>
                </tr>
              </thead>
              <tbody>
                {history.map((evt) => (
                  <tr key={evt.event_id}>
                    <td>{evt.timestamp}</td>
                    <td>{evt.previous_status ?? '<span class="muted">-</span>'}</td>
                    <td>{evt.new_status}</td>
                    <td>{evt.verification_method ?? '-'} </td>
                    <td>{evt.actor}</td>
                    <td>{evt.notes ?? '-'}</td>
                  </tr>
                ))}
                {history.length === 0 && (
                  <tr>
                    <td colSpan={6} className="empty">Belum ada riwayat verifikasi.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>

          <section className="panel detail-section">
            <h2>Persiapan Ingestion Knowledge Base</h2>
            <p>
              Katalog adalah lapisan metadata sebelum ingestion. Dokumen ini
              belum dimasukkan ke Knowledge Base dalam kontrak tahap katalog.
            </p>
            <div className="readiness-badge">
              <span>Kesiapan ingestion:</span>
              <span style={{fontWeight:600}}>
                Belum siap (NOT_READY)
              </span>
            </div>
          </section>

          <section className="panel detail-section">
            <h2>Perbarui Metadata</h2>
            <p>
              Mengubah metadata memerlukan konfirmasi pengguna dan hak akses
              operator yang sesuai. Metadata yang tidak diketahui dikosongkan,
              tidak diarang.
            </p>
            <form className="metadata-form" onSubmit={(e) => {
              e.preventDefault();
              const updates: any = {};
              if (editDraft.official_sop_number !== doc.official_sop_number)
                updates.official_sop_number = editDraft.official_sop_number || null;
              if (editDraft.official_title !== doc.official_title)
                updates.official_title = editDraft.official_title || null;
              if (editDraft.category !== doc.category)
                updates.category = editDraft.category;
              if (editDraft.revision !== doc.revision)
                updates.revision = editDraft.revision || null;
              if (editDraft.verification_notes !== doc.verification_notes)
                updates.verification_notes = editDraft.verification_notes || null;
              onUpdate(doc, updates);
            }}>
              <div className="form-group">
                <label>Nomor SOP Resmi</label>
                <input
                  type="text"
                  value={editDraft.official_sop_number}
                  onChange={(e) =>
                    setEditDraft({...editDraft, official_sop_number: e.target.value})
                  }
                />
              </div>
              <div className="form-group">
                <label>Judul Resmi</label>
                <input
                  type="text"
                  value={editDraft.official_title}
                  onChange={(e) =>
                    setEditDraft({...editDraft, official_title: e.target.value})
                  }
                />
              </div>
              <div className="form-group">
                <label>Kategori</label>
                <select
                  value={editDraft.category}
                  onChange={(e) =>
                    setEditDraft({...editDraft, category: e.target.value as Category})
                  }
                >
                  <option value="CAPIL">CAPIL</option>
                  <option value="DAFDUK">DAFDUK</option>
                  <option value="PIAK">PIAK</option>
                  <option value="UNKNOWN">Tidak diketahui</option>
                </select>
              </div>
              <div className="form-group">
                <label>Revisi</label>
                <input
                  type="text"
                  value={editDraft.revision}
                  onChange={(e) =>
                    setEditDraft({...editDraft, revision: e.target.value})
                  }
                />
              </div>
              <div className="form-group">
                <label>Catatan Verifikasi</label>
                <textarea
                  value={editDraft.verification_notes}
                  onChange={(e) =>
                    setEditDraft({...editDraft, verification_notes: e.target.value})
                  }
                  rows={3}
                />
              </div>
              <button type="submit" disabled={!token?.trim()}>
                Simpan Perubahan
              </button>
            </form>
          </section>

          <section className="panel detail-section">
            <h2>Catat Verifikasi</h2>
            <p>
              Verifikasi harus didasarkan pada bukti otoritatif, bukan asumsi.
              Status OCR hanya menghasilkan kandidat metadata.
            </p>
            <button onClick={() => onVerify(doc)}>
              Buka Form Verifikasi
            </button>
          </section>
        </>
      )}
    </div>
  );
}
