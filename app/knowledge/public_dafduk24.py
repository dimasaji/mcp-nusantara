"""Public answers for the explicitly approved DAFDUK-24 pilot.

NUS_DAFDUK24_PUBLICATION_FILE is an operator-deployed JSON file of approved
public paraphrases, separate from the PDF and its extraction. Keep the file
outside the repository and writable only by the deployment administrator.
"""
import hashlib
import os
import re
import sqlite3
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .document_tools import DocumentReadError, DocumentTools
from .sop_review import SOPReview

SOP_ID = 'DAFDUK_24'
BINDING_KEY = 'dafduk24_publication'


class ApprovedText(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=8000)
    page: int = Field(ge=1)
    block_id: str = Field(min_length=1, max_length=256)


class Publication(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    document_id: str = Field(min_length=1, max_length=256)
    version_id: str = Field(min_length=1, max_length=256)
    pdf_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    public_revision: str = Field(min_length=1, max_length=128)
    procedure: ApprovedText
    duration: ApprovedText

    def citation(self, title: str, fact: ApprovedText) -> dict:
        return {'document_id': SOP_ID, 'title': title, 'version': self.public_revision,
                'pages': [fact.page]}


def configured() -> bool:
    return bool(os.environ.get('NUS_DAFDUK24_PUBLICATION_FILE'))


def current_publication(engine):
    """Load the deployment-owned public summaries and recheck operator approval."""
    path = os.environ.get('NUS_DAFDUK24_PUBLICATION_FILE')
    if not path:
        return None
    try:
        raw = Path(path).read_bytes()
        publication = Publication.model_validate_json(raw)
        detail = SOPReview(engine, read_only=True).detail(publication.document_id)
    except (OSError, ValueError, LookupError, sqlite3.Error):
        return None

    metadata = detail.get('official_metadata') or {}
    logical_id = str(metadata.get('logical_sop_id', '')).upper().replace('-', '_')
    page_count = detail.get('source_page_count')
    if (logical_id != SOP_ID
            or detail.get('status') != 'Aktif'
            or metadata.get('validity') != 'confirmed_current'
            or detail.get('version_id') != publication.version_id
            or detail.get('source_sha256') != publication.pdf_sha256
            or type(page_count) is not int
            or max(publication.procedure.page, publication.duration.page) > page_count
            or not detail.get('title')):
        return None
    try:
        extracted = DocumentTools(engine, operator=True).baca_dokumen(
            publication.document_id, publication.version_id,
        )
    except (DocumentReadError, ValueError, LookupError, sqlite3.Error):
        return None
    supported = {
        (block['block_id'], page)
        for block in extracted['blocks']
        for page in block['page_numbers']
    }
    if any((fact.block_id, fact.page) not in supported
           for fact in (publication.procedure, publication.duration)):
        return None
    return publication, detail['title'], hashlib.sha256(raw).hexdigest()


def approved_answer(engine, question: str, history: list[dict]):
    current = current_publication(engine)
    if current is None:
        return None
    publication, title, binding = current
    normalized = re.sub(r'\s+', ' ', question.upper().replace('-', '_')).strip()
    explicit_ids = re.findall(r'\b(?:DAFDUK|CAPIL|PIAK)[_ ]\d+(?:_NEW\d+)?\b', normalized)
    accepted_ids = {SOP_ID, 'DAFDUK 24', 'DAFDUK_24_NEW24'}
    if (any(identifier not in accepted_ids for identifier in explicit_ids)
            or re.search(r'\b(?:KIA|WNA|KARTU IDENTITAS ANAK)\b', normalized)):
        return None
    explicit_pilot = bool(explicit_ids) or all(
        re.search(pattern, normalized)
        for pattern in (r'\bKTP(?:_EL)?\b', r'\bWNI\b', r'\bKETERBATASAN\b')
    ) or bool(re.search(
        r'\b(?:BERAPA LAMA|BERAPA HARI|WAKTU PENYELESAIAN|DURASI)\b',
        normalized,
    ))
    followup = bool(re.search(
        r'\b(?:BERAPA LAMA|BERAPA HARI|WAKTU PENYELESAIAN|DURASI)\b',
        normalized,
    )) or bool(re.search(
        r'\b(?:TATA CARA|PROSEDUR|LANGKAH|CARA)\b',
        normalized,
    ))
    followup = followup and any(
        _matches_publication(turn.get('answer'), turn.get('source_versions'), current)
        for turn in history
    )
    if not (explicit_pilot or followup):
        return None
    if re.search(r'\bBELUM\s+SIAP\s+CETAK\b', normalized):
        return 'Durasi belum tersedia untuk kondisi belum siap cetak.', {'document_id': 'DAFDUK_24', 'title': title, 'pages': [2]}, binding, 'waktu_penyelesaian'
    if re.search(r'\b(?:BERAPA LAMA|BERAPA HARI|WAKTU PENYELESAIAN|DURASI)\b', normalized):
        intent, fact = 'waktu_penyelesaian', publication.duration
    elif re.search(r'\b(?:TATA CARA|PROSEDUR(?:NYA)?|LANGKAH(?:NYA)?|CARANYA)\b', normalized):
        intent, fact = 'prosedur', publication.procedure
    else:
        return None
    return fact.text, publication.citation(title, fact), binding, intent


def _matches_publication(answer: dict | None, bindings: dict | None, current) -> bool:
    if current is None or not isinstance(answer, dict) or not isinstance(bindings, dict):
        return False
    publication, title, binding = current
    if bindings.get(BINDING_KEY) != binding:
        return False
    evidence = answer.get('evidence')
    if not isinstance(evidence, list) or len(evidence) != 1:
        return False
    citation = evidence[0]
    if not isinstance(citation, dict) or citation.get('chunk') != '':
        return False
    return any(
        answer.get('response') == fact.text
        and citation == {**publication.citation(title, fact), 'chunk': '', 'score': 1.0}
        for fact in (publication.procedure, publication.duration)
    )


def replay_allowed(engine, answer: dict, bindings: dict) -> bool:
    return _matches_publication(answer, bindings, current_publication(engine))
