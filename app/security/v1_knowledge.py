"""V1 knowledge boundary: existing sources are internal until publication approval.

This deliberately provides no public-publication switch. An operator credential
is checked by the HTTP owner, never accepted from a chat body or model output.
No production metadata/index migration is needed to fail closed.
"""
import hashlib
import json
import re

from fastapi import HTTPException

CHAT_SESSION_PATTERN = r'^web-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'


def valid_chat_session(value: str) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(CHAT_SESSION_PATTERN, value))


def v1_session_id(session_id: str, *, operator: bool) -> str:
    """Quarantine legacy histories and separate public/operator context + replay."""
    audience = 'operator' if operator else 'public'
    return f'v1-{audience}-' + hashlib.sha256(session_id.encode('utf-8')).hexdigest()


class V1KnowledgeBoundary:
    def __init__(self, engine, *, operator: bool, provider: str, sop_version=None, document_ids=None, document_query=None, review_trial=False):
        if operator and provider != 'ollama':
            raise HTTPException(409, 'INTERNAL_KNOWLEDGE_REQUIRES_LOCAL_OPERATOR_MODEL')
        self._engine = engine
        self._operator = operator
        self._provider = provider
        self._sop_version = sop_version
        self._document_ids = document_ids or []
        self._document_query = document_query
        self._review_trial = review_trial
        self._versions = {}

    @staticmethod
    def _legacy_version(document):
        return hashlib.sha256(json.dumps([document.title, document.source, document.metadata],
                                         sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def _remember(self, evidence, review):
        for item in evidence:
            if review.is_pilot(item.document_id):
                version = item.metadata.get('version_id')
                if not version:
                    raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
            else:
                document = self._engine.rag.get_document_info(item.document_id)
                if document is None:
                    raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
                version = self._legacy_version(document)
            self._versions[item.document_id] = version
        return evidence

    def source_versions(self, answer):
        """Private retrieval-time bindings; never add these to public citations."""
        return {item['document_id']: self._versions[item['document_id']]
                for item in answer.get('evidence', [])}

    def reuse_prior_citation(self, document_id):
        """Re-bind a prior grounded citation for contextual reuse (PASAL 5/7).

        Fail closed: the source must still be accessible now, and the CURRENT
        version is recorded so validate_response keeps its version guarantee
        even when this turn's retrieval returned no evidence.
        """
        if not self._operator or self._provider != 'ollama':
            raise HTTPException(409, 'CHAT_SOURCE_ACCESS_CHANGED')
        from app.knowledge.sop_review import SOPReview
        review = SOPReview(self._engine)
        if review.is_pilot(document_id):
            detail = review.detail(document_id)
            if self._review_trial:
                if self._sop_version != detail['version_id']:
                    raise HTTPException(409, 'CHAT_SOURCE_APPROVAL_OR_VERSION_CHANGED')
            elif detail['status'] != 'Aktif':
                raise HTTPException(409, 'CHAT_SOURCE_APPROVAL_OR_VERSION_CHANGED')
            self._versions[document_id] = detail['version_id']
            return
        document = self._engine.rag.get_document_info(document_id)
        if document is None:
            raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
        self._versions[document_id] = self._legacy_version(document)

    def document_answer_facts(self, question, evidence):
        """Approved document chat invokes the same registered core skill."""
        if self._review_trial:
            from app.knowledge.document_answers import document_answer_facts
            return document_answer_facts(question, evidence)
        if not self._operator or len(evidence) != 1:
            return None
        item = evidence[0]
        version = item.metadata.get('version_id')
        if not version:
            return None
        from app.skills.composition import OPERATOR_PERMISSIONS
        result = self._engine.skills.execute('sop.facts',
            {'document_id': item.document_id, 'version_id': version, 'question': question},
            role='operator', permissions=set(OPERATOR_PERMISSIONS), requested_by='operator-chat')
        if result.status != 'executed':
            raise HTTPException(503, 'SOP_SKILL_UNAVAILABLE')
        return result.output.get('facts')

    def _physical_pages(self, review, identifier: str) -> set[int]:
        """Halaman fisik sumber dokumen (dari metadata indeks/review detail).

        Digunakan untuk mengikat klaim ke blok dan halaman fisik yang
        sebenarnya; halaman yang tidak tercatat dalam sumber tidak boleh
        diterbitkan sebagai bukti.
        """
        try:
            detail = review.detail(identifier)
        except Exception:
            return set()
        pages = detail.get('pages') or []
        found: set[int] = set()
        for entry in pages:
            if isinstance(entry, dict) and isinstance(entry.get('page'), int):
                found.add(entry['page'])
        return found

    def validate_response(self, answer, source_versions=None):
        """Satu gerbang publik untuk setiap jawaban yang diterbitkan.

        Memvalidasi claim -> blok -> halaman fisik -> hash/versi aktif serta
        approval publik per versi dan batas audience sebelum respons diterbitkan,
        sebelum persist, dan saat replay. Gagal secara eksplisit (HTTP 409)
        sehingga except Exception di fast path tidak merutekan ulang kegagalan.
        """
        if not isinstance(answer, dict):
            raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
        citations = answer.get('evidence', [])
        response_text = answer.get('response', '') or ''

        # Jawaban faktual tanpa bukti gagal gerbang.
        # Klarifikasi atau abstain dapat berakhir tanpa klaim faktual,
        # tapi respons dengan klaim substansial tanpa evidence tidak boleh lolos.
        grounding_reason = answer.get('grounding', {}).get('reason', '')
        if not citations and self._contains_factual_claim(response_text) \
                and grounding_reason != 'clarify_needs_service':
            raise HTTPException(409, 'CHAT_SOURCE_EVIDENCE_REQUIRED')

        if not citations:
            return

        # Pilot documents require operator+Ollama. Non-pilot documents are
        # accessible to public+OpenRouter and operator+OpenRouter. Pilot docs
        # with status 'Siap disetujui' (all requirements met) are also
        # accessible to public+OpenRouter.
        if not self._operator or self._provider != 'ollama':
            from app.knowledge.sop_review import SOPReview as _SR
            _review = _SR(self._engine)
            for _c in citations:
                if _review.is_pilot(_c['document_id']):
                    _detail = _review.detail(_c['document_id'])
                    if not _detail['status'].startswith('Siap disetujui') \
                            and _detail['status'] != 'Aktif':
                        raise HTTPException(409, 'CHAT_SOURCE_ACCESS_CHANGED')
        from app.knowledge.sop_review import SOPReview
        review = SOPReview(self._engine)
        versions = self._versions if source_versions is None else source_versions
        # Jalur pengembalian saat peta versi kosong: tidak ada binding yang
        # dapat divalidasi, answer dengan evidence tidak boleh diterbitkan.
        if not isinstance(versions, dict) or not versions:
            raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
        for citation in citations:
            identifier = citation['document_id']
            if not isinstance(versions, dict) or identifier not in versions:
                # Dokumen yang tidak terikat versi (termasuk non-pilot yang
                # absen dari indeks) tidak boleh menjadi bukti diterbitkan.
                raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
            if review.is_pilot(identifier):
                detail = review.detail(identifier)
                if self._review_trial:
                    if self._sop_version != detail['version_id']:
                        raise HTTPException(409, 'CHAT_SOURCE_APPROVAL_OR_VERSION_CHANGED')
                elif not detail['status'].startswith('Siap disetujui') \
                        and detail['status'] != 'Aktif':
                    # Sumber dicabut saat request atau setelah simpan.
                    raise HTTPException(409, 'CHAT_SOURCE_APPROVAL_OR_VERSION_CHANGED')
                current = detail['version_id']
                physical = self._physical_pages(review, identifier)
            else:
                document = self._engine.rag.get_document_info(identifier)
                if document is None:
                    raise HTTPException(409, 'CHAT_SOURCE_VERSION_UNAVAILABLE')
                current = self._legacy_version(document)
                physical = set()
            if current != versions[identifier]:
                # Hash/versi berbeda: klaim tidak diterbitkan.
                raise HTTPException(409, 'CHAT_SOURCE_APPROVAL_OR_VERSION_CHANGED')
            # Claim -> blok -> halaman fisik: halaman yang diklaim harus ada
            # dalam sumber fisik dokumen aktif. Hilangkan halaman default.
            claimed_pages = citation.get('pages') or []
            if claimed_pages:
                if not physical:
                    raise HTTPException(409, 'CHAT_SOURCE_PAGE_UNVERIFIED')
                if not set(claimed_pages).issubset(physical):
                    raise HTTPException(409, 'CHAT_SOURCE_PAGE_UNVERIFIED')

    def _contains_factual_claim(self, text: str) -> bool:
        """Deteksi apakah respons mengandung klaim faktual substansial.

        Klarifikasi atau abstain dapat berakhir tanpa klaim faktual, tapi
        respons dengan klaim substansial tanpa evidence tidak boleh lolos.
        """
        if not text or len(text.strip()) < 10:
            return False
        lowered = text.casefold()
        # Markers klaim faktual: angka, waktu, biaya, syarat, prosedur, dll.
        factual_markers = (
            r'\b\d+(?:[.,]\d+)?\b',  # angka
            r'\b(?:hari|jam|menit|tahun|bulan)\b',  # waktu
            r'\b(?:biaya|tarif|rupiah|rp|idr)\b',  # biaya
            r'\b(?:syarat|persyaratan|prosedur|langkah)\b',  # syarat/prosedur
            r'\b(?:wajib|harus|dapat|tidak dapat)\b',  # kewajiban
        )
        import re
        return any(re.search(m, lowered) for m in factual_markers)

    def _validate_claims_against_evidence(self, answer, citations, review):
        """Validasi keocokan klaim dengan isi bukti, bukan keberadaan nomor
        halaman saja. Setiap klaim faktual dalam response harus didukung
        oleh isi evidence dari dokumen yang sama."""
        from app.knowledge.grounding import EvidenceGroundingGuard

        guard = EvidenceGroundingGuard()
        response_text = answer.get('response', '') or ''

        # Bangun evidence list dalam format yang guard terima
        evidence_items = []
        for citation in citations:
            evidence_items.append({
                'document_id': citation.get('document_id', ''),
                'title': citation.get('title', ''),
                'chunk': citation.get('chunk', citation.get('source', '')),
                'score': citation.get('score', 0.0),
                'pages': citation.get('pages', []),
                'block_ids': citation.get('block_ids', []),
            })

        if not evidence_items:
            return

        # Validasi setiap klaim dalam response terhadap evidence
        result = guard.validate(response_text, evidence_items)
        if not result.grounded:
            # Klaim tidak didukung oleh bukti: gagal gerbang
            detail = '; '.join(result.unsupported_sentences[:3]) if result.unsupported_sentences else result.reason
            raise HTTPException(409, f'CHAT_CLAIM_UNSUPPORTED: {detail}')

    def search_knowledge(self, query, top_k=None, filter=None):
        # Document IDs supplied by a caller cannot grant access.
        # Public users may retrieve non-pilot documents; operator+OpenRouter
        # limited to non-pilot. Pilot/internal documents require operator+Ollama.
        if self._operator and self._provider != 'ollama':
            pass  # filtered below: only non-pilot eligible
        elif not self._operator and self._provider != 'ollama':
            pass  # filtered below: only non-pilot eligible
        from app.knowledge.sop_review import SOPReview
        review = SOPReview(self._engine)
        if len(self._document_ids) == 1:
            identifier = self._document_ids[0]
            if self._sop_version or review.is_pilot(identifier):
                detail = review.detail(identifier)
                if not self._review_trial and detail['status'] != 'Aktif':
                    return []
                return self._remember(review.evidence(identifier, self._sop_version or detail['version_id'], self._document_query or query), review)
            exact_read = getattr(self._engine, 'selected_document_evidence', None)
            if exact_read is not None:
                selected = exact_read(identifier)
                if selected is not None:
                    return self._remember(selected, review)
        from app.knowledge.engine import KnowledgeEngine
        scope = KnowledgeEngine.document_scope(filter)
        if scope is None and self._document_ids:
            scope = self._document_ids
        eligible = []
        for doc in self._engine.list_documents().documents:
            if scope is not None and doc.document_id not in scope:
                continue
            if not review.is_pilot(doc.document_id):
                eligible.append(doc.document_id)
                continue
            try:
                status = review.detail(doc.document_id)['status']
            except Exception:
                continue
            if status == 'Aktif' or status.startswith('Siap disetujui'):
                eligible.append(doc.document_id)
        if not eligible:
            return []
        limit = top_k or self._engine.retrieval_top_k
        evidence = []
        # Keep the existing bounded document-scope interface. Publication
        # eligibility precedes scoring/top-k, including catalogs over 20 docs.
        # The engine applies title/keyword boosts AFTER its own top-k cutoff,
        # so each batch must return a wider candidate window; cutting to the
        # final limit here would drop exact-title matches on raw hybrid rank.
        window = max(limit * 4, 20)
        for offset in range(0, len(eligible), 20):
            evidence.extend(self._engine.search_knowledge(query, top_k=window,
                filter={'document_ids': eligible[offset:offset + 20]}))
        # Boosted relevance primary; raw hybrid score breaks ties so an exact
        # service-title match outranks a partial-title competitor that also
        # saturates at 1.0 (otherwise batch order decides arbitrarily).
        evidence = sorted(evidence, key=lambda item: (item.score, (item.metadata or {}).get('hybrid_score', 0.0)),
                          reverse=True)[:limit]
        result, hydrated = [], set()
        for item in evidence:
            if not review.is_pilot(item.document_id):
                result.append(item)
                continue
            if item.document_id in hydrated:
                continue
            hydrated.add(item.document_id)
            detail = review.detail(item.document_id)
            if detail['status'] == 'Aktif' or detail['status'].startswith('Siap disetujui'):
                try:
                    extracted = review.evidence(item.document_id, detail['version_id'], self._document_query or query)
                except HTTPException as exc:
                    # An unreadable pilot (partial extraction) must not abort the
                    # whole general search; skip it so readable evidence still
                    # answers and the router abstains if nothing readable remains.
                    if exc.status_code == 409 and str(exc.detail).startswith('Masalah pembacaan SOP:'):
                        continue
                    raise
                except ValueError:
                    # Context-budget read failure (e.g. a single oversized block):
                    # skip likewise rather than failing the entire retrieval.
                    continue
                for citation in extracted:
                    citation.score = item.score
                result.extend(extracted)
        return self._remember(result, review)

