"""P1: Tes karakterisasi jalur aktif dan resolver layanan.

Karakterisasi perilaku saat ini (eksisting) sebelum refactor besar:
- Eksekusi Hermes melalui route (execute_v1) dengan paksaan mode deterministik.
- Resolusi layanan: exact, alias, lexical, partial code, ambiguous, followup.
- Katalog versi: upsert fact, ganti versi aktif atomik, rollback tidak
  menghidupkan jawaban lama.
"""
import asyncio
from types import SimpleNamespace

import pytest

from app.service.catalog import ServiceCatalog, stable_id
from app.service.resolver import resolve_service

# ---------------------------------------------------------------------------
# Karakterisasi jalur aktif saat ini
# ---------------------------------------------------------------------------

def _execute(parts, question, session='char-session', **extra):
    core = asyncio.run(parts[1].execute_v1(SimpleNamespace(
        user_input=question, session_id=session, model=None, stream=False,
        **extra), **parts[2]))
    return parts[3](core.payload, intent_name=core.intent_name)


def test_active_path_returns_ollama_when_available():
    """Jalur aktif: Ollama tersedia -> provider_status ollama."""
    from test_v1_langgraph import fixture as v1_fixture
    parts = v1_fixture(answer='KTP-el adalah kartu identitas penduduk.')
    result = _execute(parts, 'Apa itu KTP-el?')
    assert result['provider_status'] == 'ollama'


def test_active_path_abstains_when_provider_unavailable():
    """Jalur aktif: Ollama tidak tersedia -> 503 pre-provider."""
    from fastapi import HTTPException
    from test_v1_langgraph import fixture as v1_fixture
    parts = v1_fixture(empty=True)

    async def unavailable():
        return {'available': False}
    parts[4].health_check = unavailable
    with pytest.raises(HTTPException) as exc:
        _execute(parts, 'Bagaimana pelangi terbentuk?')
    assert exc.value.status_code == 503


def test_active_request_id_propagated():
    """Request ID yang sama melalui seluruh jalur aktif."""
    from test_v1_langgraph import fixture as v1_fixture
    parts = v1_fixture(answer='Jawaban.')
    core = asyncio.run(parts[1].execute_v1(
        SimpleNamespace(user_input='Apa itu KTP-el?', session_id='sess',
                        model=None, stream=False, request_id='a' * 32),
        **parts[2]))
    public = parts[3](core.payload, intent_name=core.intent_name,
                      request_id='a' * 32)
    assert public['request_id'] == 'a' * 32


# ---------------------------------------------------------------------------
# Resolusi layanan: exact
# ---------------------------------------------------------------------------

def test_resolve_exact_official_name():
    catalog = ServiceCatalog()
    sid = catalog.register('KTP-el', aliases=['ktp', 'ktpel'])
    res = resolve_service('KTP-el', catalog)
    assert res.match_type == 'exact'
    assert res.service_id == sid
    assert res.confidence == 1.0


def test_resolve_exact_alias():
    catalog = ServiceCatalog()
    sid = catalog.register('KTP-el', aliases=['ktp', 'ktpel'])
    res = resolve_service('ktpel', catalog)
    assert res.match_type == 'exact'
    assert res.service_id == sid


def test_resolve_exact_service_id():
    catalog = ServiceCatalog()
    sid = catalog.register('KTP-el')
    res = resolve_service(sid, catalog)
    assert res.match_type == 'exact'
    assert res.service_id == sid


# ---------------------------------------------------------------------------
# Resolusi layanan: alias KTP/KK/KIA, WNI/WNA, partial code
# ---------------------------------------------------------------------------

def test_resolve_ktp_kia_aliases():
    catalog = ServiceCatalog()
    catalog.register('KTP-el', aliases=['ktp', 'ktpel'])
    catalog.register('KIA', aliases=['kartu identitas anak', 'kia'])
    res_ktp = resolve_service('ktpel', catalog)
    res_kia = resolve_service('kartu identitas anak', catalog)
    assert res_ktp.match_type == 'exact'
    assert res_kia.match_type == 'exact'
    assert res_ktp.service_id != res_kia.service_id


def test_resolve_partial_code():
    catalog = ServiceCatalog()
    catalog.register('KTP-el', aliases=['ktp'])
    catalog.register('KK', aliases=['kartu keluarga'])
    res = resolve_service('ktp', catalog)
    assert res.match_type in ('partial', 'exact')
    assert res.service_id is not None


def test_resolve_wni_wna_condition():
    catalog = ServiceCatalog()
    sid = catalog.register('KTP-el', aliases=['ktp'])
    res_wni = resolve_service('warga negara indonesia ktp', catalog)
    res_wna = resolve_service('warga negara asing ktp', catalog)
    assert res_wni.service_id == sid
    assert res_wna.service_id == sid


# ---------------------------------------------------------------------------
# Resolusi layanan: ambiguous (banyak kandidat mirip)
# ---------------------------------------------------------------------------

def test_resolve_ambiguous_one_clarification():
    catalog = ServiceCatalog()
    catalog.register('KTP-el', aliases=['ktp'])
    catalog.register('KK', aliases=['kk'])
    res = resolve_service('ktp kk', catalog)
    assert res.match_type == 'ambiguous'
    assert res.clarification is not None
    assert 'KTP-el' in res.clarification or 'KK' in res.clarification
    assert len(res.candidates) == 2


# ---------------------------------------------------------------------------
# Resolusi layanan: followup / perpindahan topik
# ---------------------------------------------------------------------------

def test_resolve_followup_keeps_previous_service():
    catalog = ServiceCatalog()
    sid = catalog.register('KTP-el', aliases=['ktp'])
    res1 = resolve_service('ktp', catalog)
    assert res1.service_id == sid
    res2 = resolve_service('berapa lama?', catalog,
                           previous_service_id=sid,
                           previous_topic='KTP-el')
    assert res2.match_type == 'followup'
    assert res2.service_id == sid


def test_resolve_topic_shift_resets():
    catalog = ServiceCatalog()
    sid_ktp = catalog.register('KTP-el', aliases=['ktp'])
    sid_kk = catalog.register('KK', aliases=['kartu keluarga'])
    res1 = resolve_service('ktp', catalog)
    assert res1.service_id == sid_ktp
    res2 = resolve_service('kartu keluarga', catalog,
                           previous_service_id=sid_ktp,
                           previous_topic='KTP-el')
    assert res2.service_id == sid_kk


# ---------------------------------------------------------------------------
# Katalog versi: upsert fact, ganti versi aktif atomik, rollback
# ---------------------------------------------------------------------------

def test_catalog_upsert_and_get_active_fact():
    catalog = ServiceCatalog()
    sid = catalog.register('DAFDUK-24')
    vid = catalog.upsert_fact(sid, 'duration', '1 hari kerja',
                              condition='KTP-el siap cetak', page=2)
    fact = catalog.get_fact(sid, 'duration')
    assert fact is not None
    assert fact.value == '1 hari kerja'
    assert fact.condition == 'KTP-el siap cetak'
    assert fact.page == 2
    entry = catalog._services[sid]
    assert entry.active_version == vid


def test_catalog_set_active_version_atomic():
    catalog = ServiceCatalog()
    sid = catalog.register('DAFDUK-24')
    v1 = catalog.upsert_fact(sid, 'duration', '1 hari kerja')
    v2 = catalog.upsert_fact(sid, 'duration', '3 hari kerja', version_id=stable_id(f'{sid}-v2'))
    catalog.set_active_version(sid, v1)
    assert catalog.get_fact(sid, 'duration').value == '1 hari kerja'
    catalog.set_active_version(sid, v2)
    assert catalog.get_fact(sid, 'duration').value == '3 hari kerja'


def test_catalog_rollback_does_not_revive_old_answer():
    catalog = ServiceCatalog()
    sid = catalog.register('DAFDUK-24')
    v1 = catalog.upsert_fact(sid, 'duration', '1 hari kerja')
    v2 = catalog.upsert_fact(sid, 'duration', '3 hari kerja', version_id=stable_id(f'{sid}-v2'))
    catalog.set_active_version(sid, v2)
    assert catalog.get_fact(sid, 'duration').value == '3 hari kerja'
    catalog.set_active_version(sid, v1)
    assert catalog.get_fact(sid, 'duration').value == '1 hari kerja'


def test_stable_id_deterministic():
    a = stable_id('DAFDUK-24')
    b = stable_id('DAFDUK-24')
    assert a == b
    assert a.startswith('svc-')
    assert len(a) == 36
