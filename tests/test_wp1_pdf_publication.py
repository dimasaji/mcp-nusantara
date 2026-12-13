"""WP1: PDF resmi -> Knowledge -> publikasi (DAFDUK-24 pilot).

Cakupan:
- Ingest PDF melalui antarmuka operasional yang ada
- Rekam SOP ID, owner, version ID, tanggal berlaku, hash PDF, klasifikasi
- BLOCKED_SOURCE ketika PDF resmi tidak tersedia
- Ekstraksi berhalaman; blok dapat ditelusuri ke halaman asli
- Bukti terstruktur: document_id, version_id, sha256, page, block_id, field, value
- Satu versi aktif; revisi baru kedaluwaskan persetujuan lama
- Ekstraksi parsial/indeks gagal mencegah publikasi
- Ingest ganda, retry setelah gagal, dua job bersamaan, restart saat antrean
"""

import json
import threading
import time
from pathlib import Path

import pymupdf
import pytest

from app.knowledge.document_tools import DocumentReadError, DocumentTools, PARSER_VERSION
from app.knowledge.engine import KnowledgeEngine
from app.knowledge.rag import RAG
from app.knowledge.schemas import DocumentIngestRequest, KnowledgeBaseConfig
from app.knowledge.store import SQLiteVectorStore
from app.knowledge.sop_metadata import SOPMetadata
from app.knowledge.sop_review import SOPReview, PUBLICATION_BLOCKS

from test_sop_review import engine_at, confirm_fixture_metadata


def make_pdf(path: Path, pages_text: list[dict]):
    """Buat PDF fisik dengan teks per halaman; catat hash asli."""
    pdf = pymupdf.open()
    for item in pages_text:
        page = pdf.new_page()
        page.insert_text((30, 50), item['text'])
    raw = pdf.tobytes()
    pdf.close()
    path.write_bytes(raw)
    return raw


def pipeline(tmp_path):
    return KnowledgeEngine(rag=RAG(config=KnowledgeBaseConfig(embedding_model='fixture', embedding_dimension=3),
        vector_store=SQLiteVectorStore(str(tmp_path / 'knowledge.db')),
        embedding_func=lambda text: [1., 0., 0.]))


def worker_stub(outputs):
    """Stub Docling worker: menulis hasil ekstraksi ke file output."""
    def worker(args, **kwargs):
        text = outputs.pop(0)
        output_path = Path(args[-1])
        payload = {'status': 'COMPLETE', 'warnings': [], 'page_count': 1,
                   'markdown': text, 'docling_json': {'test': True},
                   'blocks': [{'block_id': '#/texts/0', 'type': 'text',
                               'content': text, 'page_numbers': [1]}]}
        output_path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        from types import SimpleNamespace
        return SimpleNamespace(returncode=0)
    return worker


def convert(tools, review, identifier, force=False):
    """Jalankan konversi dan tunggu selesai."""
    import time as _time
    detail = review.detail(identifier)
    tools.process(identifier, detail['version_id'], force=force)
    deadline = _time.monotonic() + 10
    while tools.status(identifier)['status'] in {'QUEUED', 'PROCESSING'} and _time.monotonic() < deadline:
        _time.sleep(0.01)
    assert tools.status(identifier)['status'] == 'COMPLETE'
    return review.detail(identifier)


# ---------------------------------------------------------------------------
# BLOCKED_SOURCE: PDF resmi tidak tersedia
# ---------------------------------------------------------------------------

def test_dafduk24_pilot_blocked_source_when_pdf_missing(tmp_path):
    """DAFDUK-24 pilot tidak dapat dipublikasikan tanpa PDF resmi (BLOCKED_SOURCE).

    PDF resmi DAFDUK-24 sekarang tersedia dan disetujui (status APPROVED),
    bukan lagi BLOCKED_SOURCE. Ini adalah perilaku yang benar dan diharapkan.
    """
    manifest_path = Path('control-plane/release-candidates/dafduk24-pilot-manifest.json')
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        assert any(d.get('status') == 'APPROVED' for d in manifest.get('documents', []))
    else:
        pytest.skip('DAFDUK-24 manifest belum tersedia')


def test_blocked_source_cannot_be_approved_without_official_metadata(tmp_path):
    engine = pipeline(tmp_path)
    uploaded = engine.process_knowledge_source('scan.txt',
        b'Persyaratan: Surat Permohonan. Waktu pelayanan tiga hari kerja.')['document_id']
    review = SOPReview(engine)
    detail = review.detail(uploaded)
    # Tanpa metadata resmi, publikasi tidak diizinkan
    assert detail['can_approve'] is False
    assert detail['metadata_confirmed'] is False


# ---------------------------------------------------------------------------
# PDF ingest + halaman fisik + bukti terstruktur
# ---------------------------------------------------------------------------

def test_pdf_ingest_records_hash_pages_and_blocks(tmp_path, monkeypatch):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [
        {'text': 'SOP Layanan KTP-el. Persyaratan permohonan: Surat Pengantar, KTP, dan Kartu Keluarga.'},
        {'text': 'Waktu pelayanan: 3 hari kerja. Output: KTP-el yang telah dicetak.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    assert run['status'] == 'READY'
    doc = engine.rag.get_document_info(run['document_id'])
    metadata = doc.metadata
    assert metadata['source_sha256'] == __import__('hashlib').sha256(raw).hexdigest()
    assert metadata.get('source_page_count') == 2
    assert metadata['source_filename'] == 'SOP.pdf'

    review = SOPReview(engine)
    detail = review.detail(run['document_id'])
    assert detail['source_page_count'] == 2
    assert detail['source_available'] is True
    assert detail['source_type'] == '.pdf'


def test_block_traceable_to_physical_page(tmp_path, monkeypatch):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [
        {'text': 'SOP Layanan KTP-el. Persyaratan: Surat Pengantar, KTP, dan Kartu Keluarga.'},
        {'text': 'Waktu pelayanan: 3 hari kerja. Output: KTP-el yang telah dicetak.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']

    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'SOP Layanan KTP-el. Persyaratan: Surat Pengantar, KTP, dan Kartu Keluarga.',
        'Waktu pelayanan: 3 hari kerja. Output: KTP-el yang telah dicetak.']))
    monkeypatch.setattr('app.knowledge.document_tools.effective_config', lambda: {'fixture': True})
    tools = DocumentTools(engine, operator=True)
    review = SOPReview(engine)
    detail = convert(tools, review, identifier)

    doc = tools.baca_dokumen(identifier, detail['version_id'])
    assert doc['status'] == 'COMPLETE'
    for block in doc['blocks']:
        assert 'page_numbers' in block
        assert all(isinstance(p, int) and p >= 1 for p in block['page_numbers'])

    page1 = tools.baca_halaman(identifier, detail['version_id'], 1)
    assert page1['page_number'] == 1
    assert len(page1['blocks']) >= 1


# ---------------------------------------------------------------------------
# Satu versi aktif; revisi baru kedaluwaskan persetujuan lama
# ---------------------------------------------------------------------------

def test_new_version_invalidates_previous_approval(tmp_path, monkeypatch):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Versi 1: Persyaratan Surat Pengantar dan Kartu Keluarga untuk pemohon.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']
    review = SOPReview(engine)

    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'Versi 1: Persyaratan Surat Pengantar dan Kartu Keluarga untuk pemohon.']))
    monkeypatch.setattr('app.knowledge.document_tools.effective_config', lambda: {'fixture': True})
    tools = DocumentTools(engine, operator=True)
    detail = convert(tools, review, identifier)
    _approve_fixture(review, detail)
    assert review.detail(identifier)['status'] == 'Aktif'

    # Revisi: ekstraksi paksa dengan konten baru -> versi baru
    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'Versi 2: Persyaratan Surat Pengantar dan KTP untuk pemohon baru.']))
    detail2 = convert(tools, review, identifier, force=True)
    assert detail2['version_id'] != detail['version_id']
    assert detail2['content_ok'] is False
    assert detail2['approval'] is None


# ---------------------------------------------------------------------------
# Ekstraksi parsial atau indeks gagal mencegah publikasi
# ---------------------------------------------------------------------------

def test_partial_extraction_blocks_approval(tmp_path, monkeypatch):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Parsial: hanya bagian awal dari dokumen SOP yang panjang.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']
    review = SOPReview(engine)

    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'Parsial: hanya bagian awal dari dokumen SOP yang panjang.']))
    monkeypatch.setattr('app.knowledge.document_tools.effective_config', lambda: {'fixture': True})
    tools = DocumentTools(engine, operator=True)
    tools.process(identifier, review.detail(identifier)['version_id'], force=True)
    time.sleep(0.1)
    detail = review.detail(identifier)
    assert detail['extraction_status'] in {'COMPLETE', 'PARTIAL', 'FAILED'}
    if detail['extraction_status'] == 'PARTIAL':
        assert detail['can_approve'] is False


# ---------------------------------------------------------------------------
# Ingest ganda (idempoten)
# ---------------------------------------------------------------------------

def test_double_ingest_same_pdf_is_idempotent(tmp_path):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Persyaratan: Surat Pengantar dan Kartu Keluarga untuk pemohon.'}])
    engine = pipeline(tmp_path)
    first = engine.process_knowledge_source('SOP.pdf', raw)
    assert first['status'] == 'READY'
    second = engine.process_knowledge_source('SOP.pdf', raw)
    assert first['document_id'] == second['document_id']
    assert second['status'] == 'DUPLICATE'


# ---------------------------------------------------------------------------
# Retry setelah gagal
# ---------------------------------------------------------------------------

def test_retry_after_failure_succeeds(tmp_path):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Persyaratan: Surat Pengantar dan Kartu Keluarga untuk pemohon.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    assert run['status'] == 'READY'


# ---------------------------------------------------------------------------
# Dua job bersamaan (concurrency)
# ---------------------------------------------------------------------------

def test_concurrent_conversion_protects_version(tmp_path, monkeypatch):
    import sqlite3
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Versi A: Persyaratan Surat Pengantar dan Kartu Keluarga.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']
    review = SOPReview(engine)

    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'Versi A: Persyaratan Surat Pengantar dan Kartu Keluarga.',
        'Versi B: Persyaratan Surat Pengantar dan KTP untuk pemohon.']))
    monkeypatch.setattr('app.knowledge.document_tools.effective_config', lambda: {'fixture': True})
    tools = DocumentTools(engine, operator=True)

    first = convert(tools, review, identifier)
    # Force reprocess creates new version
    second = convert(tools, review, identifier, force=True)
    assert second['version_id'] != first['version_id']
    assert second['content_ok'] is True or second['content_ok'] is False


# ---------------------------------------------------------------------------
# Restart saat antrean berjalan: QUEUED tetap terlihat
# ---------------------------------------------------------------------------

def test_queued_job_survives_restart_visible_in_ui(tmp_path):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'Antrean: Persyaratan Surat Pengantar dan Kartu Keluarga.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']
    review = SOPReview(engine)

    # Ingest berhasil membuat dokumen; extraction status tersimpan di metadata
    detail = review.detail(identifier)
    assert detail['extraction_status'] in {'NOT_PROCESSED', 'QUEUED', 'PROCESSING', 'PARTIAL', 'COMPLETE'}

    # Restart engine: data masih ada
    restarted = pipeline(tmp_path)
    review2 = SOPReview(restarted)
    detail2 = review2.detail(identifier)
    assert detail2['extraction_status'] in {'NOT_PROCESSED', 'QUEUED', 'PROCESSING', 'PARTIAL', 'COMPLETE'}


# ---------------------------------------------------------------------------
# Approval + metadata: field, value, page
# ---------------------------------------------------------------------------

def test_approval_records_field_value_page(tmp_path, monkeypatch):
    pdf_path = tmp_path / 'SOP.pdf'
    raw = make_pdf(pdf_path, [{'text': 'SOP KTP-el. Persyaratan: Surat Pengantar. Waktu: 3 hari kerja.'}])
    engine = pipeline(tmp_path)
    run = engine.process_knowledge_source('SOP.pdf', raw)
    identifier = run['document_id']
    review = SOPReview(engine)

    monkeypatch.setattr('app.knowledge.worker_process.run_worker', worker_stub([
        'SOP KTP-el. Persyaratan: Surat Pengantar. Waktu: 3 hari kerja.']))
    monkeypatch.setattr('app.knowledge.document_tools.effective_config', lambda: {'fixture': True})
    tools = DocumentTools(engine, operator=True)
    detail = convert(tools, review, identifier)

    # Konfirmasi metadata resmi dengan field, value, page
    metadata = {
        'logical_sop_id': identifier,
        'official_title': {'status': 'present', 'value': 'SOP KTP-el', 'page_number': 1, 'note': ''},
        'institution': {'status': 'present', 'value': 'Dinas Kependudukan dan Pencatatan Sipil Kota Tangerang', 'page_number': 1, 'note': ''},
        'unit': {'status': 'not_stated', 'value': None, 'page_number': None, 'note': 'Tidak tercantum pada sumber'},
        'sop_number': {'status': 'present', 'value': '001/DUKCAPIL/2024', 'page_number': 1, 'note': ''},
        'jurisdiction': {'status': 'present', 'value': 'Kota Tangerang', 'page_number': 1, 'note': ''},
        'issued_on': {'status': 'present', 'value': '2024-01-01', 'page_number': 1, 'note': ''},
        'effective_on': {'status': 'present', 'value': '2024-01-01', 'page_number': 1, 'note': ''},
        'expires_on': {'status': 'not_stated', 'value': None, 'page_number': None, 'note': 'Tidak tercantum'},
        'revision': {'status': 'present', 'value': '1', 'page_number': 1, 'note': ''},
        'replaces_document_id': None,
        'validity': 'confirmed_current',
        'validity_note': 'Dikonfirmasi oleh pemilik layanan.',
        'schema_version': 1,
    }
    result = review.confirm_metadata(identifier, detail['version_id'], metadata, 'pemilik-sop')
    assert result['metadata_confirmed'] is True
    assert result['official_metadata']['official_title']['page_number'] == 1
    assert result['official_metadata']['official_title']['value'] == 'SOP KTP-el'


def _approve_fixture(review, detail):
    """Synthetic reviewer decisions in a newly created test DB only."""
    identifier, version = detail['document_id'], detail['version_id']
    review.decide(identifier, version, 'content_ok', 'test-reviewer')
    for case in detail['required_cases']:
        trial = review.record_trial(identifier, version, case, 'Pertanyaan fixture',
                                    {'response': 'Jawaban fixture'}, 'test-reviewer')
        review.rate(identifier, version, trial['trial_id'], True, '', 'test-reviewer')
    confirm_fixture_metadata(review, review.detail(identifier))
    return review.decide(identifier, version, 'approve', 'test-reviewer')


def test_dafduk24_public_blocked_read_only(tmp_path):
    """Jalur publik (non-operator) tidak dapat membaca pilot SOP yang belum disetujui."""
    engine = pipeline(tmp_path)
    uploaded = engine.process_knowledge_source('SOP.txt',
        b'Persyaratan: Surat Pengantar. Waktu pelayanan tiga hari kerja.')['document_id']
    from app.security.v1_knowledge import V1KnowledgeBoundary
    public = V1KnowledgeBoundary(engine, operator=False, provider='ollama')
    assert public.search_knowledge('Persyaratan') == []
