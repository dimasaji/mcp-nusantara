"""Resolver layanan: pemilihan mode deterministik/model setelah retrieval
dan policy. Menggunakan ID stabil, nama resmi, alias data, kanal, dan
varian. Cocokkan KTP/KK/KIA, WNI/WNA, kode parsial, perbandingan, dan
perpindahan topik. Pada kandidat mirip, ajukan satu pertanyaan klarifikasi
spesifik.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.service.catalog import ServiceCatalog, ServiceEntry


@dataclass
class ResolutionResult:
    """Hasil resolusi layanan."""
    service: ServiceEntry | None
    service_id: str | None
    match_type: str  # 'exact', 'alias', 'lexical', 'fuzzy', 'none'
    confidence: float
    clarification: str | None = None
    candidates: list[ServiceEntry] | None = None
    topic_hint: str = ''


# Layanan umum dengan alias alias data (KTP-el, KK, KIA, dll.)
_COMMON_ALIASES = {
    'ktp-el': ['ktp', 'ktpel', 'ktp elektronik', 'kartu tanda penduduk elektronik'],
    'kk': ['kartu keluarga', 'kk', 'keluarga'],
    'kia': ['kartu identitas anak', 'kia'],
    'piAK-03': ['permohonan data informasi administrasi kependudukan', 'data pribadi', 'piAK 03'],
    'dafduk-01': ['dafduk 01', 'pendaftaran'],
    'dafduk-23': ['dafduk 23'],
    'dafduk-24': ['dafduk 24', 'permohonan data informasi administrasi kependudukan (untuk individu)'],
}

# Kondisi WNI/WNA
_WNI_WNA_TERMS = {
    'wni': ['warga negara indonesia', 'wni'],
    'wna': ['warga negara asing', 'wna'],
}

# Kode parsial layanan (3-4 huruf awal dari nama)
_PARTIAL_CODES = {
    'ktp': 'ktp-el',
    'kk': 'kk',
    'kia': 'kia',
    'pi': 'piAK-03',
    'da': 'dafduk-01',
    'df23': 'dafduk-23',
    'df24': 'dafduk-24',
}

# Kata-kata topik untuk deteksi perpindahan topik
_TOPIC_TERMS = {
    'ktp-el': ['ktp', 'identitas', 'kartu penduduk'],
    'kk': ['kk', 'keluarga', 'kartu keluarga'],
    'kia': ['kia', 'anak', 'identitas anak'],
    'piAK-03': ['data pribadi', 'informasi administrasi', 'kependudukan', 'piak'],
    'dafduk-01': ['pendaftaran', 'dafduk'],
    'dafduk-23': ['dafduk 23'],
    'dafduk-24': ['dafduk 24', 'informasi administrasi kependudukan'],
}


class ServiceResolver:
    """Resolusi layanan dari masukan pengguna ke entri katalog."""

    def __init__(self, catalog: ServiceCatalog) -> None:
        self.catalog = catalog

    def resolve(
        self,
        user_input: str,
        *,
        previous_service_id: str | None = None,
        previous_topic: str = '',
    ) -> ResolutionResult:
        """Resolusi layanan dari teks pengguna.

        Urutan:
        1. Lookup eksak (ID stabil / nama resmi / alias)
        2. Lookup lexical (kata kunci topik): 1 kandidat -> kembali;
           >1 kandidat -> klarifikasi; 0 -> lanjut
        3. Lookup kode parsial (fallback)
        4. Deteksi perpindahan topik berdasarkan previous_service_id
        """
        q = user_input.strip()
        q_low = q.casefold()

        # 1. Lookup eksak: ID stabil atau nama resmi yang cocok persis
        entry = self.catalog.resolve_name(q_low)
        if entry is not None:
            return ResolutionResult(
                service=entry,
                service_id=entry.service_id,
                match_type='exact',
                confidence=1.0,
                topic_hint=self._topic_hint(entry.service_id),
            )
        # Jika alias ambigu (banyak kandidat), ajukan klarifikasi.
        ambiguous = self.catalog.resolve_ambiguous_aliases(q_low)
        if ambiguous is not None:
            return ResolutionResult(
                service=None,
                service_id=None,
                match_type='ambiguous',
                confidence=0.0,
                clarification=self._build_clarification(ambiguous),
                candidates=ambiguous,
            )
        # Coba deteksi alias ambigu sebagai substring dalam input
        # (mis. "mau bikin ktp baru" mengandung "ktp baru" yang ambigu)
        ambiguous_in_text = self.catalog.find_ambiguous_alias_in_text(q_low)
        if ambiguous_in_text is not None:
            return ResolutionResult(
                service=None,
                service_id=None,
                match_type='ambiguous',
                confidence=0.0,
                clarification=self._build_clarification(ambiguous_in_text),
                candidates=ambiguous_in_text,
            )
        # Coba sebagai service_id
        entry = self.catalog.resolve_id(q_low)
        if entry is not None:
            return ResolutionResult(
                service=entry,
                service_id=entry.service_id,
                match_type='exact',
                confidence=1.0,
                topic_hint=self._topic_hint(entry.service_id),
            )

        # 2. Lookup lexical: kata kunci topik. Jika satu kandidat, kembalikan.
        #    Jika banyak, ajukan klarifikasi (jangan lanjutkan ke kode parsial).
        lexical = self._lexical_match(q_low)
        if len(lexical) == 1:
            svc = lexical[0]
            return ResolutionResult(
                service=svc,
                service_id=svc.service_id,
                match_type='lexical',
                confidence=0.9,
                topic_hint=self._topic_hint(svc.service_id),
            )
        if len(lexical) > 1:
            return ResolutionResult(
                service=None,
                service_id=None,
                match_type='ambiguous',
                confidence=0.0,
                clarification=self._build_clarification(lexical),
                candidates=lexical,
            )

        # 3. Lookup kode parsial (fallback saat tidak ada kata kunci topik)
        partial = self._partial_code_match(q_low)
        if partial is not None:
            return ResolutionResult(
                service=partial,
                service_id=partial.service_id,
                match_type='partial',
                confidence=0.75,
                topic_hint=self._topic_hint(partial.service_id),
            )

        # 5. Deteksi perpindahan topik
        if previous_service_id:
            prev = self.catalog.resolve_id(previous_service_id)
            if prev and self._is_topic_shift(q_low, prev.service_id):
                # Topik berubah, reset scope
                return ResolutionResult(
                    service=None,
                    service_id=None,
                    match_type='none',
                    confidence=0.0,
                    topic_hint='',
                )
            # Pertahankan konteks follow-up terikat ke sesi dan versi
            return ResolutionResult(
                service=prev,
                service_id=previous_service_id,
                match_type='followup',
                confidence=0.6,
                topic_hint=previous_topic or self._topic_hint(previous_service_id),
            )

        return ResolutionResult(
            service=None,
            service_id=None,
            match_type='none',
            confidence=0.0,
            topic_hint='',
        )

    def _exact_match(self, q_low: str) -> ServiceEntry | None:
        # Coba langsung sebagai nama resmi atau alias
        entry = self.catalog.resolve_name(q_low)
        if entry is not None:
            return entry
        # Jika alias ambigu (banyak kandidat), jangan diam-diam pilih salah satu.
        ambiguous = self.catalog.resolve_ambiguous_aliases(q_low)
        if ambiguous is not None:
            return None  # Akan ditangani sebagai ambiguous di pemanggil
        # Coba sebagai service_id
        entry = self.catalog.resolve_id(q_low)
        if entry is not None:
            return entry
        return None

    def _lexical_match(self, q_low: str) -> list[ServiceEntry]:
        found: list[ServiceEntry] = []
        seen: set[str] = set()
        for svc in self.catalog.list_services():
            keys = {svc.official_name.casefold()}
            keys.update(a.casefold() for a in svc.aliases)
            keys.update(v.casefold() for v in svc.variants)
            # Topik terms
            topic = _TOPIC_TERMS.get(svc.service_id.replace('svc-', ''), set())
            if isinstance(topic, str):
                topic = {topic}
            keys.update(t for t in topic if t)
            for key in keys:
                if key and key in q_low:
                    if svc.service_id not in seen:
                        seen.add(svc.service_id)
                        found.append(svc)
                    break
        return found

    def _partial_code_match(self, q_low: str) -> ServiceEntry | None:
        for code, name in _PARTIAL_CODES.items():
            if code in q_low:
                entry = self.catalog.resolve_name(name)
                if entry is not None:
                    return entry
        return None

    def _is_topic_shift(self, q_low: str, previous_service_id: str) -> bool:
        """Deteksi apakah masukan adalah topik baru (bukan follow-up)."""
        topic_terms = _TOPIC_TERMS.get(previous_service_id.replace('svc-', ''), set())
        if isinstance(topic_terms, str):
            topic_terms = {topic_terms}
        # Jika ada istilah topik lain yang cocok, kemungkinan perpindahan
        for svc in self.catalog.list_services():
            if svc.service_id == previous_service_id:
                continue
            terms = _TOPIC_TERMS.get(svc.service_id.replace('svc-', ''), set())
            if isinstance(terms, str):
                terms = {terms}
            for t in terms:
                if t and t in q_low:
                    return True
        return False

    def _build_clarification(self, candidates: list[ServiceEntry]) -> str:
        names = [c.official_name for c in candidates[:5]]
        if len(names) == 1:
            return f'Anda maksud layanan {names[0]}?'
        joined = ', '.join(names[:-1]) + f' atau {names[-1]}'
        return f'Layanan apa yang Anda maksud: {joined}?'

    def _topic_hint(self, service_id: str) -> str:
        entry = self.catalog.resolve_id(service_id)
        if entry is None:
            return ''
        return entry.official_name


def resolve_service(
    user_input: str,
    catalog: ServiceCatalog,
    *,
    previous_service_id: str | None = None,
    previous_topic: str = '',
) -> ResolutionResult:
    resolver = ServiceResolver(catalog)
    return resolver.resolve(
        user_input,
        previous_service_id=previous_service_id,
        previous_topic=previous_topic,
    )
