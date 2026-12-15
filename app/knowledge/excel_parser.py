"""Excel (.xlsx) parser untuk Document Intelligence (Bab X).

Membaca file Excel, mengidentifikasi worksheet, membaca header,
memahami tipe data, mendeteksi data kosong/duplikasi, dan menghasilkan
statistik dasar. Tidak mengubah file asli.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import openpyxl

    _OPENPYXL_AVAILABLE = True
except ImportError:  # pragma: no cover - tergantung environment
    _OPENPYXL_AVAILABLE = False


@dataclass
class ExcelSheetInfo:
    name: str
    n_rows: int
    n_cols: int
    headers: list[str] = field(default_factory=list)
    data_types: dict[str, str] = field(default_factory=dict)
    empty_cells: int = 0
    duplicate_rows: int = 0


@dataclass
class ExcelParseResult:
    file_path: str
    file_sha256: str
    n_sheets: int
    sheets: list[ExcelSheetInfo] = field(default_factory=list)
    total_rows: int = 0
    total_empty_cells: int = 0
    total_duplicate_rows: int = 0
    parser: str = "openpyxl"
    error: str | None = None


class ExcelParser:
    """Parser file Excel (.xlsx/.xls) untuk ekstraksi metadata dan konten."""

    def __init__(self) -> None:
        if not _OPENPYXL_AVAILABLE:
            raise ImportError(
                "openpyxl tidak terpasang. Jalankan: pip install openpyxl"
            )

    def parse(self, file_path: str | Path) -> ExcelParseResult:
        """Parse file Excel dan kembalikan hasil struktural."""
        path = Path(file_path)
        if not path.exists():
            return ExcelParseResult(
                file_path=str(path),
                file_sha256="",
                n_sheets=0,
                error=f"File tidak ditemukan: {path}",
            )

        file_sha256 = self._compute_sha256(path)

        try:
            workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
        except Exception as exc:  # pragma: no cover - tergantung file
            return ExcelParseResult(
                file_path=str(path),
                file_sha256=file_sha256,
                n_sheets=0,
                error=f"Gagal membuka file Excel: {exc}",
            )

        sheets: list[ExcelSheetInfo] = []
        total_rows = 0
        total_empty = 0
        total_dup = 0

        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            info = self._parse_sheet(sheet, sheet_name)
            sheets.append(info)
            total_rows += info.n_rows
            total_empty += info.empty_cells
            total_dup += info.duplicate_rows

        workbook.close()

        return ExcelParseResult(
            file_path=str(path),
            file_sha256=file_sha256,
            n_sheets=len(sheets),
            sheets=sheets,
            total_rows=total_rows,
            total_empty_cells=total_empty,
            total_duplicate_rows=total_dup,
        )

    @staticmethod
    def _compute_sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def _parse_sheet(self, sheet: Any, sheet_name: str) -> ExcelSheetInfo:
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return ExcelSheetInfo(
                name=sheet_name, n_rows=0, n_cols=0
            )

        # Header = baris pertama non-kosong
        header_row = None
        header_idx = 0
        for idx, row in enumerate(rows):
            if any(cell is not None and str(cell).strip() != "" for cell in row):
                header_row = row
                header_idx = idx
                break

        if header_row is None:
            return ExcelSheetInfo(
                name=sheet_name, n_rows=len(rows), n_cols=sheet.max_column
            )

        headers = [str(h) if h is not None else f"kolom_{i}" for i, h in enumerate(header_row)]
        n_cols = len(headers)

        # Tipe data per kolom (berdasarkan baris data pertama yang ada)
        data_types: dict[str, str] = {}
        data_rows = []
        for row in rows[header_idx + 1 :]:
            if not any(cell is not None and str(cell).strip() != "" for cell in row):
                continue
            data_rows.append(row)

        for i, header in enumerate(headers):
            col_type = "text"
            for row in data_rows:
                if i < len(row) and row[i] is not None:
                    val = row[i]
                    if isinstance(val, bool):
                        col_type = "boolean"
                    elif isinstance(val, int) and not isinstance(val, bool):
                        col_type = "integer"
                    elif isinstance(val, float):
                        col_type = "float"
                    elif isinstance(val, str):
                        col_type = "text"
                    break
            data_types[header] = col_type

        # Hitung empty cells dan duplicate rows
        empty_cells = 0
        seen_rows: set[tuple] = set()
        duplicate_rows = 0

        for row in data_rows:
            row_empty = 0
            row_tuple = tuple(str(c) if c is not None else "" for c in row)
            for cell in row:
                if cell is None or str(cell).strip() == "":
                    row_empty += 1
            empty_cells += row_empty
            if row_tuple in seen_rows:
                duplicate_rows += 1
            else:
                seen_rows.add(row_tuple)

        return ExcelSheetInfo(
            name=sheet_name,
            n_rows=len(data_rows),
            n_cols=n_cols,
            headers=headers,
            data_types=data_types,
            empty_cells=empty_cells,
            duplicate_rows=duplicate_rows,
        )

    def parse_to_dict(self, file_path: str | Path) -> dict[str, Any]:
        """Kembalikan hasil parse dalam bentuk dict (untuk integrasi API)."""
        result = self.parse(file_path)
        return {
            "file_path": result.file_path,
            "file_sha256": result.file_sha256,
            "n_sheets": result.n_sheets,
            "parser": result.parser,
            "error": result.error,
            "total_rows": result.total_rows,
            "total_empty_cells": result.total_empty_cells,
            "total_duplicate_rows": result.total_duplicate_rows,
            "sheets": [
                {
                    "name": s.name,
                    "n_rows": s.n_rows,
                    "n_cols": s.n_cols,
                    "headers": s.headers,
                    "data_types": s.data_types,
                    "empty_cells": s.empty_cells,
                    "duplicate_rows": s.duplicate_rows,
                }
                for s in result.sheets
            ],
        }


def parse_excel(file_path: str | Path) -> dict[str, Any]:
    """Fungsi pendek untuk parse Excel file."""
    parser = ExcelParser()
    return parser.parse_to_dict(file_path)
