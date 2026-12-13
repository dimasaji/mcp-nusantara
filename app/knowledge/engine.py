"""Knowledge Engine facade used by the API and Hermes."""
from __future__ import annotations

import hashlib
import html
import io
import os
import re
import sqlite3
import subprocess
import zipfile
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from pypdf import PdfReader

from app.core.nusantara_config import NusantaraConfig
from app.security.filesystem import (
    FilesystemError,
    allowed_extension,
    check_size,
    read_bytes_safe,
    safe_resolve,
)

from .docling_config import tesseract_command
from .rag import RAG, create_rag
from .schemas import RetrievalEvidenceList


class KnowledgeEngine:
    @staticmethod
    def _source_title(text: str, fallback: str) -> str:
        # Scanned two-column headers may place the label after left-column
        # text, and OCR may read its colon as a semicolon. Keep the source
        # wording as an unverified suggestion; never repair OCR words by guess.
        # The label may appear anywhere on a line (e.g., after "(" in a
        # two-column header).  Require the captured title to start with a
        # capital letter so procedure steps (lowercase "b. ...") are not
        # mistaken for the title.  A colon/semicolon/hyphen after the label
        # is optional because some scans omit it.
        match = re.search(r'Nama\s*S\.?O\.?P\.?\s*[:;\-]?\s+([A-Z][^\r\n|]*)', text, re.M | re.I)
        return match.group(1).strip()[:1024] if match else fallback

    def __init__(self, rag: RAG | None = None, *, nusantara_config: NusantaraConfig | None = None):
        self.configuration = nusantara_config
        self._pipeline_initialized = False
        self._pipeline_schema_lock = Lock()
        self._pipeline_process_lock = Lock()
        self._skills_lock = Lock()
        self._skills = None
        self.rag = rag if rag is not None else (
            create_rag(nusantara_config=nusantara_config) if nusantara_config is not None else create_rag())

    @property
    def skills(self):
        with self._skills_lock:
            if self._skills is None:
                from app.skills.composition import build_skill_runtime
                self._skills = build_skill_runtime(self)
        return self._skills

    def ingest_document(self, document: Any):
        # Accept the lightweight API Document model as well as the canonical
        # DocumentIngestRequest used by RAG.
        from .schemas import DocumentIngestRequest
        if isinstance(document, DocumentIngestRequest):
            return self.rag.ingest_document(document)
        request = DocumentIngestRequest(
            document_id=getattr(document, "id", None),
            title=document.title,
            source=document.content,
            content_type="text/plain",
            metadata=getattr(document, "metadata", {}) or {},
        )
        return self.rag.ingest_document(request)

    @property
    def retrieval_top_k(self):
        return self.configuration.rag.top_k if self.configuration else self.rag._config.retrieval_top_k

    @staticmethod
    def document_scope(filter):
        scope = None
        if filter is not None and filter != {}:
            if set(filter) != {'document_ids'} or not isinstance(filter['document_ids'], list):
                raise ValueError('KNOWLEDGE_FILTER_NOT_SUPPORTED')
            scope = filter['document_ids']
            if len(scope) > 20 or any(not isinstance(x, str) or not x for x in scope):
                raise ValueError('KNOWLEDGE_DOCUMENT_SCOPE_INVALID')
        return scope

    def search_knowledge(self, query: str, top_k: int | None = None, filter: dict | None = None):
        scope = self.document_scope(filter)
        result = self.rag.query(query_text=query, top_k=top_k,
                                **({'document_ids': scope} if scope is not None else {}))
        query_terms = {w for w in re.findall(r'\w+', (query or '').casefold()) if len(w) > 2}
        for evidence in result.evidence_pack.evidence:
            info = self.rag.get_document_info(evidence.document_id)
            metadata = info.metadata if info else {}
            evidence.title = self._source_title(evidence.source, evidence.title)
            evidence.metadata['source_pages'] = metadata.get('source_pages', [])
            # Offset counters from chunkers can be approximate. Cite a page only
            # when the retrieved quotation occurs exactly once in original text.
            # Use the chunk's start_char/end_char if available, otherwise search.
            start = getattr(evidence, 'start_char', None)
            end = getattr(evidence, 'end_char', None)
            if start is None or end is None or start < 0:
                start = evidence.source.find(evidence.chunk) if evidence.chunk else -1
                if start >= 0:
                    end = start + len(evidence.chunk)
            # If exact match fails, try prefix match (first 80 chars of chunk)
            if start < 0 and evidence.chunk:
                prefix = evidence.chunk[:80].strip()
                if prefix:
                    start = evidence.source.find(prefix)
                    if start >= 0:
                        end = start + len(evidence.chunk)
            if start is not None and start >= 0:
                # Verify uniqueness: chunk should appear at most once
                if evidence.chunk and evidence.source.find(evidence.chunk, start + 1) < 0:
                    evidence.metadata['citation_pages'] = [p['page'] for p in metadata.get('source_pages', [])
                        if p['start'] < end and p['end'] > start]
                elif not evidence.chunk or evidence.source.find(evidence.chunk, start + 1) >= 0:
                    # Fallback: assign based on start position even if not unique
                    evidence.metadata['citation_pages'] = [p['page'] for p in metadata.get('source_pages', [])
                        if p['start'] <= start < p['end']]
            # Hybrid boost: combine vector score with keyword overlap so exact
            # term matches are not drowned by semantic-only neighbours.
            if query_terms:
                haystack = (getattr(evidence, 'chunk', '') or '').casefold()
                title = (getattr(evidence, 'title', '') or '').casefold()
                # TF-IDF-like lexical scoring
                overlap = 0.0
                for t in query_terms:
                    if t in haystack:
                        tf = haystack.count(t)
                        idf = 1.0 / (1.0 + haystack.count(t) * 0.1)
                        overlap += idf * min(tf, 3)
                title_overlap = sum(1 for t in query_terms if t in title)
                if overlap > 0 or title_overlap > 0:
                    base = float(getattr(evidence, 'score', 0.0) or 0.0)
                    boost = 0.05 * overlap + 0.40 * title_overlap
                    # Exact title/number match: if the query (case-insensitive) is a
                    # substring of the document title, add a large relevance bonus
                    # so the correct document ranks first.
                    q_lower = (query or '').casefold()
                    title_lower = title
                    if q_lower and q_lower in title_lower:
                        boost += 0.50
                    evidence.score = min(1.0, base + boost)
        # Filter out low-relevance noise so nonsense queries do not return spurious results.
        # Use a threshold of 0.40 to remove low-confidence matches while keeping
        # relevant documents.  This improves precision by reducing the number of
        # irrelevant results in the top-K.
        filtered = [e for e in result.evidence_pack.evidence if float(getattr(e, 'score', 0.0) or 0.0) >= 0.50]
        # Document-level grouping: keep only the best chunk per document so one
        # document cannot occupy many result positions.
        best = {}
        for e in filtered:
            did = getattr(e, 'document_id', None)
            if did not in best or float(getattr(e, 'score', 0.0) or 0.0) > float(getattr(best[did], 'score', 0.0) or 0.0):
                best[did] = e
        grouped = sorted(best.values(), key=lambda e: float(getattr(e, 'score', 0.0) or 0.0), reverse=True)
        if top_k:
            grouped = grouped[:top_k]
        return RetrievalEvidenceList(grouped, getattr(result, 'effective_profile', None))

    def search(self, query: str, top_k: int | None = None):
        return self.search_knowledge(query, top_k=top_k)

    def selected_document_evidence(self, document_id: str):
        """Exact operator selection can read the verified PDF table, without reindexing."""
        from .pdf_sop import activity_rows, rows_text
        from .schemas import Evidence
        from .sop_review import SOPReview

        doc = self.rag.get_document_info(document_id)
        if doc is None:
            return None
        path, raw, digest = SOPReview(self).source(document_id)
        if path is None or path.suffix.lower() != '.pdf':
            return None
        rows = activity_rows(raw)
        if not rows:
            return None
        text = rows_text(rows)
        # This is an exact source read, not a semantic relevance score upgrade.
        return RetrievalEvidenceList([Evidence(document_id=document_id,
            title=self._source_title(doc.source, doc.title), source=text, chunk=text,
            chunk_id=digest + ':tables', chunk_index=0, start_char=0, end_char=len(text),
            score=1., metadata={'sop_rows': rows, 'source_sha256': digest,
                'citation_pages': sorted({row['page'] for row in rows})})])

    def list_documents(self):
        return self.rag.list_documents()

    @contextmanager
    def _pipeline_db(self):
        """Pipeline audit/config lives beside the existing Chat vector index."""
        path = Path(self.rag._store.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with self._pipeline_schema_lock:
                if not self._pipeline_initialized:
                    connection.executescript("""
            CREATE TABLE IF NOT EXISTS knowledge_pipeline_runs (
                run_id TEXT PRIMARY KEY, filename TEXT NOT NULL, source_sha256 TEXT NOT NULL,
                status TEXT NOT NULL, reason TEXT, document_id TEXT, created_at TEXT NOT NULL,
                source_path TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_knowledge_pipeline_hash
                ON knowledge_pipeline_runs(source_sha256, status);
            CREATE TABLE IF NOT EXISTS knowledge_pipeline_config (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), watch_enabled INTEGER NOT NULL,
                watch_folder TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            INSERT OR IGNORE INTO knowledge_pipeline_config
                (singleton, watch_enabled, watch_folder, updated_at)
                VALUES (1, 0, 'data/knowledge/inbox', '');
                    """)
                    columns={row['name'] for row in connection.execute('PRAGMA table_info(knowledge_pipeline_runs)')}
                    if 'source_path' not in columns:
                        connection.execute('ALTER TABLE knowledge_pipeline_runs ADD COLUMN source_path TEXT')
                    connection.execute("UPDATE knowledge_pipeline_runs SET status='FAILED', reason='PROCESS_INTERRUPTED; Coba Lagi dari file tersimpan.' WHERE status='PROCESSING'")
                    connection.commit()
                    self._pipeline_initialized=True
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _extract_pipeline_text(filename: str, raw: bytes) -> str:
        suffix = Path(filename).suffix.lower()
        if suffix in {'.txt', '.md'}:
            return raw.decode('utf-8-sig')
        if suffix in {'.html', '.htm'}:
            from html.parser import HTMLParser
            class TextOnly(HTMLParser):
                def __init__(self): super().__init__(); self.parts=[]
                def handle_data(self, data): self.parts.append(data)
            parser=TextOnly(); parser.feed(raw.decode('utf-8-sig'))
            return html.unescape(' '.join(parser.parts))
        if suffix == '.pdf':
            return '\n'.join(KnowledgeEngine._extract_pdf_pages(raw))
        if suffix == '.docx':
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(__import__('io').BytesIO(raw)) as archive:
                root=ET.fromstring(archive.read('word/document.xml'))
            return '\n'.join(''.join(node.itertext()) for node in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'))
        raise ValueError('FORMAT_NOT_SUPPORTED')

    @staticmethod
    def _extract_pdf_pages(raw: bytes) -> list[str]:
        """Read each physical page independently; native text cannot hide a scan."""
        import io

        from pypdf import PdfReader

        pages = [page.extract_text() or '' for page in PdfReader(io.BytesIO(raw)).pages]
        sparse_pages = [index for index, text in enumerate(pages) if len(' '.join(text.split())) < 40]
        if not sparse_pages:
            return pages
        import pymupdf
        with pymupdf.open(stream=raw, filetype='pdf') as document:
            # A blank page or short native-only appendix is not a scan. OCR is
            # needed when sparse text coexists with raster content, or when
            # textless vector content may contain outlined text.
            needs_ocr = [index for index in sparse_pages
                         if document[index].get_image_info()
                         or (not pages[index].strip() and document[index].get_drawings())]
            if not needs_ocr:
                return pages
            command = tesseract_command()
            if not command:
                raise ValueError('OCR_NOT_AVAILABLE_FOR_SCANNED_PDF')
            for index in needs_ocr:
                pixmap = document[index].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                result = subprocess.run([command, 'stdin', 'stdout', '-l', 'ind+eng'],
                    input=pixmap.tobytes('png'), capture_output=True, timeout=30, check=False)
                if result.returncode:
                    raise ValueError('LOCAL_OCR_FAILED')
                pages[index] = result.stdout.decode('utf-8', errors='replace')
        return pages

    def _record_pipeline(self, filename: str, digest: str, status: str, reason: str | None = None,
                         document_id: str | None = None, source_path: str | None = None) -> dict[str, Any]:
        now=datetime.now(UTC).isoformat()
        run_id='kpr_'+hashlib.sha256(f'{digest}:{now}'.encode()).hexdigest()[:32]
        with self._pipeline_db() as conn:
            conn.execute('INSERT INTO knowledge_pipeline_runs (run_id,filename,source_sha256,status,reason,document_id,created_at,source_path) VALUES (?,?,?,?,?,?,?,?)',
                         (run_id,filename,digest,status,reason,document_id,now,source_path))
        return {'run_id':run_id,'filename':filename,'source_sha256':digest,'status':status,
                'reason':reason,'document_id':document_id,'created_at':now,'source_path':source_path}

    def _store_uploaded_source(self, filename: str, raw: bytes, digest: str) -> Path:
        """Keep the uploaded original beside Chat's active index without overwriting it."""
        if not allowed_extension(filename):
            raise ValueError('FORMAT_NOT_SUPPORTED')
        check_size(len(raw))
        root = Path(self.rag._store.db_path).resolve().parent
        folder = safe_resolve(root / 'source-documents', root=root)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f'{digest}{Path(filename).suffix.lower()}'
        target = safe_resolve(target, root=root)
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError('STORED_SOURCE_INTEGRITY_MISMATCH')
            return target
        try:
            with target.open('xb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError('STORED_SOURCE_INTEGRITY_MISMATCH')
        except OSError as exc:
            raise ValueError(f'ORIGINAL_FILE_SAVE_FAILED:{type(exc).__name__}') from exc
        return target

    def _finish_pipeline(self, processing, status, reason=None, document_id=None):
        with self._pipeline_db() as conn:
            conn.execute('UPDATE knowledge_pipeline_runs SET status=?,reason=?,document_id=? WHERE run_id=?',
                (status,reason,document_id,processing['run_id']))
        return {**processing,'status':status,'reason':reason,'document_id':document_id}

    def process_knowledge_source(self, filename: str, raw: bytes, document_id: str | None = None,
                                 source_metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        # Single V1 owner: serialize uploads and watcher work on the same index.
        with self._pipeline_process_lock:
            return self._process_knowledge_source(filename,raw,document_id,source_metadata)

    def intake_document(self, filename: str, raw: bytes):
        """Automatic intake shared by HTTP upload, inbox and retry."""
        from app.skills.composition import prepare_uploaded_source
        return prepare_uploaded_source(self, self.process_knowledge_source(filename, raw), filename)

    def _process_knowledge_source(self, filename, raw, document_id=None, source_metadata=None):
        """Extract, validate, deduplicate and index using Chat's existing RAG/store."""
        safe_name=Path(filename.replace('\\','/')).name[:200] or 'document'
        digest=hashlib.sha256(raw).hexdigest()
        if len(raw)>20*1024*1024:
            return self._record_pipeline(safe_name,digest,'FAILED','FILE_TOO_LARGE_MAX_20MB')
        with self._pipeline_db() as conn:
            prior=conn.execute("SELECT document_id FROM knowledge_pipeline_runs WHERE source_sha256=? AND status='READY' ORDER BY created_at DESC LIMIT 1",(digest,)).fetchone()
        if prior:
            try:
                stored=self._store_uploaded_source(safe_name,raw,digest)
            except Exception as exc:
                return self._record_pipeline(safe_name,digest,'FAILED',str(exc)[:300])
            return self._record_pipeline(safe_name,digest,'DUPLICATE','File identik sudah terindeks di Chat.',prior['document_id'],str(stored))
        try:
            stored=self._store_uploaded_source(safe_name,raw,digest)
        except Exception as exc:
            reason=str(exc).splitlines()[0][:300] or type(exc).__name__
            return self._record_pipeline(safe_name,digest,'FAILED',reason)
        processing=self._record_pipeline(safe_name,digest,'PROCESSING',source_path=str(stored))
        try:
            is_pdf = Path(safe_name).suffix.lower() == '.pdf'
            pdf_pages = self._extract_pdf_pages(raw) if is_pdf else None
            if pdf_pages is not None and not any(page.strip() for page in pdf_pages):
                # Halaman PDF kosong secara isi tetap dalam jalur PDF; tidak ada
                # bukti halaman fisik. Tekst tetap kosong, pipeline READY,
                # can_approve=False karena tidak ada isi untuk direview.
                text = ''
                pdf_pages = None
            else:
                text = '\n'.join(pdf_pages) if pdf_pages is not None else self._extract_pipeline_text(safe_name, raw)
            from .text_cleaning import clean_text, persist_intake_text
            raw_text, raw_pages = text, pdf_pages
            if pdf_pages is not None:
                pdf_pages = [clean_text(page) for page in pdf_pages]
                text = '\n'.join(pdf_pages)
            else:
                text = clean_text(text)
            normalized = ' '.join(text.split())
            if len(normalized) < 40 and not (is_pdf and pdf_pages is None):
                raise ValueError('EXTRACTED_TEXT_TOO_SHORT_OR_SCANNED; OCR_REQUIRED')
            # Character diversity is only a low-information screen, not an OCR
            # accuracy score. Bound the sample so long, readable SOPs are not
            # rejected merely because their alphabet stays the same.
            if normalized:
                quality_sample = normalized[:2048]
                if len(set(quality_sample))/len(quality_sample)<0.015:
                    raise ValueError('EXTRACTED_TEXT_QUALITY_CHECK_FAILED')
            digest_id=document_id or 'DOC-SHA256-'+digest
            from .store import SQLiteVectorStore
            if isinstance(self.rag._store,SQLiteVectorStore):
                existing=self.rag.get_document_info(digest_id)
                if existing is not None:
                    chunks=self.rag._store.get_chunks_by_document(digest_id)
                    if (existing.source==text and existing.metadata.get('source_sha256')==digest
                            and existing.metadata.get('pipeline_status')=='READY'
                            and chunks and len(chunks)==existing.chunks_count
                            and all(chunk.embedding.dimension==self.rag._config.embedding_dimension
                                and chunk.embedding.model==self.rag._config.embedding_model for chunk in chunks)):
                        return self._finish_pipeline(processing,'READY','Index pulih dari pemrosesan terputus; sumber belum disahkan.',digest_id)
                    raise ValueError('DOCUMENT_ID_CONFLICT_OR_INCOMPLETE; existing knowledge preserved')
            metadata={**(source_metadata or {}),'pipeline_status':'READY','source_sha256':digest,'source_filename':safe_name,
                      'source_authority':'UNVERIFIED','revision_status':'NOT_CONFIRMED_CURRENT',
                      'knowledge_preparation':None,
                      'source_pages':[],
                      'source_page_count': len(PdfReader(io.BytesIO(raw)).pages) if is_pdf else None,
                      'indexed_at':datetime.now(UTC).isoformat()}
            if not text:
                metadata['allow_empty_index'] = True
            metadata['text_cleaning'] = persist_intake_text(
                stored, digest_id, digest, raw_text, text, raw_pages, pdf_pages)
            title = self._source_title(text, safe_name)
            metadata['source_title'] = title
            # Offsets refer to the exact native/OCR text indexed above. Retain
            # physical page provenance for scans without re-extracting the PDF.
            if pdf_pages is not None:
                offset = 0
                metadata['source_pages'] = []
                for number, page_text in enumerate(pdf_pages, 1):
                    metadata['source_pages'].append({'page': number, 'start': offset,
                                                     'end': offset + len(page_text)})
                    offset += len(page_text) + 1
            from .schemas import DocumentIngestRequest
            result=self.rag.ingest_document(DocumentIngestRequest(document_id=digest_id,title=title,
                 source=text,content_type='text/plain',metadata=metadata))
            if not result.success:
                raise ValueError(result.error or 'INDEXING_FAILED')
            record=self._finish_pipeline(processing,'READY',document_id=digest_id)
            record.update(chunks_created=result.chunks_created,chunks_stored=result.chunks_stored,
                          total_time_ms=result.total_time_ms)
            return record
        except Exception as exc:
            reason=str(exc).splitlines()[0][:300] or type(exc).__name__
            return self._finish_pipeline(processing,'FAILED',reason)

    def retry_knowledge_source(self, run_id: str) -> dict[str, Any]:
        with self._pipeline_db() as conn:
            row=conn.execute('SELECT * FROM knowledge_pipeline_runs WHERE run_id=?',(run_id,)).fetchone()
        if row is None or row['status']!='FAILED' or not row['source_path']:
            raise ValueError('RETRY_SOURCE_UNAVAILABLE')
        source=Path(row['source_path'])
        root = Path(self.rag._store.db_path).resolve().parent
        try:
            source = safe_resolve(source, root=root)
        except FilesystemError:
            raise ValueError('RETRY_SOURCE_UNAVAILABLE')
        if not source.is_file() or source.is_symlink():
            raise ValueError('RETRY_SOURCE_UNAVAILABLE')
        try:
            raw = read_bytes_safe(source, root=root)
        except FilesystemError:
            raise ValueError('RETRY_SOURCE_UNAVAILABLE')
        if hashlib.sha256(raw).hexdigest() != row['source_sha256']:
            raise ValueError('STORED_SOURCE_INTEGRITY_MISMATCH')
        return self.intake_document(row['filename'], raw)

    def set_knowledge_watch(self, enabled: bool) -> dict[str, Any]:
        folder=(Path(self.rag._store.db_path).resolve().parent/'inbox').resolve()
        folder.mkdir(parents=True,exist_ok=True)
        now=datetime.now(UTC).isoformat()
        with self._pipeline_db() as conn:
            conn.execute('UPDATE knowledge_pipeline_config SET watch_enabled=?, watch_folder=?, updated_at=? WHERE singleton=1',
                         (int(enabled),folder.as_posix(),now))
        self._record_pipeline('folder-monitor',hashlib.sha256(f'{enabled}:{folder}'.encode()).hexdigest(),
                             'WATCH_ENABLED' if enabled else 'WATCH_DISABLED')
        return {'enabled':enabled,'folder':str(folder),'updated_at':now}

    def scan_knowledge_watch(self) -> int:
        with self._pipeline_db() as conn:
            config=conn.execute('SELECT * FROM knowledge_pipeline_config WHERE singleton=1').fetchone()
        if not config or not config['watch_enabled']:
            return 0
        folder = safe_resolve(
            Path(self.rag._store.db_path).resolve().parent / 'inbox',
            root=Path(self.rag._store.db_path).resolve().parent,
        )
        # The configured folder is the fixed inbox beside the active Chat DB.
        expected = folder
        if Path(config['watch_folder']).resolve() != expected:
            return 0
        done = 0
        root = Path(self.rag._store.db_path).resolve().parent
        for path in sorted(folder.iterdir()):
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                try:
                    safe_path = safe_resolve(path, root=root)
                except FilesystemError:
                    continue
                if not allowed_extension(safe_path.name):
                    continue
                check_size(safe_path.stat().st_size)
                try:
                    raw = read_bytes_safe(safe_path, root=root)
                except FilesystemError:
                    self._record_pipeline(
                        path.name, '0' * 64, 'FAILED', 'FILE_READ_FAILED:CONTAINMENT'
                    )
                    continue
                digest = hashlib.sha256(raw).hexdigest()
                with self._pipeline_db() as conn:
                    seen = conn.execute(
                        'SELECT 1 FROM knowledge_pipeline_runs WHERE source_sha256=?',
                        (digest,),
                    ).fetchone()
                if not seen:
                    self.intake_document(path.name, raw)
                    done += 1
            except OSError as exc:
                self._record_pipeline(path.name, '0' * 64, 'FAILED', f'FILE_READ_FAILED:{type(exc).__name__}')
        return done

    def knowledge_pipeline_status(self) -> dict[str, Any]:
        with self._pipeline_db() as conn:
            config=conn.execute('SELECT * FROM knowledge_pipeline_config WHERE singleton=1').fetchone()
            runs=[dict(row) for row in conn.execute('SELECT * FROM knowledge_pipeline_runs ORDER BY created_at DESC LIMIT 100')]
        documents=self.rag.list_documents()
        document_count=(documents.total if hasattr(documents,'total') else
                        len(documents.documents) if hasattr(documents,'documents') else len(documents))
        with self._pipeline_db() as conn:
            ready=conn.execute("SELECT COUNT(*) FROM documents WHERE json_extract(metadata_json, '$.pipeline_status')='READY'").fetchone()[0]
        indexed_documents = documents.documents if hasattr(documents, 'documents') else documents
        inventory = [{'document_id': doc.document_id, 'title': doc.title, 'chunks_count': doc.chunks_count,
                      'status': doc.metadata.get('pipeline_status', 'INDEXED'),
                      'source_verification': doc.metadata.get('source_verification', 'NOT_VERIFIED'),
                      'verification_reason': doc.metadata.get('verification_reason'),
                      'source_sha256': doc.metadata.get('source_sha256'),
                      'text_cleaning': doc.metadata.get('text_cleaning'),
                      'updated_at': doc.updated_at.isoformat()} for doc in indexed_documents]
        from .pipeline_overview import enrich_pipeline_status
        return enrich_pipeline_status(self, {'source':'Chat RAG SQLite store','database':str(Path(self.rag._store.db_path).resolve()),
                'documents_indexed':document_count,'pipeline_ready_documents':ready,'documents':inventory,
                'watch':{'enabled':bool(config['watch_enabled']),'folder':config['watch_folder'],
                         'updated_at':config['updated_at']},'runs':runs,'checked_at':datetime.now(UTC).isoformat()})
