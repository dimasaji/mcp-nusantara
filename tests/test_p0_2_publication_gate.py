"""P0.2: gerbang publik tunggal — claim -> blok -> halaman fisik -> hash/versi aktif
+ approval per versi + audience, sebelum respons pertama / sebelum persist / replay.

Tes ini memanggil V1KnowledgeBoundary.validate_response langsung dengan SOPReview
di-mock, sehingga terisolasi dari indeks PDF dan Ollama. Setiap kasus kritis
harus menghasilkan HTTP 409 (fail closed), sehingga nol false grounded terbit.
"""
from unittest import mock

import pytest
from fastapi import HTTPException

from app.security.v1_knowledge import V1KnowledgeBoundary


class _FakeDoc:
    def __init__(self, document_id, title='SOP Uji', source='s.pdf',
                 metadata=None):
        self.document_id = document_id
        self.title = title
        self.source = source
        self.metadata = metadata or {}


class _FakeEngine:
    def __init__(self, docs):
        self._docs = {d.document_id: d for d in docs}

    class _Rag:
        def __init__(self, docs):
            self._docs = docs

        def get_document_info(self, document_id):
            return self._docs.get(document_id)

    @property
    def rag(self):
        return self._Rag(self._docs)


class _FakeReview:
    def __init__(self, pilots):
        self.pilots = pilots  # document_id -> detail dict

    def is_pilot(self, document_id):
        return document_id in self.pilots

    def detail(self, document_id):
        return self.pilots[document_id]


def _make_boundary(versions, docs, pilots, operator=True, provider='ollama',
                   review_trial=False, sop_version=None):
    engine = _FakeEngine(docs)
    b = V1KnowledgeBoundary(
        engine, operator=operator, provider=provider,
        sop_version=sop_version, review_trial=review_trial)
    b._versions = versions or {}
    return b


def run_validate(b, answer, pilots):
    """Jalankan validate_response dengan SOPReview di-mock (aktif selama panggil)."""
    review = _FakeReview(pilots)
    with mock.patch('app.knowledge.sop_review.SOPReview', return_value=review):
        return b.validate_response(answer)


def test_valid_approved_pilot_passes():
    docs = [_FakeDoc('doc-1', metadata={'source_pages': [{'page': 1, 'start': 0}]})]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({'doc-1': 'v' * 64}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    run_validate(b, answer, pilots)  # tidak raises


def test_wrong_version_hash_rejected():
    """Hash/versi berbeda -> klaim tidak diterbitkan (false grounded = 0)."""
    docs = [_FakeDoc('doc-1')]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({'doc-1': 'w' * 64}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_wrong_page_rejected():
    """Berhalaman salah -> halaman yang tidak ada dalam sumber fisik ditolak."""
    docs = [_FakeDoc('doc-1', metadata={'source_pages': [{'page': 1, 'start': 0}]})]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({'doc-1': 'v' * 64}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [99]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_revoked_source_rejected():
    """Sumber dicabut (status bukan Aktif) -> ditolak."""
    docs = [_FakeDoc('doc-1')]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Dicabut',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({'doc-1': 'v' * 64}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_empty_version_map_rejected():
    """Peta versi kosong -> answer dengan evidence tidak diterbitkan."""
    docs = [_FakeDoc('doc-1')]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_document_absent_from_index_rejected():
    """Dokumen yang tidak terikat versi / absen indeks -> tidak menjadi bukti."""
    docs = []
    pilots = {}
    b = _make_boundary({'doc-1': 'v' * 64}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_evidence_without_versions_rejected():
    """Citation yang tidak ada di binding versi -> 409."""
    docs = [_FakeDoc('doc-1')]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({}, docs, pilots)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_answer_without_evidence_passes():
    """Jawaban tanpa evidence tidak melalui pengecekan bukti (abstain aman)."""
    docs = [_FakeDoc('doc-1')]
    pilots = {}
    b = _make_boundary({}, docs, pilots)
    run_validate(b, {'response': 'Informasi belum tersedia.', 'evidence': []}, pilots)


def test_trial_version_mismatch_rejected():
    """Percobaan dengan sop_version yang tidak cocok detail -> 409."""
    docs = [_FakeDoc('doc-1')]
    pilots = {'doc-1': {'version_id': 'v' * 64, 'status': 'Aktif',
                        'pages': [{'page': 1, 'start': 0}]}}
    b = _make_boundary({'doc-1': 'w' * 64}, docs, pilots,
                       review_trial=True, sop_version='z' * 64)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409


def test_non_operator_with_citation_rejected():
    """Audience publik dengan citation -> CHAT_SOURCE_ACCESS_CHANGED."""
    docs = [_FakeDoc('doc-1')]
    pilots = {}
    b = _make_boundary({}, docs, pilots, operator=False)
    answer = {'response': 'Jawaban.', 'evidence': [
        {'document_id': 'doc-1', 'pages': [1]}]}
    with pytest.raises(HTTPException) as exc:
        run_validate(b, answer, pilots)
    assert exc.value.status_code == 409
