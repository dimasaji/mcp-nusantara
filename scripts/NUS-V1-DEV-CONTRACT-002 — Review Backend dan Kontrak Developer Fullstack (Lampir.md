# NUS-V1-DEV-CONTRACT-002 — Review Backend dan Kontrak Developer Fullstack

Draf 1.0 · 6 Desember 2026 · Lampiran A untuk NUS-V1-FSAI-CONTRACT-001 · Basis: `nusantara-llm-main` · Sasaran: menurunkan kegagalan core engine (LIA dan backend `/v1/chat`) lewat rekayasa fundamental yang dapat diuji.

## 1. Ringkasan eksekutif

1. **Core engine yang sebenarnya bukan LIA.** Jalur chat aktif berujung di `hermes/agent.py::execute_v1`, satu fungsi 1.160 baris. Memperbaiki LIA saja tidak menurunkan kegagalan di browser.
2. **Lima akar kegagalan backend:** (a) satu fungsi raksasa tanpa tes karakterisasi, (b) tiga jalur jawaban, (c) gerbang "shadow" yang tidak mengikat, (d) fakta SOP yang rapuh, (e) galat yang tertelan dan tes yang banyak memakai mock.
3. **Strategi:** tes karakterisasi dulu → ekstrak tahap bertipe dari `execute_v1` → satu jalur → verifier numerik → uji injeksi kegagalan. Urutan ini wajib; refactor tanpa jaring pengaman dilarang.
4. **Yang sudah baik dipertahankan** (Bagian 3): reservasi idempoten, validasi provider lokal, rate limiter terbatas, proyeksi respons publik.
5. Dokumen ini menambah T16–T19 pada kontrak 001 dan memperdalam T1, T6, T7, T8, T11, T12.

## 2. Hasil review backend

Catatan metode: ukuran fungsi dihitung dengan AST, impor dengan skrip, dan perilaku dengan eksekusi langsung. Daftar "modul tak terimpor" adalah **heuristik** dan harus diverifikasi dengan coverage atau `vulture` sebelum dihapus.

| ID | Temuan | Bukti | Dampak kegagalan |
| --- | --- | --- | --- |
| B1 | `execute_v1` (1.160 baris) mencampur normalisasi, intent, retrieval, gate, trust, policy, handoff, MCP, problem, generasi, dan grounding. | AST; komentar tahap 1–6 di dalam fungsi | Perubahan kecil memutus perilaku jauh; tidak dapat diuji per tahap. |
| B2 | `_chat_completed` (242 baris) punya tiga jalur: fast path publik DAFDUK-24, LangGraph (flag default mati, jatuh ke legacy), dan Hermes. Bila fast path dikonfigurasi, seluruh chat non-operator hanya dijawab dari DAFDUK-24; pertanyaan lain dijawab "belum tersedia". | `api/routes.py` | Warga tidak mendapat jawaban SOP lain; jalur aktif sulit dibuktikan. |
| B3 | Gate 8–13 berstatus "SHADOW MODE". | `hermes/agent.py` | Gerbang yang tidak mengikat memberi rasa aman palsu. |
| B4 | Objek berat dibuat saat modul `routes.py` diimpor: KnowledgeEngine, GateIntegration, LanguageEngine (worker IndoBERT), TrustEngine, MCP. | `routes.py` baris 56–74 | Impor lambat atau gagal; tes sulit mengganti dependensi. |
| B5 | 157 `except Exception`, 37 di antaranya langsung `pass`. | `grep` | Kegagalan senyap; fallback menyembunyikan jalur yang rusak. |
| B6 | `langgraph_chat.py` memanggil `asyncio.run(...)`, sedangkan pemanggilnya handler async yang sudah punya event loop. Berisiko `RuntimeError` yang lalu ditelan fallback. | `langgraph_chat.py:84` | Jalur LangGraph bisa tidak pernah bekerja tanpa ketahuan. Perlu dibuktikan lewat tes. |
| B7 | `skills/sop_semantic/engine.py` memakai `requests.post(OLLAMA_URL, timeout=90)` sinkron dengan URL konstanta modul, di luar `OllamaProvider` yang memvalidasi loopback dan menolak redirect. | `engine.py:690` | Melewati kontrol egress dan timeout; memblokir event loop bila dipanggil dari async. |
| B8 | `app/types.py`, `app/exceptions.py`, `app/interfaces.py` memakai nama modul stdlib. Menjalankan Python dari folder `app/` gagal dengan `ImportError ... types`. | Tereproduksi saat audit | Skrip dan alat yang berjalan dari folder itu rusak. |
| B9 | Docstring `_chat_completed` rusak encoding (mojibake). | `routes.py` | Riwayat BOM/encoding ganda; dokumentasi tidak terbaca. |
| B10 | ±40 modul tidak diimpor modul lain, hampir seluruh `developer_core/` (176 KB) dan beberapa retriever (`production_hybrid_rag.py`, `production_kb.py`, `reranker.py`). | Skrip impor (heuristik) | Permukaan kode besar tanpa fungsi; membingungkan perbaikan. |
| B11 | `knowledge/` 531 KB dengan retriever tumpang tindih dan fungsi 200–280 baris (`_hydrate_document_metadata`, `_merge_results`, `grounding.validate`, `rag._query`). | AST | Perilaku retrieval tidak dapat dijelaskan oleh satu orang. |
| B12 | 10 file tes (≈750 baris), 6 memakai mock/monkeypatch. Tidak ada tes berfokus pada LanguageEngine, `grounding.validate`, atau `execute_v1`. Tes dialog memakai retrieval mock. | `tests/` | Regresi core tidak terdeteksi. |
| B13 | Rate limit dan `BoundedSemaphore(10)` berlaku per proses. | `routes.py` | Pada banyak worker, batas berlipat dan tidak lagi bermakna. |
| B14 | Kelemahan data dan AI pada kontrak 001: parser memotong fakta (F4), intent kata kunci (F5), stemmer (F6), verifier lemah (F7), PII (F11). | Dijalankan langsung | Salah fakta, salah SOP, dan halusinasi angka. |

## 3. Yang sudah baik dan wajib dipertahankan

- **Reservasi idempoten** `begin_chat` dengan status `NEW/PROCESSING/SUCCEEDED/FAILED/UNKNOWN/CONFLICT/RETRY_NOT_SAFE` dan header `X-Chat-Retry-Safe`.
- **Validasi provider lokal:** hanya loopback, tanpa kredensial, tanpa redirect.
- **Rate limiter terbatas** (jumlah klien dan jendela waktu) dan `_run_sync_v1` yang menolak saat sibuk.
- **`sanitize_text`** di pintu masuk dan **proyeksi publik** yang mengosongkan isi chunk.
- **`replay_allowed` dan `validate_response`** yang mengikat jawaban ulang ke versi sumber.
- Satu worker IndoBERT dipakai bersama intent dan RAG (hemat memori).

Komponen ini tidak boleh ditulis ulang tanpa tes yang membuktikan perilakunya tetap sama.

## 4. Taksonomi kegagalan core engine

Setiap kegagalan diberi kode agar dapat dilacak dari log, tes, dan PR.

| Kode | Gejala | Akar masalah | Pencegahan teknis | Tes pembuktian |
| --- | --- | --- | --- | --- |
| F01 | Jawaban dari SOP yang salah | Resolusi layanan berbasis kata kunci; `active_sop` tidak ikut berganti | SopResolver dengan ambang dan klarifikasi (6.3) | Skenario ganti topik KTP→KK→KTP |
| F02 | Fakta terpotong atau salah | Parser regex berhenti di titik atau tanda hubung | Parser berbasis label dan nilai terstruktur (6.1) | Tes parametrik `No. 24`, `Rp. 50.000`, `KTP-el`, `F1-02` |
| F03 | Angka, durasi, biaya karangan | Verifier hanya menghitung evidence | Verifier entitas (6.4) | Properti: angka acak selalu terdeteksi |
| F04 | Intent salah atau ambigu | Kata kunci, stemmer rusak | Hibrid IndoBERT + aturan, klarifikasi | Set 150 kalimat, matriks kebingungan |
| F05 | Follow-up kehilangan konteks | Sesi tidak durabel atau tidak terikat | Sesi terikat SOP dengan TTL (T8) | 20 giliran, restart di tengah |
| F06 | 503 buntu saat Ollama mati atau lambat | Tidak ada mode terdegradasi | Komposer deterministik sebagai cadangan | Injeksi: Ollama mati dan lambat |
| F07 | Permintaan macet di `PROCESSING` atau jawaban ganda | Lease reservasi tidak terbukti | Periksa dan tambahkan kedaluwarsa lease; tes crash di tengah | Restart saat `PROCESSING`, retry `request_id` sama |
| F08 | Galat tertelan | `except Exception: pass` | Kebijakan pengecualian (6.5) | Gate CI memblokir pola baru |
| F09 | Event loop terblokir, deadlock | I/O sinkron dan `asyncio.run` di jalur async | Aturan konkurensi (6.6) | 20 permintaan paralel, p95 stabil |
| F10 | Regresi tak terdeteksi | Tes sedikit dan banyak mock | Golden master dan evaluasi HTTP (Bagian 8) | Diff snapshot wajib ditinjau |
| F11 | Kebocoran data | ACL chunk dan egress tidak menyeluruh | T9 kontrak 001, tes jaringan diblokir | Tes tanpa jaringan dan injeksi prompt |
| F12 | Konfigurasi, rahasia, encoding rusak | Singleton saat impor, nama modul menimpa stdlib | App factory dan DI (5.4), gate encoding | Tes startup dengan konfigurasi berbeda |

Bagian berikutnya memuat desain target, solusi tingkat kode, rencana refactor, strategi tes, dan aturan kontrak developer.

## 5. Arsitektur target dan kontrak antarmuka

### 5.1 Tata letak paket

```
backend/app/
  api/            # tipis: validasi, auth, rate limit, panggil runner, proyeksi publik
  pipeline/
    state.py      # Turn, PipelineState (immutable)
    result.py     # Ok, Abstain, Clarify, Fail
    runner.py     # urutan tahap, waktu, span, kebijakan galat
    stages/       # normalize, intent, resolve_sop, retrieve, compose,
                  # paraphrase, verify, cite, persist
  sop/            # SopRecord, repository, resolver, parser
  retrieval/      # fts.py, vector.py, fusion.py
  platform/       # settings, errors, logging, tracing, db
```

Aturan: `api/` tidak berisi logika jawaban; `pipeline/` tidak mengimpor FastAPI; tahap murni (tanpa I/O) dipisah dari adaptor I/O.

### 5.2 Tipe inti

```python
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

class Intent(StrEnum):
    IDENTITAS = 'identitas'; PERSYARATAN = 'persyaratan'; PROSEDUR = 'prosedur'
    DURASI = 'durasi'; BIAYA = 'biaya'; PELAKSANA = 'pelaksana'
    OUTPUT = 'output'; DASAR_HUKUM = 'dasar_hukum'; PENGGANTI = 'pengganti'
    LANJUTAN = 'lanjutan'; DI_LUAR = 'di_luar_knowledge'

@dataclass(frozen=True)
class Fact:
    sop_id: str; version: str; field: str; value: str; page: int

@dataclass(frozen=True)
class Ok:       state: 'PipelineState'
@dataclass(frozen=True)
class Abstain:  reason: str                      # kode, bukan kalimat
@dataclass(frozen=True)
class Clarify:  question: str; options: tuple[str, ...] = ()
@dataclass(frozen=True)
class Fail:     code: str; retry_safe: bool; http_status: int = 500

Result = Ok | Abstain | Clarify | Fail

class Stage(Protocol):
    name: str
    timeout_s: float
    def run(self, st: 'PipelineState') -> Result: ...
```

Kontrak tahap: **tidak memutasi** state (kembalikan state baru dengan `dataclasses.replace`), tidak menelan galat, dan selalu mengembalikan salah satu dari empat hasil. Abstain dan Clarify adalah hasil sah, bukan galat.

### 5.3 Runner

```python
def run(stages, st, *, tracer, log, metrics):
    for stage in stages:
        t0 = time.perf_counter()
        with tracer.span('stage.' + stage.name, request_id=st.turn.request_id):
            try:
                r = stage.run(st)
            except NusantaraError as e:            # galat yang diharapkan
                return Fail(e.code, e.retry_safe, e.http_status)
            except Exception:                      # tak terduga: catat, gagal tertutup
                log.exception('stage_crash', stage=stage.name,
                              request_id=st.turn.request_id)
                return Fail('INTERNAL', retry_safe=False)
        metrics.observe('stage.' + stage.name + '.ms', (time.perf_counter() - t0) * 1000)
        if not isinstance(r, Ok):
            return r
        st = r.state
    return Ok(st)
```

Satu orkestrator Python biasa dipilih untuk V1. Alasannya: alur linear tidak memerlukan graf, jalur LangGraph saat ini berstatus mati dan berisiko (B6), dan runner di atas dapat diuji tanpa dependensi tambahan.

### 5.4 App factory dan injeksi dependensi

```python
def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        app.state.deps = Deps.build(settings)     # knowledge, language, provider
        yield
        await app.state.deps.close()

    app = FastAPI(lifespan=lifespan)
    app.include_router(chat_router)
    return app
```

Route mengambil dependensi lewat `Depends(get_deps)`. Tes membuat `create_app(test_settings)` dan memakai `app.dependency_overrides`. Tidak ada objek berat yang dibuat saat modul diimpor (menyelesaikan B4). Modul `types.py`, `exceptions.py`, `interfaces.py` diganti nama menjadi `domain_types.py`, `errors.py`, `ports.py` (menyelesaikan B8).

## 6. Solusi mendalam per komponen

### 6.1 Parser SOP yang aman (F02)

Prinsip: nilai sebuah field berakhir pada **label berikutnya**, bukan pada titik atau tanda hubung. Daftar butir dipecah pada baris baru, titik koma, atau nomor urut, tidak pernah pada `-` atau `.`.

```python
LABELS = ('persyaratan', 'prosedur', 'pelaksana', 'waktu pelayanan',
          'biaya', 'output', 'dasar hukum')
_LABEL = re.compile(r'(?im)^\s*(' + '|'.join(LABELS) + r')\s*:\s*')
_ITEM = re.compile(r'(?m)^\s*(?:\d+[.)]\s+|[\u2022*]\s+)|;\s*|\n+')
_RUPIAH = re.compile(r'Rp\.?\s*(\d{1,3}(?:\.\d{3})*)(?:,(\d+))?')
_DURASI = re.compile(r'(\d+)\s*(menit|jam|hari kerja|hari|bulan|tahun)', re.I)

def split_by_labels(body: str) -> dict[str, str]:
    marks = [(m.group(1).lower(), m.start(), m.end()) for m in _LABEL.finditer(body)]
    out: dict[str, str] = {}
    for i, (name, _, end) in enumerate(marks):
        stop = marks[i + 1][1] if i + 1 < len(marks) else len(body)
        out.setdefault(name, body[end:stop].strip())
    return out

def parse_biaya(raw: str) -> Biaya:
    m = _RUPIAH.search(raw)
    if m:
        return Biaya(amount=int(m.group(1).replace('.', '')), currency='IDR', raw=raw.strip())
    return Biaya(amount=0, currency='IDR', raw=raw.strip()) if 'gratis' in raw.lower() \
        else Biaya(amount=None, currency=None, raw=raw.strip())
```

Tes wajib (parametrik): `Undang-Undang No. 24 Tahun 2013` utuh; `Rp. 50.000 per lembar` menjadi `amount=50000`; `KTP-el` dan `F1-02` tidak terpecah; label tidak ada menghasilkan `None`, bukan string kosong. Setiap fakta hasil ekstraksi diperiksa silang: nilainya harus ditemukan (setelah normalisasi spasi) pada teks halaman yang dicatat. Jika tidak, SOP berstatus `BLOCKED`.

### 6.2 Retrieval hibrid dengan SQLite FTS5 (F01, F04)

```sql
CREATE TABLE chunk(
  id INTEGER PRIMARY KEY, sop_id TEXT NOT NULL, version TEXT NOT NULL,
  page INT NOT NULL, section TEXT, text TEXT NOT NULL);
CREATE VIRTUAL TABLE chunk_fts USING fts5(
  text, section, content='chunk', content_rowid='id',
  tokenize='unicode61 remove_diacritics 2');
-- trigger AFTER INSERT/UPDATE/DELETE menjaga chunk_fts tetap sinkron

SELECT c.id, c.sop_id, c.page, bm25(chunk_fts, 1.0, 3.0) AS s
FROM chunk_fts JOIN chunk c ON c.id = chunk_fts.rowid
JOIN sop ON sop.id = c.sop_id AND sop.version = c.version
WHERE chunk_fts MATCH ? AND sop.status = 'verified'
ORDER BY s LIMIT 20;      -- bm25: nilai lebih kecil = lebih relevan
```

Query pengguna tidak boleh dimasukkan mentah ke `MATCH` (sintaks FTS dapat error). Bersihkan token, kutip masing-masing, gabungkan dengan `OR`. Tabel sinonim domain (hilang/kehilangan, pindah/domisili, KK/kartu keluarga) memperluas query sebelum pencarian.

Penggabungan peringkat BM25 dan peringkat embedding memakai reciprocal rank fusion:

```python
def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    score: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, key in enumerate(ranking, 1):
            score[key] += 1.0 / (k + rank)
    return sorted(score.items(), key=lambda kv: kv[1], reverse=True)
```

Embedding aktif harus **nyata dan persisten** (bukan `local-hash`, bukan penyimpanan memori). Pilihan model ditetapkan pemilik dengan batas RAM.

### 6.3 SopResolver (F01)

Memutuskan SOP mana yang dibahas giliran ini, dan memperbarui ikatan sesi.

```python
def resolve(cands, bound_sop, explicit_ids, intent, *, min_conf, min_margin):
    if explicit_ids:                                   # 1. ID SOP eksplisit menang
        return Resolved(explicit_ids[0], 1.0)
    top, second = _top2(cands)
    if top and top.score >= min_conf and (top.score - second.score) >= min_margin:
        return Resolved(top.sop_id, top.score)         # 2. kuat: ikat ulang sesi
    if bound_sop and intent == Intent.LANJUTAN:
        return Resolved(bound_sop, 0.5)                # 3. follow-up: pertahankan
    return Clarify('Layanan mana yang Anda maksud?',
                   tuple(c.title for c in cands[:3]))  # 4. ragu: tanya balik
```

Ambang `min_conf` dan `min_margin` **dikalibrasi dari set dev (T12)**, bukan ditebak. Pada aturan 2 `active_sop` selalu ditimpa dengan hasil resolusi; inilah perbaikan bug "topik berganti tetapi SOP lama tetap".

### 6.4 Verifier entitas (F03)

Setiap angka, durasi, mata uang, dan nomor peraturan pada jawaban harus berasal dari fakta terpilih atau dari pertanyaan pengguna.

```python
_NUM = re.compile(r'(?:rp\.?\s*)?\d[\d.,]*\s*(?:%|menit|jam|hari kerja|hari|bulan|tahun|lembar)?', re.I)
_REG = re.compile(r'\b(uu|pp|perpres|permendagri|perda)\s*(?:no\.?|nomor)?\s*(\d+)'
                  r'(?:\s*(?:/|tahun)\s*(\d{4}))?', re.I)

def _norm(tok: str) -> str:
    t = tok.lower()
    t = re.sub(r'(?<=\d)\.(?=\d{3}\b)', '', t)    # 50.000 -> 50000, 1.5 tetap
    t = re.sub(r'rp\.?\s*', '', t)
    return re.sub(r'\s+', '', t)

def entities(text: str) -> set[str]:
    nums = {_norm(m.group()) for m in _NUM.finditer(text)}
    regs = {'/'.join(g for g in m.groups() if g).lower() for m in _REG.finditer(text)}
    return nums | regs

def verify(answer: str, facts: list[Fact], question: str) -> Verdict:
    allowed = set().union(*(entities(f.value) for f in facts)) | entities(question)
    extra = entities(answer) - allowed
    if extra:
        return Verdict('repair', 'unsupported_entities', sorted(extra))
    return Verdict('pass')
```

Kebijakan hasil: `repair` mengganti jawaban dengan teks komposer deterministik; bila verifikasi kedua gagal, hasilnya `abstain`. Selain entitas, verifier memeriksa bahwa setiap sitasi menunjuk halaman yang benar-benar memuat nilai faktanya, dan bahwa jawaban tidak memuat bidang di luar intent.

### 6.5 Kebijakan pengecualian (F08)

```python
class NusantaraError(Exception):
    code: str = 'INTERNAL'
    http_status: int = 500
    retry_safe: bool = False
```

- Galat yang diharapkan memakai subkelas `NusantaraError` dengan `code` dan `retry_safe` yang eksplisit.
- `except Exception` hanya di dua tempat: runner (5.3) dan pembungkus telemetri `safe_telemetry`, yang mencatat `telemetry.drop` ke log tingkat debug.
- Gate CI: ruff aturan `BLE001`, `S110`, `S112`, `E722`, `SIM105`; dan pemeriksaan skrip yang menolak pola baru `except Exception:` diikuti `pass`. Pengecualian yang dibenarkan masuk `.broad-except-allow` lengkap dengan alasan dan pemilik.
- Tidak boleh ada fallback yang diam: setiap jatuh ke jalur cadangan menambah metrik `fallback.<nama>` dan baris log.

### 6.6 Aturan konkurensi (F09)

1. Tidak ada `requests`, `urllib`, atau `time.sleep` di jalur async. Gunakan `httpx.AsyncClient` satu per proses dengan `Timeout(connect=2, read=T)`. `skills/sop_semantic/engine.py` dipindah ke `OllamaProvider` (menyelesaikan B7).
2. Kerja sinkron (SQLite, klien IndoBERT) dijalankan lewat `anyio.to_thread.run_sync` dengan `CapacityLimiter` bernama, menggantikan semafor manual.
3. Tidak ada `asyncio.run` pada kode yang dapat dipanggil dari event loop; gunakan `await` (menyelesaikan B6).
4. SQLite: mode WAL, `busy_timeout=5000`, satu koneksi per utas, transaksi pendek.
5. V1 dijalankan dengan satu worker secara eksplisit (`--workers 1`) agar rate limit dan slot tetap bermakna (B13). Skala banyak worker memerlukan keputusan terpisah.
6. Keamanan pembatalan: setiap slot dan reservasi dilepas di `finally`, dan status permintaan ditandai agar tidak menggantung di `PROCESSING`.

## 7. Rencana refactor bertahap (strangler) untuk `execute_v1`

| Langkah | Pekerjaan | Syarat lulus |
| --- | --- | --- |
| S0 | Tag git `pre-refactor`; bekukan fitur baru | Tag ada, pohon kerja bersih |
| S1 | **Tes karakterisasi.** Kumpulkan 40 skenario (input, sesi, konfigurasi), jalankan dengan `FakeProvider` deterministik, simpan keluaran publik sebagai snapshot JSON di `tests/golden_master/` (bidang volatil seperti timestamp, latensi, `request_id` dimasker) | 40 snapshot tersimpan dan stabil pada tiga kali jalan |
| S2 | Ekstrak fungsi murni dari `execute_v1` tanpa mengubah urutan eksekusi | Setiap PR ≤ 400 baris diff, golden master hijau |
| S3 | Definisikan `Stage`; pindahkan tahap dari **akhir ke awal** (persist → cite → verify → … → normalize), dengan `LegacyBridge` yang memanggil sisa `execute_v1` untuk tahap yang belum dipindah | Parity: golden master identik setelah tiap pemindahan |
| S4 | Satukan jalur: ganti fast path DAFDUK-24 yang ditanam dengan **registri SOP** berstatus `approved_for_public`; hapus jalur LangGraph setelah parity | Satu jalur; semua SOP berstatus publik dijawab lewat pipeline yang sama |
| S5 | Gate 8–13: untuk tiap gate pilih **enforce** (dengan tes dan ambang) atau **hapus**. Mode shadow hanya boleh dengan metrik dan tanggal kedaluwarsa | Tidak ada gate shadow tanpa tenggat |
| S6 | Hapus kode mati yang terbukti (coverage + `vulture` + pencarian impor); tag `post-refactor` | `execute_v1` hanya fasad ≤ 150 baris lalu dihapus; tidak ada fungsi > 80 baris di `pipeline/` |

Perubahan perilaku yang disengaja hanya boleh lewat PR terpisah yang memperbarui snapshot dengan penjelasan.

## 8. Strategi tes

**Piramida.**

1. **Unit** (cepat, tanpa I/O): parser, resolver, verifier, fusi, normalisasi. Target cakupan ≥ 80% pada `pipeline/`, `sop/`, `retrieval/`.
2. **Kontrak API:** skema request/response, alias `input`/`user_input`, perbedaan OpenAPI diperiksa di CI.
3. **Integrasi:** SQLite nyata dan server Ollama palsu lokal (bukan mock objek).
4. **E2E browser:** percakapan DAFDUK-01 dengan SOP yang disetujui.
5. **Evaluasi:** golden set lewat HTTP tanpa `sop_hint` (T12).

**Tes berbasis properti** (Hypothesis): jawaban yang dibuat dari fakta tidak pernah menghasilkan `repair`; menyisipkan angka acak ke jawaban selalu terdeteksi; parser tidak pernah menghasilkan nilai lebih panjang dari teks sumber.

**Injeksi kegagalan.** Setiap baris adalah tes otomatis dengan hasil yang dinyatakan:

| Skenario | Hasil yang diharapkan |
| --- | --- |
| Ollama mati | Jawaban dari komposer deterministik, label terdegradasi, bukan 503 buntu |
| Ollama lambat (> timeout) | Timeout terkendali, `retry_safe` benar, slot dilepas |
| Respons model terpotong atau rusak | Verifier menolak, jatuh ke teks deterministik |
| SQLite terkunci | Retry terbatas lalu `Fail` dengan kode jelas |
| Worker IndoBERT mati | Intent aturan sebagai cadangan, metrik fallback naik |
| Klien memutus koneksi di tengah | Reservasi diselesaikan atau ditandai, tidak menggantung |
| 20 permintaan paralel, sesi sama | Tidak ada balapan; urutan giliran konsisten |
| `request_id` sama dikirim 5 kali | Satu eksekusi, empat balasan ulang |
| Restart saat `PROCESSING` | Lease kedaluwarsa, status akhir terdefinisi |

## 9. Kontrak developer

### 9.1 Aturan kode

- `ruff` bersih; `mypy --strict` untuk `pipeline/`, `sop/`, `retrieval/`; kompleksitas siklomatik ≤ 10; fungsi ≤ 60 baris.
- Tidak ada state global yang dapat berubah di tingkat modul. Semua I/O lewat adaptor yang dapat diganti dengan fake.
- Log terstruktur (JSON) membawa `request_id`; tidak ada PII; tidak ada teks SOP mentah.
- Perubahan kontrak API memakai versi dan mempertahankan alias lama sampai ada keputusan pemilik.
- Berkas wajib UTF-8 tanpa BOM; CI gagal bila menemukan pola mojibake.

### 9.2 Pull request

1. Satu tujuan, ≤ 400 baris diff.
2. Mencantumkan ID kegagalan (F01–F12) atau temuan (B1–B14) yang ditangani.
3. Untuk perbaikan bug: tes yang gagal ditulis **lebih dulu**, lalu dibuat lulus.
4. Bukti: perintah tes dan hasil aktual; snapshot golden master tidak berubah, atau perubahannya dijelaskan.
5. Keputusan arsitektur dicatat sebagai ADR (`docs/adr/NNN-judul.md`).

### 9.3 Definisi selesai

- Tes baru ada dan lulus; golden master hijau; ruff dan mypy hijau.
- Trace menampilkan tahap yang diubah dengan `request_id`.
- Tidak ada `except Exception: pass` baru dan tidak ada modul tanpa pemanggil.
- Dokumen terkait diperbarui; laporan format Bagian 9 pada kontrak 001 terisi.

### 9.4 Gerbang kualitas

| Gerbang | Ambang |
| --- | --- |
| Cakupan `pipeline/`, `sop/`, `retrieval/` | ≥ 80% baris |
| Fungsi terpanjang di `pipeline/` | ≤ 80 baris |
| Hasil golden master | identik, atau diff ditinjau |
| Halusinasi numerik pada set kritikal | 0 |
| Latensi jalur deterministik p95 | ≤ 1 detik |
| `except Exception: pass` baru | 0 |
| Pemanggilan jaringan keluar pada jalur SOP | 0 (tes jaringan diblokir) |

### 9.5 Daftar periksa reviewer

1. Apakah PR menyentuh lebih dari satu tahap? Pisahkan.
2. Apakah ada galat tertelan atau fallback tanpa metrik?
3. Apakah ada I/O sinkron di jalur async?
4. Apakah fakta pada jawaban dapat ditelusuri ke SOP, versi, dan halaman?
5. Apakah ada nilai yang ditanam agar cocok dengan evaluator atau SOP tertentu?
6. Apakah tes gagal lebih dulu sebelum perbaikan?
7. Apakah snapshot berubah tanpa penjelasan?
8. Apakah data warga atau teks SOP mentah dapat sampai ke log atau jaringan keluar?
9. Apakah ada modul baru tanpa pemanggil?
10. Apakah perubahan kontrak API berversi?

### 9.6 Larangan

- Menggabungkan PR dengan gerbang merah atau menonaktifkan tes agar lulus.
- Mengubah snapshot golden master tanpa penjelasan tertulis.
- Menambah jalur jawaban baru, singleton saat impor, atau modul yang menimpa nama stdlib.
- Mengklaim "selesai" tanpa bukti dari entry point nyata.

## 10. Amandemen terhadap kontrak 001

| Task baru | Isi | Gerbang | Selesai bila |
| --- | --- | --- | --- |
| **T16** Tes karakterisasi | Langkah S0–S1 | G0 (wajib sebelum refactor apa pun) | 40 snapshot stabil; skrip penjalan tersedia |
| **T17** Penyatuan jalur | Langkah S3–S5: registri SOP publik, hapus fast path tertanam dan LangGraph, putuskan gate shadow | G2 | Satu jalur; tidak ada gate shadow tanpa tenggat |
| **T18** Injeksi kegagalan dan konkurensi | Bagian 6.6 dan 8 | G4 | Seluruh skenario Bagian 8 otomatis dan lulus |
| **T19** App factory, DI, kebersihan modul | Bagian 5.4, 6.5, B8, B9; ganti nama modul stdlib; gate encoding dan pengecualian | G2 | Aplikasi dapat dibuat dengan konfigurasi tes tanpa efek samping saat impor |

Penyesuaian pada task lama: **T1** memakai runner dan tipe Bagian 5; **T6** dan **T7** memakai verifier 6.4; **T8** memakai SopResolver 6.3; **T11** memakai aturan 6.6; **T12** mengkalibrasi ambang resolver dan verifier.

**Urutan wajib:** T16 → T0 → T2/T3 → T19 → T1 dan S2–S3 → T17 → T4–T7 → T18 → T12 → T14/T15.

**Batas klaim.** Dokumen ini menurunkan kegagalan yang teridentifikasi dan membuatnya terukur. Ia tidak menjamin nol kegagalan. Setiap kegagalan baru dari pengguna harus masuk taksonomi F01–F12 (atau kode baru), memperoleh tes regresi, lalu diperbaiki.
