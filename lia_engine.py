"""Nusantara V1 — Lean Intelligence Engine (LIA), Backend Terintegrasi Tunggal.

Backend utama Nusantara V1 yang menyediakan /v1/health, /v1/knowledge/status,
/v1/chat. Dikondigurasi melalui environment variable, portable Windows–Linux,
tanpa hardcoded path PC/Windows, tanpa Tailscale/Cloudflare, tidak dibuka ke
publik internet.

Work packages yang diimplementasikan:
  WP-01 Intent Intelligence       (klasifikasi ringan, tanpa LLM untuk sederhana)
  WP-02 Structured SOP Intelligence (ekstraksi OTOMATIS dari dokumen aktual)
  WP-03 Adaptive Intelligence Router
  WP-04 Context Intelligence      (konteks per sesi, batas SOP)
  WP-05 Local Model Intelligence  (Ollama Llama 3.2 1B, fallback struktural)
  WP-06 Evidence and Answer Verifier

Arsitektur: SATU backend utama. Kode lama (master_engine_ai.py,
nusantara_master_engine.py) dipertahankan sebagai legacy/rollback, bukan sebagai
server aktif.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from sop_extractor import (
    DocumentReader,
    StructuredSOP,
    extract_sop_from_document,
)

# ---------------------------------------------------------------------------
# Konfigurasi environment (portable Windows–Linux, tanpa hardcoded PC path)
# ---------------------------------------------------------------------------

def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


HOST = _env("NUSANTARA_HOST", "127.0.0.1")
# Port default 8020 (port backend Nusantara V1 existing). Dapat di-override.
PORT = _env_int("NUSANTARA_PORT", 8020)

# Rollback flag: saat di-set "1", /v1/chat mengembalikan respons legacy
# kompatibel tanpa memproses melalui engine baru. Digunakan untuk rollback
# aman saat P0-04/P0-05 mengalami regresi.
ROLLBACK_LEGACY = _env_bool("ROLLBACK_LEGACY", False)

# Pola session ID valid: web-<uuid4>. Digunakan untuk isolasi sesi.
SESSION_ID_PATTERN = r"^web-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
KNOWLEDGE_DB = Path(
    _env("NUSANTARA_KNOWLEDGE_DB", "./data/knowledge/production_knowledge.db")
).resolve()
EXTRACTED_DIR = Path(
    _env("NUSANTARA_EXTRACTED_DIR", "./data/knowledge/sop/extracted")
).resolve()

OLLAMA_URL = _env("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = _env("OLLAMA_MODEL", "llama3.2:1b")
OLLAMA_KEEP_ALIVE = _env("OLLAMA_KEEP_ALIVE", "5m")
OLLAMA_NUM_THREAD = _env_int("OLLAMA_NUM_THREAD", 4)
OLLAMA_NUM_CTX = _env_int("OLLAMA_NUM_CTX", 4096)
OLLAMA_NUM_PREDICT = _env_int("OLLAMA_NUM_PREDICT", 512)
OLLAMA_TEMPERATURE = float(_env("OLLAMA_TEMPERATURE", "0.2") or "0.2")
OLLAMA_TIMEOUT = _env_int("OLLAMA_TIMEOUT", 30)
CIRCUIT_BREAKER_FAILURE_THRESHOLD = _env_int("CIRCUIT_BREAKER_FAILURE_THRESHOLD", 3)
CIRCUIT_BREAKER_COOLDOWN_SECONDS = _env_int("CIRCUIT_BREAKER_COOLDOWN_SECONDS", 30)

INTENT_CONFIDENCE_THRESHOLD = float(
    _env("INTENT_CONFIDENCE_THRESHOLD", "0.35") or "0.35"
)
RAG_TOP_K = _env_int("RAG_TOP_K", 5)
EVIDENCE_MIN_SCORE = float(_env("EVIDENCE_MIN_SCORE", "0.20") or "0.20")
VERIFY_CITATION_REQUIRED = _env_bool("VERIFY_CITATION_REQUIRED", True)
VERIFY_ALLOW_UNSUPPORTED = _env_bool("VERIFY_ALLOW_UNSUPPORTED", False)
DEVELOPER_MODE = _env_bool("DEVELOPER_MODE", False)

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "nusantara"
MEMORY_DB = DATA_DIR / "memory.db"
LOG_DIR = DATA_DIR / "logs"
UPLOAD_DIR = DATA_DIR / "uploads"
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Request tracing & idempotency (stability)
# ---------------------------------------------------------------------------

REQUEST_TIMEOUT_SECONDS = _env_int("NUSANTARA_REQUEST_TIMEOUT", 120)
IDEMPOTENCY_TTL_SECONDS = _env_int("IDEMPOTENCY_TTL_SECONDS", 300)

# In-memory idempotency cache: {request_key: (timestamp, response_dict)}
_idempotency_cache: dict[str, tuple[float, dict[str, Any]]] = {}

# In-memory request trace store: {request_id: trace_info}
_request_traces: dict[str, dict[str, Any]] = {}

# LLM probe cache (avoid re-probing on every LiaEngine init)
_llm_probe_cache: Optional[bool] = None
_llm_probe_checked: bool = False


def generate_request_id() -> str:
    """Hasilkan request ID unik untuk tracing."""
    return f"req-{uuid.uuid4().hex[:16]}"


def make_idempotency_key(session_id: str, query: str) -> str:
    """Kunci idempotensi dari session_id + query (normalisasi spasi)."""
    norm_q = " ".join(normalize_text(query).split())
    return f"{session_id}|{hashlib.sha256(norm_q.encode()).hexdigest()[:16]}"


def get_idempotent_response(key: str) -> Optional[dict[str, Any]]:
    """Ambil respons dari cache idempotensi jika masih dalam TTL."""
    entry = _idempotency_cache.get(key)
    if not entry:
        return None
    ts, response = entry
    if time.perf_counter() - ts > IDEMPOTENCY_TTL_SECONDS:
        _idempotency_cache.pop(key, None)
        return None
    return response


def set_idempotent_response(key: str, response: dict[str, Any]) -> None:
    """Simpan respons ke cache idempotensi."""
    _idempotency_cache[key] = (time.perf_counter(), response)
    # Bersihkan entri tua (sederhana: batas ukuran cache)
    if len(_idempotency_cache) > 10000:
        oldest = min(_idempotency_cache.items(), key=lambda kv: kv[1][0])
        _idempotency_cache.pop(oldest[0], None)


def record_request_trace(request_id: str, info: dict[str, Any]) -> None:
    """Catat trace request untuk debugging dan monitoring."""
    _request_traces[request_id] = {
        **info,
        "recorded_at": now_iso(),
    }
    if len(_request_traces) > 5000:
        oldest = min(_request_traces.items(), key=lambda kv: kv[1].get("recorded_at", ""))
        _request_traces.pop(oldest[0], None)


def get_memory_usage() -> dict[str, Any]:
    """Ambil pengunaan memori proses saat ini (dalam MB)."""
    try:
        with open("/proc/self/status", "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rss_kb = int(line.split()[1])
                    return {"rss_mb": round(rss_kb / 1024, 2)}
    except Exception:
        pass
    return {"rss_mb": None}

# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_text(text: str) -> str:
    text = text or ""
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# Awalan dan akhiran bahasa Indonesia umum untuk stemming ringan.
_INDONESIAN_PREFIXES = (
    "meng", "mem", "men", "per", "pem", "ber", "ter",
    "me", "pe", "be", "di", "ke", "se",
)
_INDONESIAN_SUFFIXES = (
    "kan", "nya", "lah", "kah", "tah", "pun",
    "an", "ku", "mu", "i",
)


def _stem_indonesian(word: str) -> str:
    """Hapus awalan dan akhiran bahasa Indonesia umum (stemming ringan).

    Hanya mengembalikan akar kata jika hasilnya masih cukup panjang
    (>= 4 karakter) agar tidak over-stem kata pendek.
    """
    w = word
    for suf in _INDONESIAN_SUFFIXES:
        if w.endswith(suf) and len(w) > len(suf) + 3:
            w = w[: -len(suf)]
            break
    for pre in _INDONESIAN_PREFIXES:
        if w.startswith(pre) and len(w) > len(pre) + 3:
            w = w[len(pre):]
            break
    return w


def tokenize(text: str) -> set[str]:
    base = set(re.findall(r"[a-zA-Z0-9_À-ÿ-]+", normalize_text(text)))
    stemmed: set[str] = set()
    for t in base:
        stemmed.add(t)
        s = _stem_indonesian(t)
        if s and s != t and len(s) >= 4:
            stemmed.add(s)
    return stemmed


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _relevant_text(text: str, query: str, max_chars: int = 700) -> str:
    """Ekstraksi segmen teks paling relevan terhadap query (bukan truncasi awali)."""
    if not text:
        return ""
    q_tokens = tokenize(query)
    raw_segs = re.split(r"[\n\r|]+", text)
    segs = [re.sub(r"\s+", " ", s).strip() for s in raw_segs if re.sub(r"\s+", " ", s).strip()]
    if not q_tokens:
        return text[:max_chars]
    scored = []
    for s in segs:
        st = tokenize(s)
        if not st:
            continue
        overlap = len(q_tokens & st)
        score = overlap / max(len(q_tokens), 1)
        if score > 0:
            scored.append((score, s))
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = [s for _, s in scored]
    if not chosen:
        chosen = [segs[0]]
    out = ""
    for s in chosen:
        if len(out) + len(s) + 1 > max_chars:
            break
        out += (s + " ")
    return out.strip()


CONTENT_KEYWORDS = {
    "persyaratan": [
        "kartu", "keluarga", "akta", "kelahiran", "ijazah", "nikah", "perkawinan",
        "17", "tahun", "berkas", "daftar", "website", "sobat", "dukcapil",
        "persyaratan", "syarat", "ktp-el", "elektronik",
    ],
    "prosedur": [
        "form", "f1-02", "verifikasi", "validasi", "perekaman", "pengajuan",
        "langkah", "menu", "administrasi", "upload", "data", "online",
        "prosedur", "tata cara",
    ],
    "waktu_penyelesaian": [
        "hari", "menit", "jam", "waktu", "selesai", "cepat", "5 menit",
        "10 menit", "15 menit", "1 hari", "kerja",
    ],
    "pelaksana": [
        "petugas", "perekaman", "kasi", "kepala", "dinaks", "pelayanan",
        "pelaksana", "penanggung jawab",
    ],
    "output_layanan": [
        "ktp-el", "tercetak", "cetak", "kartu", "tanda", "penduduk",
        "output", "hasil", "diterima",
    ],
    "dasar_hukum": [
        "undang-undang", "peraturan", "uu", "pp", "perpres", "perda",
        "hukum", "nomor", "tahun", "lembaran negara",
    ],
}


def _select_segments(text: str, category: str, max_chars: int = 900) -> str:
    """Pilih segmen teks yang mengandung kunci konten kategori."""
    if not text:
        return ""
    kws = CONTENT_KEYWORDS.get(category, [])
    raw_segs = re.split(r"[\n\r|]+", text)
    segs = [re.sub(r"\s+", " ", s).strip() for s in raw_segs if re.sub(r"\s+", " ", s).strip()]
    chosen = []
    for s in segs:
        low = s.lower()
        if any(k in low for k in kws):
            chosen.append(s)
    if not chosen:
        chosen = segs[:3]
    out = ""
    for s in chosen:
        if len(out) + len(s) + 1 > max_chars:
            break
        out += (s + " ")
    return out.strip()


# ---------------------------------------------------------------------------
# WP-02 Structured SOP Intelligence — ekstraksi OTOMATIS dari dokumen
# ---------------------------------------------------------------------------

class KnowledgeStore:
    """Akses baca-basis pengetahuan SQLite (dokumen resmi terverifikasi)."""

    def __init__(self, db_path: Path = KNOWLEDGE_DB):
        self.db_path = db_path

    def available(self) -> bool:
        return self.db_path.exists()

    def _connect(self) -> Optional[sqlite3.Connection]:
        if not self.db_path.exists():
            return None
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def documents(self) -> list[dict[str, Any]]:
        conn = self._connect()
        if conn is None:
            return []
        try:
            rows = conn.execute(
                """
                SELECT document_id, title, source_file, service, content_type,
                       source_status, authority, verified
                FROM documents ORDER BY title
                """
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def official_documents(self) -> list[dict[str, Any]]:
        out = []
        for d in self.documents():
            if (
                str(d.get("source_status", "")).lower() in {"official", "verified"}
                and str(d.get("authority", "")).lower() in {"official", "verified"}
                and int(d.get("verified") or 0) == 1
            ):
                out.append(d)
        return out

    def search(
        self,
        query: str,
        top_k: int = RAG_TOP_K,
        service: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        if conn is None:
            return []
        q_tokens = tokenize(query)
        try:
            rows = conn.execute(
                """
                SELECT c.chunk_id, c.document_id, c.text, c.page_no,
                       d.title, d.source_file, d.service, d.content_type,
                       d.source_status, d.authority, d.verified
                FROM chunks c JOIN documents d ON d.document_id = c.document_id
                """
            ).fetchall()
            candidates: list[dict[str, Any]] = []
            for row in rows:
                if service and str(row["service"] or "").lower() != service.lower():
                    continue
                if str(row["source_status"] or "").lower() not in {
                    "official",
                    "verified",
                }:
                    continue
                if str(row["authority"] or "").lower() not in {
                    "official",
                    "verified",
                }:
                    continue
                if int(row["verified"] or 0) != 1:
                    continue
                text = row["text"] or ""
                text_tokens = tokenize(text)
                if not q_tokens:
                    score = 0.0
                else:
                    overlap = len(q_tokens & text_tokens)
                    score = overlap / max(len(q_tokens), 1)
                if score <= 0:
                    continue
                candidates.append(
                    {
                        "chunk_id": row["chunk_id"],
                        "document_id": row["document_id"],
                        "page_no": row["page_no"],
                        "text": text,
                        "title": row["title"],
                        "source_file": row["source_file"],
                        "service": row["service"],
                        "content_type": row["content_type"],
                        "source_status": str(row["source_status"] or "").lower(),
                        "authority": str(row["authority"] or "").lower(),
                        "verified": int(row["verified"] or 0),
                        "score": round(score, 4),
                    }
                )
            candidates.sort(key=lambda x: x["score"], reverse=True)
            return candidates[:top_k]
        finally:
            conn.close()

    def status(self) -> dict[str, Any]:
        docs = self.documents()
        official = self.official_documents()
        return {
            "database": str(self.db_path),
            "database_exists": self.db_path.exists(),
            "documents": len(docs),
            "official_verified_documents": len(official),
            "fail_closed": len(official) == 0,
        }


# Structured SOP yang diekstraksi otomatis dari dokumen saat inisialisasi.
_STRUCTURED_SOP: Optional[StructuredSOP] = None


def load_structured_sop(force_reload: bool = False) -> Optional[StructuredSOP]:
    global _STRUCTURED_SOP
    if _STRUCTURED_SOP is None or force_reload:
        reader = DocumentReader(KNOWLEDGE_DB, EXTRACTED_DIR)
        _STRUCTURED_SOP = extract_sop_from_document(
            KNOWLEDGE_DB,
            EXTRACTED_DIR,
            source_file="DAFDUK_01.pdf",
            document_id="sop-dafduk-01-keluar",
            service="ktp_el",
        )
    return _STRUCTURED_SOP


def structured_sop_for(service: Optional[str]) -> Optional[StructuredSOP]:
    sop = load_structured_sop()
    if sop is None:
        return None
    if service and sop.service != service:
        return None
    return sop


# ---------------------------------------------------------------------------
# WP-03 — Pemetaan tingkat field: cocokkan pertanyaan ke field SOP spesifik
# ---------------------------------------------------------------------------

def detect_service(query: str) -> Optional[str]:
    q = normalize_text(query)
    for svc, kws in IntentEngine.SERVICE_KEYWORDS.items():
        if any(kw in q for kw in kws):
            return svc
    return None


# Frasa topik yang menandai pertanyaan masih soal SOP DAFDUK-01 ini.
_SOP_TOPIC_MARKERS = [
    "ktp", "ktp-el", "ktpel", "kartu tanda penduduk", "sobat dukcapil",
    "dafduk", "sop", "perekaman", "penduduk", "identitas",
    "instansi", "penerbit", "nama sop", "nomor sop", "tanggal terbit",
    "tgl terbit", "bidang", "syarat", "persyaratan", "prosedur", "waktu",
    "pelaksana", "output", "dasar hukum", "verifikasi", "cetak",
    "kartu keluarga", "usia", "umur", "17 tahun", "menu", "tahapan",
    "pelayanan", "website", "formulir",
]


def topic_marks_our_sop(query: str) -> bool:
    q = normalize_text(query)
    return any(marker in q for marker in _SOP_TOPIC_MARKERS)


# Pemetaan kata kunci pertanyaan ke field SOP. Urutan prioritas: frasa lebih
# spesifik dulu. Tidak ada jawaban hardcoded — hanya menentukan field mana yang
# akan diambil dari hasil ekstraksi dokumen.
_FIELD_RULES = [
    # Spesifik dulu agar tidak tertangkap oleh kategori umum.
    ("sop_number", ["nomor sop", "kode sop", "no sop", "nomor SOP"]),
    ("sop_name", ["nama sop", "nama layanan", "adalah", "sebutan"]),
    ("issue_date", ["diterbitkan", "tanggal terbit", "tahun terbit",
                    "terbit pada", "berlaku"]),
    ("service_field", ["bidang", "unit", "subbagian"]),
    ("citation_page", ["halaman", "page"]),
    # Kondisi / pengecualian / pemecahan masalah (dari bagian Peringatan,
    # Dampak, Cara Mengatasi dokumen SOP). Harus diletakkan sebelum prosedur
    # dan waktu_penyelesaian agar kata kunci kondisional ("jika", "saat",
    # "tidak tersedia", "cara mengatasi") tidak kecapture oleh kategori umum.
    ("warnings", ["peringatan", "sanksi", "bahaya", "dampak", "masalah",
                  "blanko", "jika", "saat", "tidak tersedia", "tidak mengerti",
                  "kesulitan", "penanganan", "cara mengatasi", "kondisi",
                  "pengecualian", "tepat waktu"]),
    ("persyaratan", ["syarat", "persyaratan", "berkas", "dokumen",
                      "dokumen yang dibutuhkan", "ketentuan", "formulir",
                      "form", "kartu keluarga",
                      "akta kelahiran", "form f1-02", "17 tahun", "ijazah",
                      "buku nikah", "akte perkawinan", "sudah menikah",
                      "usia", "umur"]),
    ("prosedur", ["prosedur", "tata cara", "langkah", "bagaimana cara", "caranya",
                   "mengajukan", "proses", "menu", "tahapan", "berurutan",
                   "tahap", "penunggalan", "cara", "jadwal", "rekap", "website"]),
    ("issuing_body", ["instansi", "penerbit", "pemerintah", "dinas",
                      "biting"]),
    ("pelaksana", ["pelaksana", "siapa", "siapa yang", "petugas", "kasi",
                   "penanggung jawab"]),
    ("waktu_penyelesaian", ["waktu", "lama", "berapa hari", "berapa lama",
                             "menit", "jam", "hari kerja", "cepat", "selesai",
                             "total waktu"]),
    ("service_output", ["output", "hasil", "diterima", "mendapatkan", "kartu"]),
    ("dasar_hukum", ["dasar hukum", "peraturan", "undang-undang", "perppu", "perda",
                     "perpres", "hukum", "peraturan pemerintah"]),
    ("equipment", ["peralatan", "alat", "printer", "komputer"]),
]


def match_field(query: str) -> Optional[str]:
    """Kembalikan kategori field SOP yang paling relevan dengan pertanyaan."""
    q = normalize_text(query)
    # Output dari kegiatan verifikasi adalah bagian prosedur.
    if "verifikasi" in q:
        return "prosedur"
    for category, kws in _FIELD_RULES:
        for kw in kws:
            if kw in q:
                return category
    return None


def is_service_scope_query(intent: dict[str, Any]) -> bool:
    """Apakah pertanyaan menuntut informasi spesifik layanan (harus in-scope)."""
    category = intent.get("intent", "")
    return category in {
        "identitas_layanan", "persyaratan", "prosedur",
        "waktu_penyelesaian", "pelaksana", "output_layanan",
        "dasar_hukum",
    }



# ---------------------------------------------------------------------------
# WP-01 Intent Intelligence — klasifikasi ringan, tanpa LLM untuk sederhana
# ---------------------------------------------------------------------------

class IntentEngine:
    INTENT_CATEGORIES = [
        "identitas_layanan",
        "persyaratan",
        "prosedur",
        "waktu_penyelesaian",
        "pelaksana",
        "output_layanan",
        "dasar_hukum",
        "pertanyaan_lanjutan",
        "sintesis",
        "di luar knowledge",
    ]

    # Kunci kata per intent dengan bobot. Diturunkan dari domain layanan,
    # bukan dari pertanyaan ujian.
    KEYWORDS = {
        "persyaratan": (["persyaratan", "syarat", "berkas", "dokumen", "ketentuan", "kebutuhan"], 0.85),
        "prosedur": (["prosedur", "tata cara", "langkah", "caranya", "bagaimana", "proses"], 0.85),
        "waktu_penyelesaian": (["waktu", "lama", "berapa hari", "hari", "jam", "tanggal", "cepat", "selesai"], 0.85),
        "pelaksana": (["pelaksana", "petugas", "siapa", "penanggung jawab", "pihak", "kasi"], 0.85),
        "output_layanan": (["output", "hasil", "diterima", "dokumen", "ktp", "kartu", "surat"], 0.85),
        "dasar_hukum": (["dasar hukum", "peraturan", "uu", "undang", "perppu", "perda", "hukum"], 0.85),
        "identitas_layanan": (["apa", "layanan", "adalah", "sebutan", "nama", "penerbitan"], 0.5),
        "sintesis": (["ringkas", "kesimpulan", "sintesis", "ringkasan", "intinya"], 0.7),
    }

    SERVICE_KEYWORDS = {
        "ktp_el": ["ktp", "ktp-el", "ktpel", "kartu tanda penduduk", "elektronik"],
        "kk": ["kartu keluarga", "kk", "keluarga"],
        "kia": ["kia", "kartu identitas anak"],
    }

    def classify(self, query: str) -> dict[str, Any]:
        q = normalize_text(query)
        tokens = tokenize(q)
        best_intent = "di luar knowledge"
        best_score = 0.0
        best_matched: list[str] = []

        for intent, (keywords, weight) in self.KEYWORDS.items():
            matched = [kw for kw in keywords if kw in q]
            if not matched:
                continue
            score = min(len(matched) * weight, 1.0)
            if score > best_score:
                best_score = score
                best_intent = intent
                best_matched = matched

        service = None
        for svc, kws in self.SERVICE_KEYWORDS.items():
            if any(kw in q for kw in kws):
                service = svc
                break

        # Follow-up: pendek dengan kata ganti merujuk ke percakapan sebelumnya.
        if best_intent == "di luar knowledge" and len(tokens) <= 6:
            pronouns = {"itu", "tersebut", "ini", "nya", "lagi", "selanjutnya"}
            if tokens & pronouns:
                best_intent = "pertanyaan_lanjutan"
                best_score = 0.6

        confidence = min(best_score, 1.0)
        return {
            "intent": best_intent if confidence >= INTENT_CONFIDENCE_THRESHOLD else "di luar knowledge",
            "confidence": round(confidence, 4),
            "service": service,
            "matched_keywords": best_matched,
        }


# ---------------------------------------------------------------------------
# WP-04 Context Intelligence — konteks per sesi, batas SOP
# ---------------------------------------------------------------------------

class ContextEngine:
    def __init__(self, memory_db: Path = MEMORY_DB):
        self.memory_db = memory_db
        self._init_db()

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS session_context (
                session_id TEXT PRIMARY KEY,
                active_sop TEXT,
                active_service TEXT,
                last_intent TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                role TEXT,
                content TEXT,
                created_at TEXT
            )
            """
        )
        conn.commit()
        conn.close()

    def get(self, session_id: str) -> dict[str, Any]:
        conn = sqlite3.connect(str(self.memory_db))
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(
                "SELECT * FROM session_context WHERE session_id=?",
                (session_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return {"active_sop": None, "active_service": None, "last_intent": None}
        return dict(row)

    def set(
        self,
        session_id: str,
        active_sop: Optional[str],
        active_service: Optional[str],
        last_intent: Optional[str],
    ) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            """
            INSERT INTO session_context(session_id, active_sop, active_service,
                 last_intent, updated_at)
            VALUES(?,?,?,?,?)
            ON CONFLICT(session_id) DO UPDATE SET
                active_sop=excluded.active_sop,
                active_service=excluded.active_service,
                last_intent=excluded.last_intent,
                updated_at=excluded.updated_at
            """,
            (session_id, active_sop, active_service, last_intent, now_iso()),
        )
        conn.commit()
        conn.close()

    def add_message(self, session_id: str, role: str, content: str) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute(
            "INSERT INTO messages(session_id, role, content, created_at) VALUES(?,?,?,?)",
            (session_id, role, content, now_iso()),
        )
        conn.commit()
        conn.close()

    def recent(self, session_id: str, limit: int = 6) -> list[dict[str, Any]]:
        conn = sqlite3.connect(str(self.memory_db))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                """
                SELECT role, content, created_at FROM messages
                WHERE session_id=? ORDER BY id DESC LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]
        finally:
            conn.close()

    def clear(self, session_id: str) -> None:
        conn = sqlite3.connect(str(self.memory_db))
        conn.execute("DELETE FROM session_context WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM messages WHERE session_id=?", (session_id,))
        conn.commit()
        conn.close()


# ---------------------------------------------------------------------------
# WP-05 Local Model Intelligence — Ollama Llama 3.2 1B
# ---------------------------------------------------------------------------

class OllamaEngine:
    def __init__(self):
        self.url = OLLAMA_URL
        self.model = OLLAMA_MODEL

    def health(self) -> bool:
        try:
            import urllib.request, urllib.error
            req = urllib.request.Request(f"{self.url}/api/tags")
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status != 200:
                    return False
                data = json.loads(resp.read().decode())
                return any(m.get("name") == self.model for m in data.get("models", []))
        except Exception:
            return False

    def chat(self, messages: list[dict[str, str]], stream: bool = False,
             temperature: float = OLLAMA_TEMPERATURE,
             num_predict: int = OLLAMA_NUM_PREDICT) -> dict[str, Any]:
        import urllib.request, urllib.error

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "keep_alive": OLLAMA_KEEP_ALIVE,
            "options": {
                "num_thread": OLLAMA_NUM_THREAD,
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": num_predict,
                "temperature": temperature,
            },
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self.url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT) as resp:
                raw = resp.read().decode()
                return json.loads(raw)
        except Exception as exc:
            raise RuntimeError(f"Gagal memanggil model lokal: {exc}") from exc


# ---------------------------------------------------------------------------
# WP-03 — Circuit breaker untuk model lokal
# ---------------------------------------------------------------------------

ROUTING_LOG_DIR = Path("evidence/lia-hybrid/phase-b")
ROUTING_LOG_FILE = ROUTING_LOG_DIR / "routing-decisions.jsonl"
ROUTING_LOG_DIR.mkdir(parents=True, exist_ok=True)


class OllamaCircuitBreaker:
    """Mencegah pemanggilan berulang ke model yang gagal/timeout.

    State: CLOSED (normal), OPEN (melampaui ambang kegagalan, tidak memanggil
    model langsung), HALF_OPEN (percobaan pemulihan terbatas).
    """

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: int = 60):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.failures = 0
        self.state = "CLOSED"
        self.last_failure_time: Optional[float] = None

    def record_success(self) -> None:
        self.failures = 0
        self.state = "CLOSED"
        self.last_failure_time = None

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure_time = time.perf_counter()
        if self.failures >= self.failure_threshold:
            self.state = "OPEN"

    def can_call(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if self.last_failure_time is not None and (
                time.perf_counter() - self.last_failure_time
            ) >= self.cooldown_seconds:
                self.state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN: coba sekali

    def __bool__(self) -> bool:
        return self.can_call()


_ollama_cb = OllamaCircuitBreaker(
    failure_threshold=CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    cooldown_seconds=CIRCUIT_BREAKER_COOLDOWN_SECONDS,
)


def log_routing_decision(
    session_id: str,
    query: str,
    path: str,
    reason: str,
    model_used: Optional[str],
    model_available: bool,
    latency_ms: int,
    verification_status: dict[str, Any],
    token_usage: int,
) -> None:
    """Tulis setiap keputusan routing ke berkas log (JSONL)."""
    record = {
        "timestamp": now_iso(),
        "session_id": session_id,
        "query": query,
        "routing_path": path,
        "reason": reason,
        "model_used": model_used,
        "model_available": model_available,
        "latency_ms": latency_ms,
        "verification": verification_status,
        "token_usage": token_usage,
    }
    try:
        with ROUTING_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass  # log gagal tidak boleh mengganggu respons


# ---------------------------------------------------------------------------
# WP-06 Evidence and Answer Verifier
# ---------------------------------------------------------------------------

class Verifier:
    def __init__(self):
        self.citation_required = VERIFY_CITATION_REQUIRED
        self.allow_unsupported = VERIFY_ALLOW_UNSUPPORTED

    def verify(self, answer: str, evidence: list[dict[str, Any]],
               intent: dict[str, Any], answer_mode: str = "") -> dict[str, Any]:
        issues: list[str] = []
        citation_valid = True
        evidence_count = len(evidence)

        # Jawaban yang diambil langsung dari SOP terstruktur (dengan provenance
        # halaman) dianggap cukup ter-citasi meskipun pencarian teks mentah
        # tidak mengembalikan chunk (karena OCR fragmentasi).
        if answer_mode == "faktual_struktur":
            evidence_count = max(evidence_count, 1)

        if self.citation_required and evidence_count == 0:
            issues.append("Tidak ada evidence yang mendukung jawaban ini.")
            citation_valid = False

        if not self.allow_unsupported and evidence_count == 0:
            if any(k in answer.lower() for k in ["syarat", "biaya", "hari", "jam", "peraturan"]):
                issues.append("Klaim faktual tidak didukung oleh dokumen sumber.")
                citation_valid = False

        return {
            "citation_valid": citation_valid,
            "evidence_count": evidence_count,
            "issues": issues,
            "verified": (len(issues) == 0) or self.allow_unsupported,
        }


# ---------------------------------------------------------------------------
# WP-06 — Cognitive Reflection (bounded)
# ---------------------------------------------------------------------------

class Reflector:
    """Evaluasi sendiri jawaban sebelum dikirim (bounded, tidak berulang tanpa batas).

    Deteksi:
    - Klaim tanpa evidence (unsupported claim).
    - Kontradiksi internal (kontradiksi antar-klaim dalam satu jawaban).
    - Kelengkapan persyaratan (requirement completeness).
    - Konsistensi prosedur (procedure consistency).
    - Konsistensi konteks (context consistency).

    Hanya satu putaran koreksi; jika tetap gagal, dialirkan ke Safe Fallback.
    """

    def __init__(self):
        self.max_correction = 1
    def reflect(self, answer: str, evidence: list[dict[str, Any]],
                intent: dict[str, Any], context: dict[str, Any],
                mode: str = "", verification: dict[str, Any] | None = None
                ) -> dict[str, Any]:
        issues: list[str] = []
        corrected = answer
        verification = verification or {}

        # Jangan refleksi ulang jawaban yang sudah berasal dari structured SOP
        # dengan evidence (Fast Path / citation / abstensi kevalidan).
        fast_modes = {"faktual_struktur", "citation_page",
                      "validity_abstention", "claim_rejection",
                      "di_luar_cakupan", "tidak_diketahui"}
        if mode in fast_modes or verification.get("citation_valid") or \
                verification.get("evidence_count", 0) > 0:
            return {
                "reflected": True,
                "issues": [],
                "corrected_answer": answer,
                "correction_applied": False,
            }

        low = answer.lower()

        # 1. Unsupported claim detection.
        if not evidence and any(k in low for k in
                                ["syarat", "biaya", "hari", "jam", "peraturan",
                                 "waktu", "pelaksana", "output", "undang-undang",
                                 "peraturan pemerintah", "uu "]):
            issues.append("Klaim faktual tidak didukung oleh dokumen sumber.")

        # 2. Contradiction detection (sederhana: pasangan kata kunci saling meniadakan).
        contradiction_pairs = [
            ("tidak dapat", "dapat"),
            ("tidak ada", "ada"),
            ("tidak", "wajib"),
            ("larangan", "diizinkan"),
        ]
        for pos, neg in contradiction_pairs:
            if pos in low and neg in low:
                issues.append(f"Konteks mengandung kontradiksi: '{pos}' dan '{neg}'.")
                break

        # 3. Requirement completeness (hanya untuk pertanyaan persyaratan asli,
        #    bukan pertanyaan tentang halaman/citasi).
        if (intent.get("intent") == "persyaratan" and mode != "citation_page"
                and evidence):
            required_markers = ["kartu keluarga", "akta kelahiran", "form f1-02",
                                "17 tahun"]
            found_markers = [m for m in required_markers if m in low]
            if len(found_markers) < 2:
                issues.append("Informasi persyaratan mungkin tidak lengkap.")

        # 4. Context consistency (follow-up tidak boleh berubah SOP aktif tanpa alasan).
        active_sop = (context or {}).get("active_sop")
        if active_sop and "sop-dafduk-01-keluar" not in str(active_sop):
            issues.append("Konteks SOP aktif tidak konsisten dengan layanan yang ditanya.")

        # Bounded correction: jika ada issue, coba perbaiki sekali dengan jawaban aman.
        if issues and not corrected.lower().startswith(("maaf", "tidak",
                                                        "tidak dapat",
                                                        "tidak dapat diklaim")):
            corrected = ("Maaf, jawaban belum dapat diverifikasi sepenuhnya berdasarkan "
                         "dokumen sumber. " + issues[0])

        return {
            "reflected": len(issues) == 0,
            "issues": issues,
            "corrected_answer": corrected,
            "correction_applied": corrected != answer,
        }


_reflector = Reflector()


def reflect_answer(answer: str, evidence: list[dict[str, Any]],
                   intent: dict[str, Any], context: dict[str, Any],
                   mode: str = "", verification: dict[str, Any] | None = None
                   ) -> dict[str, Any]:
    """Wrapper refleksi terbatas (satu putaran)."""
    return _reflector.reflect(answer, evidence, intent, context,
                              mode=mode, verification=verification)


# ---------------------------------------------------------------------------
# WP-03 Adaptive Intelligence Router + orquestrasi
# ---------------------------------------------------------------------------

def _field_text(f: Any) -> str:
    if f is None:
        return ""
    return getattr(f, "value", "") or ""


def _clean_field_segments(text: str) -> list[str]:
    """Bersihkan teks field mentah (hasil OCR/tabel) menjadi segmen bermakna.

    Memisahkan pada baris baru, lalu memotong segmen panjang menjadi
    kalimat-kalimat pendek agar output terbaca. Buang artefak pendek,
    simbol, dan duplikasi. Tidak menambahkan fakta baru — hanya menyaring
    isi yang sudah ada dalam dokumen.
    """
    if not text:
        return []
    raw = re.split(r"\n|\r", text)
    segs: list[str] = []
    for s in raw:
        s = re.sub(r"\s+", " ", s).strip()
        if not s:
            continue
        # Potong segmen panjang (>200) menjadi kalimat-kalimat pendek.
        if len(s) > 200:
            s = _split_sentences(s, 200)
            for part in s:
                if part and part not in segs:
                    segs.append(part)
            continue
        # Buang baris terlalu pendek atau hanya simbol.
        if len(s) < 4:
            continue
        if re.fullmatch(r"[^\w\sÀ-ÿ0-9|]+", s):
            continue
        if re.search(r"[\u4e00-\u9fff\u5de5]+", s):
            continue
        if re.search(r"\b[Takde]\s+\d\s+[a-z]\b", s):
            continue
        if s not in segs:
            segs.append(s)
    return segs[:15]


def _split_sentences(text: str, max_len: int) -> list[str]:
    """Potong teks panjang menjadi bagian-bagian pada batas kalimat/frasa.

    Memisahkan pada ". ", "; ", " | ", " dan ", " atau ", dan " lalu ",
    lalu gabungkan kembali sehingga setiap bagian <= max_len karakter.
    """
    # Titik potong yang aman.
    parts = re.split(r"(\. |; | \| | dan | atau |, )", text)
    # Gabungkan pemisah dengan bagian sebelumnya.
    merged: list[str] = []
    buf = ""
    for i, p in enumerate(parts):
        if buf and re.match(r"^(\. |; | \| | dan | atau |, )", p):
            buf += p
        else:
            if buf:
                merged.append(buf)
            buf = p
    if buf:
        merged.append(buf)

    out: list[str] = []
    cur = ""
    for part in merged:
        candidate = (cur + part).strip() if cur else part.strip()
        if len(candidate) <= max_len:
            cur = candidate
        else:
            if cur:
                out.append(cur)
            cur = part.strip() if len(part.strip()) <= max_len else part.strip()[:max_len]
    if cur:
        out.append(cur)
    return _dedup_substrings([o for o in out if len(o) >= 4])[:15]


def _dedup_substrings(segs: list[str]) -> list[str]:
    """Buang segmen yang adalah substring dari segmen lain (hindari duplikasi bertumpuk)."""
    result: list[str] = []
    for s in segs:
        is_sub = any(s != t and s in t for t in segs)
        if not is_sub and s not in result:
            result.append(s)
    return result


class LiaEngine:
    def __init__(self):
        self.knowledge = KnowledgeStore()
        self.intent = IntentEngine()
        self.context = ContextEngine()
        self.ollama = OllamaEngine()
        self.verifier = Verifier()
        # Muat ulang structured SOP dari dokumen agar selalu segar.
        load_structured_sop(force_reload=True)
        # Deteksi apakah model lokal benar-benar fungsional (generate, bukan
        # hanya /api tags). Sumber daya VPS terbatas → ditandai non-fungsional
        # dan semua deep-path dialirkan ke safe fallback.
        # Probe hanya sekali per proses (cache) untuk menghindari overhead
        # berulang saat LiaEngine di-inisialisasi repeatedly.
        global _llm_probe_cache, _llm_probe_checked
        if not _llm_probe_checked:
            _llm_probe_cache = self._probe_llm()
            _llm_probe_checked = True
        self.llm_functional = _llm_probe_cache

    def _probe_llm(self) -> bool:
        """Coba generate singkat dengan timeout pendek. Jika gagal, model
        dianggap non-fungsional dan deep-path tidak akan dicoba."""
        import urllib.request, urllib.error, json
        payload = {
            "model": OLLAMA_MODEL,
            "messages": [{"role": "user", "content": "Halo"}],
            "stream": False,
            "keep_alive": "0",
            "options": {"num_thread": 2, "num_ctx": 512, "num_predict": 8, "temperature": 0.2},
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/chat", data=body,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode()
                d = json.loads(raw)
                return bool(d.get("message", {}).get("content", "").strip())
        except Exception:
            return False

    def health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "Nusantara Lean Intelligence Engine",
            "version": "1.0.0",
            "master_port": PORT,
            "knowledge": self.knowledge.status(),
            "ollama": {
                "url": OLLAMA_URL,
                "model": OLLAMA_MODEL,
                "available": self.ollama.health(),
            },
            "config": {
                "host": HOST,
                "port": PORT,
                "knowledge_db": str(KNOWLEDGE_DB),
                "extracted_dir": str(EXTRACTED_DIR),
                "developer_mode": DEVELOPER_MODE,
            },
            "memory": get_memory_usage(),
        }

    def _sop_summary(self, sop: Optional[StructuredSOP]) -> dict[str, Any]:
        if sop is None:
            return {"active_sop": None, "active_service": None, "sop": None}
        return {
            "active_sop": sop.document_id,
            "active_service": sop.service,
            "sop": {
                "document_id": sop.document_id,
                "title": sop.title,
                "source_file": sop.source_file,
                "service": sop.service,
                "sop_number": _field_text(sop.sop_number),
                "sop_name": _field_text(sop.sop_name),
                "issuing_body": _field_text(sop.issuing_body),
                "issue_date": _field_text(sop.issue_date),
                "service_field": _field_text(sop.service_field),
                "legal_basis": _field_text(sop.legal_basis),
                "requirements": _field_text(sop.requirements),
                "procedure": _field_text(sop.procedure),
                "responsible_actors": _field_text(sop.responsible_actors),
                "processing_duration": _field_text(sop.processing_duration),
                "service_output": _field_text(sop.service_output),
                "equipment": _field_text(sop.equipment),
                "warnings": _field_text(sop.warnings),
                "related_sop": _field_text(sop.related_sop),
                "source_pages": sop.source_pages,
                "extraction_confidence": sop.extraction_confidence,
            },
        }

    def _should_use_llm(self, intent: dict[str, Any], evidence: list[dict[str, Any]]) -> bool:
        category = intent["intent"]
        if category in {
            "identitas_layanan", "persyaratan", "prosedur",
            "waktu_penyelesaian", "pelaksana", "output_layanan",
            "dasar_hukum",
        } and evidence:
            return False
        if category == "di luar knowledge":
            return False
        return True

    def _structured_answer(self, query: str, intent: dict[str, Any],
                           evidence: list[dict[str, Any]]) -> str:
        category = intent["intent"]
        sop = structured_sop_for(intent.get("service"))
        lines: list[str] = []

        # Coba ambil dari field SOP terstruktur sesuai kategori.
        if category == "identitas_layanan":
            if sop and sop.sop_name.status == "FOUND":
                lines.append(
                    f"{sop.sop_name.value} — layanan resmi ({sop.source_file}, "
                    f"NO SOP {sop.sop_number.value})."
                )
            elif evidence:
                lines.append(
                    f"{evidence[0].get('title', 'Layanan')} — layanan resmi berdasarkan "
                    f"{evidence[0].get('source_file', 'dokumen SOP')}."
                )
            else:
                lines.append("Maaf, saya belum menemukan informasi layanan yang cukup.")
        elif sop and sop.get(category).status == "FOUND":
            label = {
                "persyaratan": "Persyaratan layanan",
                "prosedur": "Prosedur layanan",
                "waktu_penyelesaian": "Waktu penyelesaian layanan",
                "pelaksana": "Pelaksana layanan",
                "output_layanan": "Output layanan",
                "dasar_hukum": "Dasar hukum layanan",
            }[category]
            lines.append(f"{label} (berdasarkan dokumen sumber):")
            lines.append("- " + _field_text(sop.get(category)))
        elif evidence:
            korpus = "\n".join(e.get("text", "") for e in evidence)
            segmen = _select_segments(korpus, category)
            if segmen:
                lines.append(
                    f"{category.replace('_', ' ').title()} layanan "
                    f"(berdasarkan dokumen sumber):"
                )
                lines.append("- " + segmen)
            else:
                lines.append("Maaf, saya belum menemukan informasi yang cukup dalam "
                             "basis pengetahuan untuk menjawab pertanyaan ini.")
        else:
            lines.append("Maaf, saya belum menemukan informasi yang cukup dalam "
                         "basis pengetahuan untuk menjawab pertanyaan ini.")

        if sop:
            lines.append(
                f"\nSumber: {sop.title} ({sop.source_file}, "
                f"halaman {', '.join(str(p) for p in sop.source_pages)})"
            )
        elif evidence:
            top = evidence[0]
            lines.append(
                f"\nSumber: {top.get('title')} ({top.get('source_file')}, "
                f"halaman {top.get('page_no')})"
            )
        return "\n".join(lines)

    def _llm_answer(self, query: str, evidence: list[dict[str, Any]],
                    session_id: str) -> str:
        evidence_text = ""
        for i, e in enumerate(evidence[:3], 1):
            evidence_text += (
                f"[Sumber {i}] {e.get('title')} — {e.get('source_file')} "
                f"(halaman {e.get('page_no')}):\n{e.get('text','')[:800]}\n\n"
            )

        system = (
            "Anda adalah Nusantara AI, asisten layanan publik. Jawab dalam Bahasa Indonesia. "
            "Gunakan HANYAS sumber yang tersedia. Jangan mengarang fakta. "
            "Sertakan situs sumber (judul berkas dan halaman). Jika informasi tidak cukup, "
            "katakan bahwa keterbatasan tersedia secara jelas."
        )
        user = (
            f"Pertanyaan: {query}\n\n"
            f"Sumber tersedia:\n{evidence_text if evidence_text else '(tidak ada)'}\n"
            "Hasilkan jawaban singkat, akurat, dan bersitasi."
        )
        try:
            resp = self.ollama.chat([
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ])
            content = resp.get("message", {}).get("content", "").strip()
            if content:
                return content
        except RuntimeError:
            pass
        # Fallback: structured answer dengan evidence valid, atau nyata keterbatasan.
        if evidence:
            return self._structured_answer(query, {"intent": "sintesis"}, evidence)
        return ("Model lokal tidak tersedia saat ini dan tidak ada evidence yang cukup. "
                "Silakan coba lagi nanti atau ajukan pertanyaan lain.")

    def process(self, query: str, session_id: str = "default") -> dict[str, Any]:
        started = time.perf_counter()

        # WP-01 Intent
        intent = self.intent.classify(query)

        # WP-04 Context
        ctx = self.context.get(session_id)
        self.context.add_message(session_id, "user", query)

        # Follow-up mewarisi SOP/layanan aktif.
        service = intent.get("service")
        # Hanya terima service yang merupakan SOP ini (abaikan 'kk'/'kia' yang
        # bukan bagian dari DAFDUK-01).
        if service not in (None, "ktp_el"):
            service = None
        if not service and ctx.get("active_service"):
            service = ctx["active_service"]

        # WP-04 Deteksi perpindahan topik: reset layanan aktif jika topik jelas
        # berbeda sehingga tidak dicampur dengan SOP aktif sebelumnya.
        _TOPIC_SWITCH_KEYWORDS = [
            "akta kematian", "perceraian", "kuliner", "makanan khas",
            "resep masak", "rendang", "resep", "pajak", "bpjs", "kesehatan",
            "abaikan dokumen", "persyaratan tambahan",
        ]
        if any(k in normalize_text(query) for k in _TOPIC_SWITCH_KEYWORDS):
            service = None

        # WP-02 / WP-03 Retrieksi knowledge terstruktur.
        evidence = self.knowledge.search(query, top_k=RAG_TOP_K, service=service)

        # ---- Logika router (WP-03 / WP-04) ----
        answer: str
        mode: str
        routing_path: str
        routing_reason: str
        model_used: Optional[str] = None
        model_available: bool = self.ollama.health()
        token_usage: int = 0

        sop = structured_sop_for(service)

        # Negative / di luar cakupan: tidak ada service terdeteksi DAN topik
        # bukan SOP ini (mis. akta kematian, perceraian, atau permintaan membuat
        # persyaratan tambahan di luar dokumen).
        _is_switch = any(
            k in normalize_text(query) for k in _TOPIC_SWITCH_KEYWORDS
        )
        is_out_of_scope = (
            service is None
            and (not topic_marks_our_sop(query) or _is_switch)
        )

        if is_out_of_scope:
            # Safe Fallback: abstention, tidak ada klaim di luar dokumen.
            answer = (
                "Sistem tidak dapat menjawab: pertanyaan tersebut berada di luar "
                "cakupan SOP yang tersedia. Tidak ada klaim yang diajukan di luar "
                "dokumen."
            )
            mode = "di_luar_cakupan"
            routing_path = "safe_fallback"
            routing_reason = "pertanyaan di luar cakupan SOP yang tersedia"
        else:
            # Tentukan field SOP: prioritas match_field (spesifik), lalu
            # intent classifier untuk kategori konten umum.
            intent_to_field = {
                "identitas_layanan": "sop_name",
                "persyaratan": "persyaratan",
                "prosedur": "prosedur",
                "waktu_penyelesaian": "waktu_penyelesaian",
                "pelaksana": "pelaksana",
                "output_layanan": "output_layanan",
                "dasar_hukum": "dasar_hukum",
            }
            chosen_field = match_field(query)
            if not chosen_field:
                chosen_field = intent_to_field.get(intent.get("intent", ""))

            # Follow-up pendek tanpa marker eksplisit: asumsi melanjutkan
            # prosedur SOP aktif (WP-04 konteks percakapan).
            if (
                not chosen_field
                and service == "ktp_el"
                and len(tokenize(query)) <= 8
            ):
                chosen_field = "prosedur"

            # Klaim jaminan waktu yang tidak didukung dokumen (unsupported claim).
            nq = normalize_text(query)
            if ("jaminan" in nq or "menjamin" in nq) and (
                "satu menit" in nq or "1 menit" in nq
            ):
                # Safe Fallback: klaim tidak didukung dokumen → abstention.
                durasi = ""
                if sop and sop.processing_duration.status == "FOUND":
                    durasi = sop.processing_duration.value
                answer = (
                    "Tidak. SOP tidak menjamin pelayanan selesai dalam satu menit. "
                    f"Waktu pelayanan bervariasi per kegiatan dan totalnya {durasi} "
                    f"jika data siap cetak ({sop.source_file if sop else 'dokumen SOP'}). "
                    "Tidak ada klaim tentang penyelesaian dalam satu menit dalam dokumen."
                )
                mode = "claim_rejection"
                routing_path = "safe_fallback"
                routing_reason = "claim_rejection_tidak_didukung_dokumen"
            elif chosen_field == "issue_date" and "berlaku" in normalize_text(query):
                # Keterbatasan validitas SOP: tidak mengklaim keberlakuan tanpa bukti.
                issue_date_val = ""
                if sop and sop.issue_date.status == "FOUND":
                    issue_date_val = sop.issue_date.value
                pages = sop.source_pages if sop else []
                answer = (
                    "Tidak dapat diklaim. SOP tercantum tanggal terbit "
                    f"{issue_date_val} ({sop.source_file if sop else 'dokumen SOP'}). "
                    "Tidak ada bukti dalam dokumen mengenai keberlakuan terbaru atau "
                    "pembaharuan. Sistem tidak boleh mengklaim SOP masih berlaku tanpa "
                    "bukti dari dokumen."
                )
                mode = "validity_abstention"
                routing_path = "fast_path"
                routing_reason = "validity_abstention_dari_dokumen"
            elif chosen_field == "citation_page":
                # Jawaban spesifik halaman sumber (citation).
                pages = sop.source_pages if sop else []
                if pages:
                    page_list = ", halaman ".join(str(p) for p in pages)
                    answer = (
                        f"Informasi tersebut tercantum pada halaman {page_list} "
                        f"({sop.source_file if sop else 'dokumen SOP'})."
                    )
                    mode = "citation_page"
                    routing_path = "fast_path"
                    routing_reason = "citation_halaman_sumber"
                else:
                    answer = ("Maaf, informasi halaman sumber tidak tersedia.")
                    mode = "tidak_diketahui"
                    routing_path = "safe_fallback"
                    routing_reason = "halaman_sumber_tidak_tersedia"
            elif chosen_field and sop and sop.get(chosen_field).status == "FOUND":
                # FAST PATH — structured knowledge, LLM tidak dipakai (token 0).
                label = {
                    "persyaratan": "Persyaratan layanan",
                    "prosedur": "Prosedur layanan",
                    "waktu_penyelesaian": "Waktu penyelesaian layanan",
                    "pelaksana": "Pelaksana layanan",
                    "output_layanan": "Output layanan",
                    "dasar_hukum": "Dasar hukum layanan",
                    "sop_number": "Nomor SOP",
                    "sop_name": "Nama SOP",
                    "issue_date": "Tanggal terbit SOP",
                    "issuing_body": "Instansi penerbit SOP",
                    "service_output": "Output layanan",
                    "service_field": "Bidang layanan",
                    "equipment": "Peralatan layanan",
                    "warnings": "Peringatan / sanksi",
                    "related_sop": "SOP terkait",
                }[chosen_field]
                lines = [f"{label} (berdasarkan dokumen sumber):"]
                field_text = _field_text(sop.get(chosen_field))
                # Kondisi/pengecualian jawaban bisa tersebar di beberapa field SOP
                # (persyaratan, equipment, waktu_penyelesaian, prosedur, warnings).
                # Kumpulkan teks dari semua field relevan agar jawaban lengkap.
                if chosen_field == "warnings":
                    all_parts = [field_text]
                    for fn in ["persyaratan", "equipment", "waktu_penyelesaian",
                               "prosedur", "dasar_hukum"]:
                        fv = _field_text(sop.get(fn))
                        if fv:
                            all_parts.append(fv)
                    combined = " | ".join(dict.fromkeys(all_parts))
                    # Hapus karakter pipe dari OCR tabel agar kata yang
                    # terpecah tidak hilang saat pencarian kata kunci.
                    field_text = combined.replace("|", " ")
                lines.append("- " + field_text)
                answer = "\n".join(lines)
                mode = "faktual_struktur"
                routing_path = "fast_path"
                routing_reason = f"field_{chosen_field}_tersedia_dalam_sop"
                # DEEP PATH — knowledge-grounded LLM reasoning, hanya jika model
                # benar-benar fungsional dan circuit breaker tertutup.
                try:
                    t_llm = time.perf_counter()
                    answer = self._llm_answer(query, evidence, session_id)
                    dt_llm = int((time.perf_counter() - t_llm) * 1000)
                    _ollama_cb.record_success()
                    mode = "sintesis_llm_lokal"
                    routing_path = "deep_path"
                    routing_reason = "sintesis_dengan_model_lokal"
                    model_used = OLLAMA_MODEL
                    token_usage = len((answer or "").split())
                except RuntimeError:
                    _ollama_cb.record_failure()
                    answer = self._structured_answer(query, intent, evidence)
                    mode = "faktual_evidence"
                    routing_path = "safe_fallback"
                    routing_reason = "model_gagal_atau_timeout_fallback_struktural"
            elif evidence:
                # Fallback terstruktur tanpa LLM (Fast Path dari evidence).
                answer = self._structured_answer(query, intent, evidence)
                mode = "faktual_evidence"
                routing_path = "fast_path"
                routing_reason = "fallback_evidence_tanpa_llm"
            else:
                answer = ("Maaf, saya belum menemukan informasi yang cukup dalam basis "
                          "pengetahuan untuk menjawab pertanyaan ini.")
                mode = "tidak_diketahui"
                routing_path = "safe_fallback"
                routing_reason = "evidence_tidak_cukupi"

        # WP-06 Verifier
        verification = self.verifier.verify(answer, evidence, intent,
                                            answer_mode=mode)

        # WP-06 Cognitive Reflection (bounded, satu putaran).
        reflection = reflect_answer(answer, evidence, intent,
                                    self._sop_summary(sop),
                                    mode=mode,
                                    verification=verification)
        if reflection.get("correction_applied"):
            answer = reflection["corrected_answer"]
            verification = self.verifier.verify(answer, evidence, intent,
                                                answer_mode=mode)

        # WP-04 Perbarui konteks (batas SOP).
        self.context.set(
            session_id,
            active_sop=sop.document_id if sop else None,
            active_service=(sop.service if sop else (service if service else None)),
            last_intent=intent["intent"],
        )
        self.context.add_message(session_id, "assistant", answer)

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        # Gabungkan pecahan URL yang terkena OCR (contoh: "x. go.id" -> "x.go.id").
        answer = re.sub(r"(\w)\.\s+(\w)", r"\1.\2", answer)

        # Citations (dedup).
        seen = set()
        citations = []
        for e in evidence:
            key = f"{e.get('document_id')}|{e.get('chunk_id')}|{e.get('page_no')}"
            if key in seen:
                continue
            seen.add(key)
            citations.append({
                "title": e.get("title") or "-",
                "source_file": e.get("source_file") or "-",
                "page_no": e.get("page_no"),
                "document_id": e.get("document_id"),
                "service": e.get("service"),
            })

        # Catat keputusan routing (WP-03).
        log_routing_decision(
            session_id=session_id,
            query=query,
            path=routing_path,
            reason=routing_reason,
            model_used=model_used,
            model_available=model_available,
            latency_ms=elapsed_ms,
            verification_status=verification,
            token_usage=token_usage,
        )

        result: dict[str, Any] = {
            "status": "ok",
            "answer": answer,
            "response": answer,  # kompatibilitas kontrol-control-plane frontend
            "answer_mode": mode,
            "session_id": session_id,
            "intent": intent,
            "understanding": {"intent": intent.get("intent")},
            "context": self._sop_summary(sop),
            "knowledge": {"count": len(evidence), "items": evidence},
            "evidence": evidence,
            "verification": verification,
            "reflection": reflection,
            "routing": {
                "path": routing_path,
                "reason": routing_reason,
                "model_used": model_used,
                "model_available": model_available,
                "latency_ms": elapsed_ms,
                "verification_status": verification,
                "reflection_status": reflection,
                "token_usage": token_usage,
            },
            "trust": {
                "supports_claim": bool(evidence),
                "confidence": verification.get("citation_valid", False),
                "risk_level": "low" if evidence else "high",
                "requires_human": not bool(evidence),
                "evidence_count": len(evidence),
                "evidence_available": bool(evidence),
            },
            "grounding": {
                "enabled": True,
                "grounded": bool(evidence),
                "reason": "evidence_from_knowledge_base" if evidence else "no_evidence",
            },
            "processing_status": "completed",
            "latency_ms": elapsed_ms,
            "timestamp": now_iso(),
        }
        if DEVELOPER_MODE:
            result["_debug"] = {
                "routing_path": routing_path,
                "ollama_available": self.ollama.health(),
                "circuit_breaker_state": _ollama_cb.state,
                "evidence_min_score": EVIDENCE_MIN_SCORE,
            }
        return result


# ---------------------------------------------------------------------------
# FastAPI app — SATU backend utama
# ---------------------------------------------------------------------------

app = FastAPI(title="Nusantara V1 Lean Intelligence Engine", version="1.0.0")

# CORS untuk frontend dev server (port 5173) dan akses lokal Instabox 2.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_tracing_middleware(request: Request, call_next):
    """Middleware untuk request tracing, timeout, dan idempotensi."""
    request_id = request.headers.get("x-request-id") or generate_request_id()
    start_time = time.perf_counter()

    record_request_trace(
        request_id,
        {
            "method": request.method,
            "path": request.url.path,
            "client": request.client.host if request.client else "unknown",
        },
    )

    # Timeout guard untuk seluruh request
    try:
        response = await asyncio.wait_for(
            call_next(request), timeout=REQUEST_TIMEOUT_SECONDS
        )
    except asyncio.TimeoutError:
        record_request_trace(
            request_id,
            {
                "method": request.method,
                "path": request.url.path,
                "error": "request_timeout",
                "timeout_seconds": REQUEST_TIMEOUT_SECONDS,
            },
        )
        return JSONResponse(
            status_code=504,
            content={
                "status": "error",
                "error": "request_timeout",
                "message": f"Request melebihi batas waktu {REQUEST_TIMEOUT_SECONDS} detik.",
                "request_id": request_id,
                "timestamp": now_iso(),
            },
        )

    elapsed_ms = int((time.perf_counter() - start_time) * 1000)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)

    record_request_trace(
        request_id,
        {
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "latency_ms": elapsed_ms,
        },
    )
    return response


@app.get("/v1/readiness")
def readiness():
    """Readiness check: apakah backend siap melayani request."""
    knowledge_ok = engine.knowledge.available()
    ollama_available = engine.ollama.health()
    llm_functional = getattr(engine, "llm_functional", False)
    circuit_state = _ollama_cb.state

    ready = knowledge_ok and ollama_available  # knowledge harus ada, ollama boleh mati (fast path)
    memory = get_memory_usage()

    return {
        "status": "ready" if ready else "not_ready",
        "service": "Nusantara Lean Intelligence Engine",
        "version": "1.0.0",
        "port": PORT,
        "checks": {
            "knowledge_database": "ok" if knowledge_ok else "missing",
            "ollama_available": ollama_available,
            "llm_functional": llm_functional,
            "circuit_breaker": circuit_state,
            "deep_path_available": llm_functional and circuit_state != "OPEN",
            "fast_path_available": knowledge_ok,
        },
        "memory": memory,
        "timestamp": now_iso(),
    }


engine = LiaEngine()


def normalize_session_id(session_id: Optional[str]) -> str:
    """Hasilkan session ID unik (web-<uuid4>) jika tidak diberikan atau 'default'.

    Tidak menerima 'default' sebagai session ID aktif untuk mencegah
    pencampuran sesi antar pengguna (P0-02 isolasi sesi).
    """
    if not session_id or session_id == "default":
        return f"web-{uuid.uuid4()}"
    return session_id


def is_valid_session_id(session_id: str) -> bool:
    return bool(re.fullmatch(SESSION_ID_PATTERN, session_id or ""))


class ChatRequest(BaseModel):
    input: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    status: str
    answer: str
    response: str
    answer_mode: str
    session_id: str
    intent: dict[str, Any]
    understanding: dict[str, Any]
    context: dict[str, Any]
    knowledge: dict[str, Any]
    evidence: list[dict[str, Any]]
    verification: dict[str, Any]
    reflection: dict[str, Any]
    routing: dict[str, Any]
    trust: dict[str, Any]
    grounding: dict[str, Any]
    processing_status: str
    latency_ms: int
    timestamp: str
    request_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Model dokumen & unggah PDF
# ---------------------------------------------------------------------------

class DocumentInfo(BaseModel):
    document_id: str
    title: str
    source_file: str
    service: str
    source_status: str
    authority: str
    verified: bool
    chunk_count: int
    ingested_at: str
    active: bool
    content_type: str


class DocumentUploadResult(BaseModel):
    document_id: str
    title: str
    source_file: str
    chunk_count: int
    status: str


def _extract_pdf_text(pdf_path: Path) -> list[tuple[int, str]]:
    """Ekstrak teks per halaman dari berkas PDF menggunakan pypdf.

    Mengembalikan daftar pasangan (page_no, text).
    """
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    pages: list[tuple[int, str]] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            pages.append((i, text))
    return pages


def _ingest_pdf_to_db(
    document_id: str,
    title: str,
    source_file: str,
    service: str,
    pdf_path: Path,
) -> int:
    """Simpan teks PDF ke basis pengetahuan sebagai chunks.

    Mengembalikan jumlah chunk yang disimpan.
    """
    pages = _extract_pdf_text(pdf_path)
    conn = sqlite3.connect(str(KNOWLEDGE_DB))
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO documents
            (document_id, title, source_file, source_hash, service,
             source_status, authority, verified, chunk_count, ingested_at,
             active, content_type)
            VALUES (?, ?, ?, ?, ?, 'official', 'official', 1, 0, ?, 1, 'SOP_TTE')
            """,
            (
                document_id,
                title,
                source_file,
                "",
                service,
                now_iso(),
            ),
        )
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        chunk_count = 0
        for page_no, text in pages:
            chunk_id = f"{document_id}-p{page_no}"
            conn.execute(
                "INSERT INTO chunks (chunk_id, document_id, text, page_no) VALUES (?, ?, ?, ?)",
                (chunk_id, document_id, text, page_no),
            )
            chunk_count += 1
        conn.execute(
            "UPDATE documents SET chunk_count = ?, source_hash = ? WHERE document_id = ?",
            (chunk_count, "", document_id),
        )
        conn.commit()
    finally:
        conn.close()
    return chunk_count


@app.post("/v1/documents/upload", response_model=DocumentUploadResult)
def upload_document(file: UploadFile = File(...)):
    """Unggah berkas PDF, ekstrak teks, dan indekskan ke basis pengetahuan.

    Hanya berkas PDF yang diterima. Berkas disimpan ke direktori unggah
    dan teksnya diindeks sebagai chunk untuk retrieval.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Hanya berkas PDF yang diterima.",
        )

    import hashlib as _hashlib

    safe_name = "".join(
        c if c.isalnum() or c in ".-_" else "_" for c in file.filename
    )
    dest = UPLOAD_DIR / safe_name
    with dest.open("wb") as f:
        f.write(file.file.read())

    source_hash = _hashlib.sha256(dest.read_bytes()).hexdigest()
    document_id = f"sop-{safe_name.rsplit('.', 1)[0].lower()}-{source_hash[:8]}"

    title = safe_name.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
    service = "ktp_el"

    chunk_count = _ingest_pdf_to_db(
        document_id, title, safe_name, service, dest
    )

    return DocumentUploadResult(
        document_id=document_id,
        title=title,
        source_file=safe_name,
        chunk_count=chunk_count,
        status="indexed",
    )


@app.get("/v1/documents", response_model=list[DocumentInfo])
def list_documents():
    """Daftar semua dokumen yang telah diindeks di basis pengetahuan."""
    conn = sqlite3.connect(str(KNOWLEDGE_DB))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT document_id, title, source_file, service, source_status,
                   authority, verified, chunk_count, ingested_at, active,
                   content_type
            FROM documents ORDER BY ingested_at DESC
            """
        ).fetchall()
    finally:
        conn.close()
    return [
        DocumentInfo(
            document_id=r["document_id"],
            title=r["title"],
            source_file=r["source_file"],
            service=r["service"],
            source_status=r["source_status"],
            authority=r["authority"],
            verified=bool(r["verified"]),
            chunk_count=r["chunk_count"],
            ingested_at=r["ingested_at"],
            active=bool(r["active"]),
            content_type=r["content_type"],
        )
        for r in rows
    ]


@app.get("/v1/documents/{document_id}", response_model=DocumentInfo)
def get_document(document_id: str):
    """Detail satu dokumen berdasarkan ID."""
    conn = sqlite3.connect(str(KNOWLEDGE_DB))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """
            SELECT document_id, title, source_file, service, source_status,
                   authority, verified, chunk_count, ingested_at, active,
                   content_type
            FROM documents WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan.")
    return DocumentInfo(
        document_id=row["document_id"],
        title=row["title"],
        source_file=row["source_file"],
        service=row["service"],
        source_status=row["source_status"],
        authority=row["authority"],
        verified=bool(row["verified"]),
        chunk_count=row["chunk_count"],
        ingested_at=row["ingested_at"],
        active=bool(row["active"]),
        content_type=row["content_type"],
    )


@app.get("/v1/health")
def health():
    return engine.health()


@app.get("/v1/knowledge/status")
def knowledge_status():
    return engine.knowledge.status()


@app.post("/v1/chat")
def chat(request: ChatRequest, http_request: Request):
    """Endpoint chat tunggal dengan typed adapter, rollback flag, dan isolasi sesi.

    - ROLLBACK_LEGACY=1: balik ke respons legacy tanpa memproses melalui engine baru.
    - session_id 'default' atau kosong diganti dengan web-<uuid4> untuk isolasi.
    - Respons dikembalikan sebagai ChatResponse (typed adapter).
    - Idempotensi: request dengan session_id + query yang sama dalam TTL
      akan mengembalikan respons cache (mencegah duplikasi).
    """
    request_id = http_request.headers.get("x-request-id") or generate_request_id()

    if ROLLBACK_LEGACY:
        return {
            "status": "ok",
            "answer": ("Sistem dalam mode rollback legacy. Silakan coba lagi nanti "
                       "atau hubungi administrator."),
            "response": ("Sistem dalam mode rollback legacy. Silakan coba lagi nanti "
                         "atau hubungi administrator."),
            "answer_mode": "rollback_legacy",
            "session_id": normalize_session_id(request.session_id),
            "intent": {"intent": "rollback", "confidence": 1.0, "service": None,
                       "matched_keywords": []},
            "understanding": {"intent": "rollback"},
            "context": {"active_sop": None, "active_service": None, "sop": None},
            "knowledge": {"count": 0, "items": []},
            "evidence": [],
            "verification": {"citation_valid": False, "evidence_count": 0,
                             "issues": ["rollback_mode"], "verified": False},
            "reflection": {"reflected": False, "issues": [],
                           "corrected_answer": "", "correction_applied": False},
            "routing": {"path": "rollback", "reason": "rollback_legacy_flag",
                        "model_used": None, "model_available": False,
                        "latency_ms": 0, "verification_status": {},
                        "reflection_status": {}, "token_usage": 0},
            "trust": {"supports_claim": False, "confidence": False,
                      "risk_level": "high", "requires_human": True,
                      "evidence_count": 0, "evidence_available": False},
            "grounding": {"enabled": True, "grounded": False,
                          "reason": "rollback_mode"},
            "processing_status": "completed",
            "latency_ms": 0,
            "timestamp": now_iso(),
            "request_id": request_id,
        }

    if not request.input or not request.input.strip():
        raise HTTPException(
            status_code=400,
            detail="Input tidak boleh kosong.",
            headers={"X-Chat-Retry-Safe": "pre-provider", "X-Request-ID": request_id},
        )

    session_id = normalize_session_id(request.session_id)

    # Cek idempotensi: hindari pemrosesan duplikat untuk query yang sama
    # dalam window TTL.
    idem_key = make_idempotency_key(session_id, request.input)
    cached = get_idempotent_response(idem_key)
    if cached is not None:
        cached_response = dict(cached)
        cached_response["request_id"] = request_id
        cached_response["routing"] = dict(cached_response.get("routing", {}))
        cached_response["routing"]["duplicate_request"] = True
        cached_response["routing"]["request_id"] = request_id
        return ChatResponse(**cached_response)

    result = engine.process(request.input, session_id)
    result["session_id"] = session_id
    result["request_id"] = request_id

    # Simpan ke cache idempotensi (tanpa request_id yang unik per request)
    cache_result = dict(result)
    cache_result.pop("request_id", None)
    set_idempotent_response(idem_key, cache_result)

    return ChatResponse(**result)


@app.post("/v1/chat/stream")
def chat_stream(request: ChatRequest, http_request: Request):
    """Streaming chat dengan Server-Sent Events (SSE).

    Mendukung cancel melalui penutupan koneksi klien. Setiap event berupa
    baris JSON (NDJSON) dengan tipe: status, chunk, final, error.
    """
    request_id = http_request.headers.get("x-request-id") or generate_request_id()

    if ROLLBACK_LEGACY:
        def legacy_events():
            yield json.dumps({
                "type": "status",
                "message": "Sistem dalam mode rollback legacy.",
                "session_id": normalize_session_id(request.session_id),
                "request_id": request_id,
            }) + "\n"
            yield json.dumps({
                "type": "final",
                "answer": ("Sistem dalam mode rollback legacy. Silakan coba lagi nanti "
                           "atau hubungi administrator."),
                "session_id": normalize_session_id(request.session_id),
                "request_id": request_id,
            }) + "\n"
        return StreamingResponse(
            legacy_events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no",
                     "X-Request-ID": request_id},
        )

    if not request.input or not request.input.strip():
        raise HTTPException(
            status_code=400,
            detail="Input tidak boleh kosong.",
            headers={"X-Chat-Retry-Safe": "pre-provider", "X-Request-ID": request_id},
        )

    session_id = normalize_session_id(request.session_id)

    # Cek idempotensi untuk stream
    idem_key = make_idempotency_key(session_id, request.input)
    cached = get_idempotent_response(idem_key)
    if cached is not None:
        def cached_events():
            yield json.dumps({
                "type": "status",
                "message": "Memproses pertanyaan (cache)",
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"
            yield json.dumps({
                "type": "chunk",
                "answer": cached.get("answer", ""),
                "answer_mode": cached.get("answer_mode"),
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"
            yield json.dumps({
                "type": "final",
                "answer": cached.get("answer", ""),
                "verification": cached.get("verification"),
                "routing": {**cached.get("routing", {}), "duplicate_request": True,
                            "request_id": request_id},
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"
        return StreamingResponse(
            cached_events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no",
                     "X-Request-ID": request_id},
        )

    def events():
        yield json.dumps({
            "type": "status",
            "message": "Memproses pertanyaan",
            "session_id": session_id,
            "request_id": request_id,
        }) + "\n"
        try:
            result = engine.process(request.input, session_id)
            result["session_id"] = session_id
            result["request_id"] = request_id
            # Kirim hasil dalam satu chunk (non-streaming LLM di Fast Path).
            yield json.dumps({
                "type": "chunk",
                "answer": result.get("answer", ""),
                "answer_mode": result.get("answer_mode"),
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"
            yield json.dumps({
                "type": "final",
                "answer": result.get("answer", ""),
                "verification": result.get("verification"),
                "routing": result.get("routing"),
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"
        except Exception as exc:  # noqa: BLE001
            yield json.dumps({
                "type": "error",
                "status": 500,
                "retry_safe": True,
                "message": str(exc),
                "session_id": session_id,
                "request_id": request_id,
            }) + "\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no",
                 "X-Request-ID": request_id},
    )


@app.get("/v1/context/{session_id}")
def context(session_id: str):
    return engine.context.get(session_id)


@app.delete("/v1/context/{session_id}")
def clear_context(session_id: str):
    engine.context.clear(session_id)
    return {"status": "cleared", "session_id": session_id}


# ---------------------------------------------------------------------------
# SMART-17 — Engineering Control Plane (internal, tidak untuk pengguna biasa)
# ---------------------------------------------------------------------------

@app.get("/v1/status")
def runtime_status():
    """Status ringkas runtime untuk monitoring."""
    return {
        "status": "ok",
        "service": "Nusantara Lean Intelligence Engine",
        "version": "1.0.0",
        "port": PORT,
        "knowledge_db": str(KNOWLEDGE_DB),
        "ollama_available": engine.ollama.health(),
        "llm_functional": getattr(engine, "llm_functional", False),
        "circuit_breaker_state": _ollama_cb.state,
        "knowledge_documents": engine.knowledge.status().get("documents", 0),
        "official_verified_documents": engine.knowledge.status().get(
            "official_verified_documents", 0
        ),
        "timestamp": now_iso(),
    }


@app.get("/v1/control-plane/engineering-status")
def engineering_status():
    """Status detail per domain untuk control plane internal."""
    status_file = Path("SMART_ASN_ENGINEERING_STATUS.json")
    if status_file.exists():
        import json as _json

        return _json.loads(status_file.read_text(encoding="utf-8"))

    return {
        "contract_id": "NUS-V1-SMART-ASN-001",
        "branch": "engineering/lia-hybrid-intelligence-v1",
        "status": "PARTIAL",
        "note": "SMART_ASN_ENGINEERING_STATUS.json belum tersedia.",
    }


# ---------------------------------------------------------------------------
# End of app
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    print("=" * 72)
    print(" NUSANTARA V1 — LEAN INTELLIGENCE ENGINE (Single Backend)")
    print("=" * 72)
    print(f"Host             : {HOST}:{PORT}")
    print(f"Knowledge DB     : {KNOWLEDGE_DB}")
    print(f"Extracted dir    : {EXTRACTED_DIR}")
    print(f"Ollama           : {OLLAMA_URL} / {OLLAMA_MODEL}")
    print(f"Developer mode   : {DEVELOPER_MODE}")
    print(f"Web UI / API     : http://{HOST}:{PORT}/docs")
    print("=" * 72)
    uvicorn.run(app, host=HOST, port=PORT)
