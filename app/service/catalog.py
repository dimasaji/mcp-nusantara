"""Service catalog versi: alias dan fakta tersimpan di katalog versi,
tidak memerlukan deploy kode untuk mengubah data layanan.

Setiap layanan punya ID stabil (hash), nama resmi, alias data, kanal,
dan varian. Fakta (durasi, syarat, biaya, dll.) terikat pada versi
aktif. Revisi dapat diundo (rollback) atomik.
"""
from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def stable_id(value: str) -> str:
    """Hasilkan ID stabil (sha256) untuk identitas versi layanan."""
    return 'svc-' + hashlib.sha256(value.encode('utf-8')).hexdigest()[:32]


@dataclass
class ServiceFact:
    """Satu fakta layanan pada versi tertentu."""
    facet: str  # duration, requirements, cost, procedure, channel, who, legal
    value: str
    page: int | None = None
    source: str = ''
    condition: str | None = None  # mis. 'KTP-el siap cetak'
    valid_from: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
    valid_to: str | None = None


@dataclass
class ServiceVersion:
    """Versi layanan: fakta yang terkait pada titik waktu tertentu."""
    version_id: str
    facts: dict[str, ServiceFact] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
    active: bool = False


@dataclass
class ServiceEntry:
    """Layanan dengan ID stabil, nama resmi, alias, kanal, varian."""
    service_id: str
    official_name: str
    aliases: list[str] = field(default_factory=list)
    channels: list[str] = field(default_factory=list)
    variants: list[str] = field(default_factory=list)
    versions: dict[str, ServiceVersion] = field(default_factory=dict)
    active_version: str | None = None


class ServiceCatalog:
    """Katalog layanan versi. Aman untuk diakses dari multiple thread."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._services: dict[str, ServiceEntry] = {}
        self._alias_index: dict[str, str] = {}  # alias lowercase -> service_id

    # ------------------------------------------------------------------
    # Pendaftaran layanan
    # ------------------------------------------------------------------

    def register(
        self,
        official_name: str,
        aliases: list[str] | None = None,
        channels: list[str] | None = None,
        variants: list[str] | None = None,
        service_id: str | None = None,
    ) -> str:
        with self._lock:
            sid = service_id or stable_id(official_name)
            if sid in self._services:
                entry = self._services[sid]
                entry.official_name = official_name
                if aliases:
                    entry.aliases = aliases
                if channels:
                    entry.channels = channels
                if variants:
                    entry.variants = variants
            else:
                entry = ServiceEntry(
                    service_id=sid,
                    official_name=official_name,
                    aliases=aliases or [],
                    channels=channels or [],
                    variants=variants or [],
                )
                self._services[sid] = entry

            # Rebuild alias index
            self._rebuild_alias_index()
            return sid

    def _rebuild_alias_index(self) -> None:
        self._alias_index = {}
        self._ambiguous_aliases: set[str] = set()
        alias_to_services: dict[str, set[str]] = {}
        for sid, entry in self._services.items():
            keys = {entry.official_name.casefold()}
            keys.update(a.casefold() for a in entry.aliases)
            keys.update(v.casefold() for v in entry.variants)
            for k in keys:
                alias_to_services.setdefault(k, set()).add(sid)
        for k, sids in alias_to_services.items():
            if len(sids) > 1:
                self._ambiguous_aliases.add(k)
            else:
                self._alias_index[k] = next(iter(sids))

    # ------------------------------------------------------------------
    # Fakta dan versi
    # ------------------------------------------------------------------

    def upsert_fact(
        self,
        service_id: str,
        facet: str,
        value: str,
        *,
        version_id: str | None = None,
        page: int | None = None,
        source: str = '',
        condition: str | None = None,
    ) -> str:
        """Tambah atau perbarui fakta pada versi. Jika version_id None,
        gunakan versi aktif (buat versi baru jika belum ada)."""
        with self._lock:
            entry = self._services.get(service_id)
            if entry is None:
                raise KeyError(f'Service {service_id} not registered')
            vid = version_id or entry.active_version or stable_id(
                f'{service_id}-{datetime.now(UTC).isoformat()}'
            )
            if vid not in entry.versions:
                entry.versions[vid] = ServiceVersion(version_id=vid)
            version = entry.versions[vid]
            version.facts[facet] = ServiceFact(
                facet=facet,
                value=value,
                page=page,
                source=source,
                condition=condition,
            )
            if entry.active_version is None:
                entry.active_version = vid
                version.active = True
            return vid

    def set_active_version(self, service_id: str, version_id: str) -> None:
        """Ganti versi aktif secara atomik. Versi lama tidak menghidupkan
        jawaban lama (cache/history tetap merujuk versi yang terkunci)."""
        with self._lock:
            entry = self._services.get(service_id)
            if entry is None:
                raise KeyError(f'Service {service_id} not registered')
            if version_id not in entry.versions:
                raise KeyError(f'Version {version_id} not found for {service_id}')
            for v in entry.versions.values():
                v.active = (v.version_id == version_id)
            entry.active_version = version_id

    def get_active_facts(self, service_id: str) -> dict[str, ServiceFact]:
        """Ambil fakta versi aktif."""
        with self._lock:
            entry = self._services.get(service_id)
            if entry is None:
                return {}
            vid = entry.active_version
            if vid is None or vid not in entry.versions:
                return {}
            return dict(entry.versions[vid].facts)

    def get_fact(self, service_id: str, facet: str) -> ServiceFact | None:
        facts = self.get_active_facts(service_id)
        return facts.get(facet)

    # ------------------------------------------------------------------
    # Resolusi (delegasi ke resolver untuk pemilihan kandidat)
    # ------------------------------------------------------------------

    def resolve_id(self, service_id: str) -> ServiceEntry | None:
        with self._lock:
            return self._services.get(service_id)

    def resolve_name(self, name: str) -> ServiceEntry | None:
        with self._lock:
            sid = self._alias_index.get(name.casefold())
            if sid is None:
                return None
            return self._services[sid]

    def resolve_ambiguous_aliases(self, name: str) -> list[ServiceEntry] | None:
        """Jika alias ambigu (memetakan ke banyak layanan), kembalikan semua
        kandidat. Jika tidak ambigu atau tidak ditemukan, kembalikan None."""
        with self._lock:
            key = name.casefold()
            if key not in self._ambiguous_aliases:
                return None
            sids = {
                sid
                for sid, entry in self._services.items()
                if key in {
                    entry.official_name.casefold(),
                    *{a.casefold() for a in entry.aliases},
                    *{v.casefold() for v in entry.variants},
                }
            }
            if not sids:
                return None
            return [self._services[sid] for sid in sids]

    def find_ambiguous_alias_in_text(self, text: str) -> list[ServiceEntry] | None:
        """Jika teks mengandung alias ambigu (seperti 'ktp baru' yang cocok
        baik DAFDUK-01 maupun DAFDUK-24), kembalikan semua kandidat.
        Digunakan saat input pengguna tidak persis sama dengan alias, tapi
        mengandungnya sebagai substring."""
        with self._lock:
            text_low = text.casefold()
            for alias in self._ambiguous_aliases:
                if alias in text_low:
                    sids = {
                        sid
                        for sid, entry in self._services.items()
                        if alias in {
                            entry.official_name.casefold(),
                            *{a.casefold() for a in entry.aliases},
                            *{v.casefold() for v in entry.variants},
                        }
                    }
                    if sids:
                        return [self._services[sid] for sid in sids]
            return None

    def list_services(self) -> list[ServiceEntry]:
        with self._lock:
            return list(self._services.values())

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            out = {}
            for sid, entry in self._services.items():
                out[sid] = {
                    'official_name': entry.official_name,
                    'aliases': entry.aliases,
                    'channels': entry.channels,
                    'variants': entry.variants,
                    'active_version': entry.active_version,
                    'versions': {
                        vid: {
                            'created_at': v.created_at,
                            'active': v.active,
                            'facts': {
                                f: {
                                    'value': fa.value,
                                    'page': fa.page,
                                    'source': fa.source,
                                    'condition': fa.condition,
                                    'valid_from': fa.valid_from,
                                    'valid_to': fa.valid_to,
                                }
                                for f, fa in v.facts.items()
                            },
                        }
                        for vid, v in entry.versions.items()
                    },
                }
            return out
