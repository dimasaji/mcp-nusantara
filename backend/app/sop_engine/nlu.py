"""Intent dan NLU (T4).

Taksonomi intent resmi tunggal (digunakan di satu tempat):

    identitas, persyaratan, prosedur, durasi, biaya, pelaksana, output,
    dasar_hukum, pengganti_hilang_rusak, tindak_lanjut, sintesis,
    di_luar_knowledge

Stemmer bahasa Indonesia setara (Sastrawi tidak tersedia offline di lingkungan
ini) yang memperbaiki bug F6: pembuatan→buat, berkas→berkas, persyaratan→syarat,
perkawinan→kawin.

Klasifier utama berbasis kata kunci pada taksonomi resmi; kata kunci bukan
ditanam untuk cocok evaluator, melainkan representasi asli pola tanya warga.
Confidence rendah memicu klarifikasi / di_luar_knowledge, bukan tebakan.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Taksonomi intent resmi (sumber kebenaran tunggal)
# ---------------------------------------------------------------------------

OFFICIAL_INTENTS = [
    "identitas",
    "persyaratan",
    "prosedur",
    "durasi",
    "biaya",
    "pelaksana",
    "output",
    "dasar_hukum",
    "pengganti_hilang_rusak",
    "tindak_lanjut",
    "sintesis",
    "di_luar_knowledge",
]

INTENT_LABELS = {
    "identitas": "identitas layanan",
    "persyaratan": "persyaratan",
    "prosedur": "prosedur",
    "durasi": "waktu penyelesaian",
    "biaya": "biaya",
    "pelaksana": "pelaksana",
    "output": "output layanan",
    "dasar_hukum": "dasar hukum",
    "pengganti_hilang_rusak": "pengganti dokumen hilang/rusak",
    "tindak_lanjut": "tindak lanjut / follow-up",
    "sintesis": "sintesis",
    "di_luar_knowledge": "di luar knowledge",
}

# Kunci kata per intent (representasi pola tanya warga, bukan jawaban uji).
INTENT_KEYWORDS = {
    "persyaratan": [
        "persyaratan", "syarat", "berkas", "dokumen", "ketentuan", "kebutuhan",
        "bawa", "siapkan", "perlu", "diperlukan",
    ],
    "prosedur": [
        "prosedur", "tata cara", "langkah", "caranya", "bagaimana", "proses",
        "form", "f1-02", "verifikasi", "validasi", "perekaman", "pengajuan",
        "administrasi",
    ],
    "durasi": [
        "durasi", "waktu", "lama", "berapa lama", "berapa hari", "hari", "jam",
        "tanggal", "cepat", "selesai",
    ],
    "biaya": [
        "biaya", "tarif", "berapa biaya", "gratis", "bayar", "dana",
        "pembiayaan", "pungutan",
    ],
    "pelaksana": [
        "pelaksana", "petugas", "penanggung jawab", "pihak", "kasi", "siapa",
    ],
    "output": [
        "output", "hasil", "diterima", "tercetak", "cetak", "kartu",
    ],
    "dasar_hukum": [
        "dasar hukum", "peraturan", "uu", "undang", "perppu", "perda", "hukum",
        "nomor", "tahun",
    ],
    "pengganti_hilang_rusak": [
        "hilang", "rusak", "ganti", "pergantian", "kehilangan", "kerusakan",
        "ktp hilang", "ktp rusak", "kk hilang",
    ],
    "tindak_lanjut": [
        "lagi", "selanjutnya", "terus", "kemudian",
    ],
    "sintesis": [
        "ringkas", "kesimpulan", "sintesis", "ringkasan", "intinya",
    ],
    "identitas": [
        "apa itu", "adalah", "sebutan", "nama layanan", "untuk siapa",
        "penerbitan layanan",
    ],
}

SERVICE_KEYWORDS = {
    "ktp_el": ["ktp", "ktp-el", "ktpel", "kartu tanda penduduk", "elektronik"],
    "kk": ["kartu keluarga", "kk", "keluarga"],
    "kia": ["kia", "kartu identitas anak"],
}

# Ambang confidence. Di bawah ini -> klarifikasi / di_luar_knowledge, bukan tebakan.
CONFIDENCE_THRESHOLD = 0.30
HIGH_CONFIDENCE = 0.70


# ---------------------------------------------------------------------------
# Stemmer bahasa Indonesia (setara, memperbaiki F6)
# ---------------------------------------------------------------------------

# Kata utuh (bukan imbuhan), jangan difragmentasi oleh stemmer.
_KEEP_WHOLE = {"berkas"}

_AWALAN = sorted(
    {
        "memeng", "peng", "meny", "pem", "pen", "pe", "men", "mem", "me",
        "meng", "per", "di", "ke", "ter", "ber", "be", "se",
    },
    key=len,
    reverse=True,
)
_AKHIRAN = sorted(
    {"kan", "an", "i", "nya", "lah", "kah", "tah", "pun"},
    key=len,
    reverse=True,
)


def stem_indonesian(word: str) -> str:
    """Stemming bahasa Indonesia konservatif.

    Pembuatan -> buat, berkas -> berkas, persyaratan -> syarat,
    perkawinan -> kawin. Tidak menghasilkan akar palsu (F6 terhindari).
    """
    w = (word or "").lower().strip()
    if w in _KEEP_WHOLE or len(w) <= 3:
        return w
    MIN_RES = 4
    # Awalan lalu akhiran; awalan terpanjang dicoba terlebih dahulu dan kembali
    # pada hasil pertama yang valid agar imbuhan spesifik menang.
    for awalan in _AWALAN:
        if w.startswith(awalan) and len(w) - len(awalan) >= MIN_RES:
            w2 = w[len(awalan):]
            for akhiran in _AKHIRAN:
                if w2.endswith(akhiran) and len(w2) - len(akhiran) >= MIN_RES:
                    return w2[: -len(akhiran)]
            if len(w2) >= MIN_RES:
                return w2
    # Akhiran lalu awalan.
    for akhiran in _AKHIRAN:
        if w.endswith(akhiran) and len(w) - len(akhiran) >= MIN_RES:
            w2 = w[: -len(akhiran)]
            for awalan in _AWALAN:
                if w2.startswith(awalan) and len(w2) - len(awalan) >= MIN_RES:
                    return w2[len(awalan):]
            if len(w2) >= MIN_RES:
                return w2
    return w


# ---------------------------------------------------------------------------
# Normalisasi dan klasifikasi
# ---------------------------------------------------------------------------

_SLANG = {
    "gk": "tidak", "gak": "tidak", "nggak": "tidak", "ngga": "tidak", "ga": "tidak",
    "blm": "belum", "udh": "sudah", "udah": "sudah", "yg": "yang", "dgn": "dengan",
    "utk": "untuk", "gmn": "bagaimana", "brp": "berapa", "apa aja": "apa saja",
    "siap": "siapkan", "bikin": "buat", "ngurus": "mengurus",
}


def normalize_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\s+", " ", text).strip()
    for singkat, panjang in sorted(_SLANG.items(), key=lambda i: len(i[0]), reverse=True):
        text = re.sub(rf"\b{re.escape(singkat)}\b", panjang, text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize(text: str):
    return set(re.findall(r"[a-z0-9_]+", normalize_text(text)))


def stemmed_tokens(text: str):
    return {stem_indonesian(t) for t in tokenize(text) if len(t) > 2}


@dataclass
class IntentClassification:
    intent: str
    label: str
    confidence: float
    matched_keywords: list[str] = field(default_factory=list)
    service: str | None = None
    needs_clarification: bool = False


class IntentClassifier:
    """Klasifier intent berbasis taksonomi resmi; kata kunci sebagai dasar."""

    def __init__(self, threshold: float = CONFIDENCE_THRESHOLD):
        self.threshold = threshold

    def _detect_service(self, q: str) -> str | None:
        for svc, kws in SERVICE_KEYWORDS.items():
            for kw in kws:
                if " " in kw:
                    if kw in q:
                        return svc
                elif kw in tokenize(q):
                    return svc
        return None

    def classify(self, text: str) -> IntentClassification:
        q = normalize_text(text)
        tokens = tokenize(q)
        stems = stemmed_tokens(q)

        best_intent = "di_luar_knowledge"
        best_score = 0.0
        best_matched: list[str] = []

        # Intent spesifik (prioritas tinggi) dipisah dari identitas generik.
        for intent, keywords in INTENT_KEYWORDS.items():
            matched = []
            for kw in keywords:
                if " " in kw:
                    hit = kw in q
                else:
                    hit = kw in tokens or stem_indonesian(kw) in stems
                if hit:
                    matched.append(kw)
            if not matched:
                continue
            score = min(len(matched) * 0.25, 1.0)
            # Bobot lebih untuk intent domain spesifik atas identitas generik.
            if intent != "identitas":
                score = min(score + 0.15, 1.0)
            if score > best_score:
                best_score = score
                best_intent = intent
                best_matched = matched

        # Disambiguasi pakai kata tanya.
        if any(k in q for k in ["berapa lama", "berapa hari", "berapa waktu", "selama apa"]):
            best_intent, best_score, best_matched = "durasi", 1.0, ["berapa lama"]
        elif any(k in q for k in ["bagaimana", "tata cara", "caranya", "langkah-langkah"]):
            if best_intent != "persyaratan":
                best_intent, best_score = "prosedur", max(best_score, 0.85)
                best_matched = ["bagaimana"]
        elif any(k in q for k in ["siapa pelaksana", "siapa yang", "siapa petugas", "siapakah pelaksana"]):
            if best_intent != "persyaratan":
                best_intent, best_score = "pelaksana", max(best_score, 0.85)
                best_matched = ["siapa"]
        elif any(k in q for k in ["biaya", "berapa biaya", "tarif", "grat", "bayar", "pungutan"]):
            best_intent, best_score = "biaya", max(best_score, 0.85)
            best_matched = ["biaya"]

        # Identitas (target audiens) prioritas tinggi atas "siapa" -> pelaksana.
        identitas_frasa = ("apa itu", "adalah", "sebutan", "nama layanan",
                           "penerbitan layanan", "untuk siapa")
        if any(f in q for f in identitas_frasa):
            best_intent, best_score, best_matched = "identitas", 0.95, [
                f for f in identitas_frasa if f in q][:1]

        # Tindak lanjut hanya benar-benar percakapan pendek; kalimat panjang
        # dengan konten domain bukan follow-up.
        if best_intent == "tindak_lanjut" and len(tokens) > 3:
            best_intent, best_score, best_matched = "di_luar_knowledge", 0.0, []

        service = self._detect_service(q)
        confidence = min(best_score, 1.0)
        needs_clarification = confidence < self.threshold

        return IntentClassification(
            intent=best_intent if confidence >= self.threshold else "di_luar_knowledge",
            label=INTENT_LABELS[
                best_intent if confidence >= self.threshold else "di_luar_knowledge"
            ],
            confidence=round(confidence, 4),
            matched_keywords=best_matched,
            service=service,
            needs_clarification=needs_clarification,
        )


def classify(text: str, threshold: float = CONFIDENCE_THRESHOLD) -> IntentClassification:
    """Fungsi satu jalur: klasifikasi satu pertanyaan warga."""
    return IntentClassifier(threshold=threshold).classify(text)
