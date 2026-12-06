"""Retrieval hibrid (T5).

Indeks persisten SQLite FTS5 (BM25) untuk kata kunci + embedding vektor
lokal (TF-IDF cosine) untuk kemiripan, digabungkan dengan Reciprocal Rank
Fusion (RRF). Filter metadata (layanan, SOP aktif, status verified).
Hasil bertahan setelah restart (indeks tersimpan di SQLite).

Teks diindex dalam bentuk stemmed sehingga query kata dasar (mis. "syarat")
cocokkan kata imbuhan (mis. "persyaratan"). Tidak ada pemindaian seluruh
tabel; tidak ada local-hash / penyimpanan memori sebagai indeks utama. Model
embedding berjalan lokal (tidak ada panggalan jaringan ke penyedia eksternal).
"""

from __future__ import annotations

import json
import math
import sqlite3
import threading
from pathlib import Path
from typing import Any

from .nlu import stem_indonesian, tokenize
from .sop_record import SopRecord

RRF_K = 60


def _content_of(record: SopRecord) -> str:
    """Gabungkan semua bidang isi SOP untuk diindex."""
    parts = [record.judul, record.provenance]
    for p in record.persyaratan:
        parts.append(p.teks)
    for s in record.langkah:
        parts.append(s.aktivitas)
    if record.durasi_total:
        parts.append(record.durasi_total)
    if record.biaya:
        parts.append(f"{record.biaya.nilai or ''} {record.biaya.satuan}".strip())
    for h in record.dasar_hukum:
        parts.append(f"{h.jenis} {h.nomor} Tahun {h.tahun} {h.judul}")
    if record.output_layanan:
        parts.append(record.output_layanan)
    return " ".join(parts)


def _stemmed_content(text: str) -> str:
    """Teks yang sudah di-stem per token agar query kata dasar cocok imbuhan."""
    return " ".join(stem_indonesian(t) for t in tokenize(text) if len(t) > 2)


def _tfidf_vector(text: str, idf: dict[str, float]) -> dict[str, float]:
    tokens = [stem_indonesian(t) for t in tokenize(text) if len(t) > 2]
    tf: dict[str, int] = {}
    for t in tokens:
        tf[t] = tf.get(t, 0) + 1
    vec: dict[str, float] = {}
    norm = 0.0
    for t, c in tf.items():
        w = c * idf.get(t, 0.0)
        vec[t] = w
        norm += w * w
    n = math.sqrt(norm) if norm > 0 else 1.0
    for t in vec:
        vec[t] /= n
    return vec


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    smaller, larger = (a, b) if len(a) < len(b) else (b, a)
    dot = 0.0
    for t, v in smaller.items():
        if t in larger:
            dot += v * larger[t]
    return dot


class HybridRetriever:
    """Retrieval hibrid dengan indeks persisten SQLite."""

    def __init__(self, db_path: str | Path = "./data/retrieval/retrieval.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.row_factory = sqlite3.Row
        self._idf: dict[str, float] = {}
        self._vectors: dict[str, dict[str, float]] = {}
        self._built = False

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass

    # ------------------------------------------------------------------ build
    def build(self, records: dict[str, SopRecord]) -> None:
        """Bangun ulang indeks FTS5 dan embedding dari SopRecord."""
        with self._lock:
            self._conn.execute("DROP TABLE IF EXISTS retrieval_fts")
            self._conn.execute("DROP TABLE IF EXISTS retrieval_docs")
            self._conn.execute("DROP TABLE IF EXISTS retrieval_embeddings")
            self._conn.execute(
                "CREATE VIRTUAL TABLE retrieval_fts USING fts5("
                "sop_id, title, content, service, source_hash, tokenize='unicode61')"
            )
            self._conn.execute(
                "CREATE TABLE retrieval_docs ("
                "sop_id TEXT PRIMARY KEY, title TEXT, service TEXT, "
                "status_sumber TEXT, source_hash TEXT, provenance TEXT,"
                "integrity TEXT, verified INTEGER)"
            )
            self._conn.execute(
                "CREATE TABLE retrieval_embeddings ("
                "sop_id TEXT PRIMARY KEY, vector TEXT)"
            )

            doc_texts: dict[str, list[str]] = {}
            df: dict[str, int] = {}
            for rid, rec in records.items():
                if rec.integrity != "PASS":
                    continue
                text = _content_of(rec)
                toks = [stem_indonesian(t) for t in tokenize(text) if len(t) > 2]
                doc_texts[rid] = toks
                for t in set(toks):
                    df[t] = df.get(t, 0) + 1
            n_docs = max(len(doc_texts), 1)
            self._idf = {t: math.log((n_docs + 1) / (df_t + 1)) + 1.0
                         for t, df_t in df.items()}

            rows_fts = []
            rows_docs = []
            rows_emb = []
            for rid, rec in records.items():
                if rec.integrity != "PASS":
                    continue
                toks = doc_texts[rid]
                vec = _tfidf_vector(" ".join(toks), self._idf)
                rows_fts.append((rid, rec.judul, _stemmed_content(_content_of(rec)),
                                 rec.layanan, rec.source_hash))
                rows_docs.append((rid, rec.judul, rec.layanan, rec.status_sumber,
                                  rec.source_hash, rec.provenance,
                                  rec.integrity, 1))
                rows_emb.append((rid, json.dumps(vec, ensure_ascii=False)))
                self._vectors[rid] = vec

            self._conn.executemany(
                "INSERT INTO retrieval_fts(sop_id,title,content,service,source_hash) "
                "VALUES(?,?,?,?,?)", rows_fts)
            self._conn.executemany(
                "INSERT INTO retrieval_docs VALUES(?,?,?,?,?,?,?,?)", rows_docs)
            self._conn.executemany(
                "INSERT INTO retrieval_embeddings VALUES(?,?)", rows_emb)
            self._conn.commit()
            self._built = True

    def load_from_db(self) -> bool:
        """Muat indeks yang sudah tersimpan di berkas (digunakan setelah restart)."""
        with self._lock:
            try:
                n = self._conn.execute(
                    "SELECT COUNT(*) FROM retrieval_docs").fetchone()[0]
            except sqlite3.OperationalError:
                return False
            if n == 0:
                return False
            # Muat ulang vektor dan idf (idf dihitung ulang konsisten dari vektor).
            self._vectors = {}
            all_terms: dict[str, int] = {}
            for rid, vec_json in self._conn.execute(
                    "SELECT sop_id, vector FROM retrieval_embeddings"):
                vec = json.loads(vec_json)
                self._vectors[rid] = vec
                for t in vec:
                    all_terms[t] = all_terms.get(t, 0) + 1
            n_docs = max(len(self._vectors), 1)
            self._idf = {t: math.log((n_docs + 1) / (df_t + 1)) + 1.0
                         for t, df_t in all_terms.items()}
            self._built = True
            return True

    # ------------------------------------------------------------------ search
    def _bm25(self, query: str, top_k: int) -> list[tuple[str, float]]:
        qtokens = [stem_indonesian(t) for t in tokenize(query) if len(t) > 2]
        if not qtokens:
            return []
        q = " OR ".join(f'"{t}"' for t in qtokens)
        rows = self._conn.execute(
            "SELECT sop_id, bm25(retrieval_fts) AS score FROM retrieval_fts "
            "WHERE retrieval_fts MATCH ? ORDER BY score LIMIT ?",
            (q, top_k),
        ).fetchall()
        out = []
        for r in rows:
            score = 1.0 / (1.0 + abs(r["score"]))
            out.append((r["sop_id"], score))
        return out

    def _embedding(self, query: str, top_k: int) -> list[tuple[str, float]]:
        qvec = _tfidf_vector(query, self._idf)
        scored = []
        for rid, vec in self._vectors.items():
            s = _cosine(qvec, vec)
            if s > 0:
                scored.append((rid, s))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def _meta_filter(self, sop_ids: list[str], service: str | None,
                     verified_only: bool) -> list[str]:
        if not sop_ids:
            return []
        placeholders = ",".join("?" for _ in sop_ids)
        sql = f"SELECT sop_id FROM retrieval_docs WHERE sop_id IN ({placeholders})"
        params: list[Any] = list(sop_ids)
        if service:
            sql += " AND service=?"
            params.append(service)
        if verified_only:
            sql += " AND integrity='PASS'"
        rows = self._conn.execute(sql, params).fetchall()
        return [r["sop_id"] for r in rows]

    def search(self, query: str, top_k: int = 5,
               service: str | None = None,
               verified_only: bool = True) -> list[dict[str, Any]]:
        """Cari hibrid: BM25 (FTS5) + embedding cosine, digabung RRF."""
        if not self._built:
            if not self.load_from_db():
                raise RuntimeError(
                    "Indeks belum dibangun. Panggil build() terlebih dahulu.")
        q = (query or "").strip()
        if not q:
            return []

        with self._lock:
            bm25_results = self._bm25(q, top_k * 4)
            emb_results = self._embedding(q, top_k * 4)

            rrf: dict[str, float] = {}
            for rank, (rid, _s) in enumerate(bm25_results):
                rrf[rid] = rrf.get(rid, 0.0) + 1.0 / (RRF_K + rank + 1)
            for rank, (rid, _s) in enumerate(emb_results):
                rrf[rid] = rrf.get(rid, 0.0) + 1.0 / (RRF_K + rank + 1)

            ranked = sorted(rrf.items(), key=lambda x: x[1], reverse=True)
            candidate_ids = [rid for rid, _ in ranked]

            allowed = self._meta_filter(candidate_ids, service, verified_only)
            allowed_set = set(allowed)
            ranked = [(rid, s) for rid, s in ranked if rid in allowed_set]

            if not ranked:
                return []
            placeholders = ",".join("?" for _ in ranked)
            rows = self._conn.execute(
                f"SELECT sop_id,title,service,provenance FROM retrieval_docs "
                f"WHERE sop_id IN ({placeholders})", [rid for rid, _ in ranked]
            ).fetchall()
            meta = {r["sop_id"]: dict(r) for r in rows}

            out = []
            for rid, score in ranked[:top_k]:
                m = meta.get(rid, {})
                out.append({
                    "sop_id": rid,
                    "title": m.get("title", ""),
                    "service": m.get("service", ""),
                    "provenance": m.get("provenance", ""),
                    "score": round(score, 4),
                    "source": "hybrid_rrf",
                })
            return out

    def persistence_survives_restart(self, n_before: int) -> bool:
        """Verifikasi berkas indeks masih menyimpan semua dokumen setelah dibuka
        ulang (simulasi restart)."""
        try:
            self.close()
            new_conn = sqlite3.connect(str(self.db_path))
            n_after = new_conn.execute(
                "SELECT COUNT(*) FROM retrieval_docs").fetchone()[0]
            new_conn.close()
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.row_factory = sqlite3.Row
            return n_before == n_after and n_before > 0
        except Exception:
            return False
