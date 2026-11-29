"""SMART-06 — Data Intelligence.

Modul analis data deterministik untuk ASN. Tidak menggunakan LLM untuk
perhitungan; LLM hanya digunakan untuk memahami permintaan dan menjelaskan
hasil (jika tersedia). Semua perhitungan dilakukan melalui analytical tools
yang deterministik.

Input yang didukung: CSV, Excel (XLSX), JSON.
Keluaran: profiling, cleaning, missing value, duplicate, deskriptif statistik,
analisis tren, analisis komparatif, identifikasi anomali, analisis kinerja
pelayanan, visualisasi (ringkasan teks), laporan.

Semua output mencantumkan sumber data, metode, periode, dan keterbatasan.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


class DataIntelligenceEngine:
    """Engine analis data deterministik."""

    def __init__(self, work_dir: str = "data_intelligence_work"):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def load(self, file_path: str) -> pd.DataFrame:
        """Muat berkas data ke DataFrame.

        Mendukung: .csv, .xlsx, .xls, .json.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Berkas tidak ditemukan: {file_path}")

        suffix = path.suffix.lower()
        if suffix == ".csv":
            df = pd.read_csv(path)
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        elif suffix == ".json":
            df = pd.read_json(path)
        else:
            raise ValueError(f"Format berkas tidak didukung: {suffix}")

        # Simpan salinan mentah untuk audit trail.
        raw_path = self.work_dir / (path.stem + "_raw_copy" + suffix)
        if not raw_path.exists():
            import shutil

            shutil.copy2(path, raw_path)

        return df

    # ------------------------------------------------------------------
    # Profiling
    # ------------------------------------------------------------------

    def profile(self, df: pd.DataFrame) -> dict[str, Any]:
        """Data profiling: bentuk, tipe data, missing, duplicate, unik."""
        report: dict[str, Any] = {}
        report["rows"] = int(df.shape[0])
        report["columns"] = int(df.shape[1])
        report["column_names"] = df.columns.tolist()
        report["dtypes"] = {c: str(t) for c, t in df.dtypes.items()}

        missing = df.isnull().sum()
        report["missing_values"] = {
            c: int(v) for c, v in missing.items() if int(v) > 0
        }
        report["missing_total"] = int(missing.sum())

        duplicates = int(df.duplicated().sum())
        report["duplicate_rows"] = duplicates

        report["unique_counts"] = {c: int(df[c].nunique()) for c in df.columns}

        # Statistik deskriptif untuk kolom numerik.
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        report["numeric_columns"] = numeric_cols
        if numeric_cols:
            desc = df[numeric_cols].describe()
            report["descriptive_statistics"] = {
                c: {
                    "count": float(desc.loc["count", c]),
                    "mean": float(desc.loc["mean", c]),
                    "std": float(desc.loc["std", c]),
                    "min": float(desc.loc["min", c]),
                    "25%": float(desc.loc["25%", c]),
                    "50%": float(desc.loc["50%", c]),
                    "75%": float(desc.loc["75%", c]),
                    "max": float(desc.loc["max", c]),
                }
                for c in numeric_cols
            }

        report["generated_at"] = datetime.now().isoformat()
        return report

    # ------------------------------------------------------------------
    # Cleaning
    # ------------------------------------------------------------------

    def clean(self, df: pd.DataFrame, drop_duplicates: bool = True,
              fill_missing_numeric: str = "mean") -> pd.DataFrame:
        """Data cleaning deterministik.

        - Menghapus baris duplikat (opsional).
        - Mengisi missing value numerik dengan mean/median (opsional).
        Tidak menghapus data tanpa catatan.
        """
        cleaned = df.copy()
        report: dict[str, Any] = {
            "before_rows": int(cleaned.shape[0]),
            "before_cols": int(cleaned.shape[0]),
        }

        if drop_duplicates:
            before = len(cleaned)
            cleaned = cleaned.drop_duplicates()
            report["duplicates_removed"] = int(before - len(cleaned))

        if fill_missing_numeric in {"mean", "median"}:
            numeric_cols = cleaned.select_dtypes(include="number").columns
            for c in numeric_cols:
                missing_before = int(cleaned[c].isnull().sum())
                if missing_before > 0:
                    val = cleaned[c].mean() if fill_missing_numeric == "mean" else cleaned[c].median()
                    cleaned[c] = cleaned[c].fillna(val)
                    report[f"{c}_filled"] = missing_before

        report["after_rows"] = int(cleaned.shape[0])
        report["after_cols"] = int(cleaned.shape[1])
        report["cleaning_method"] = {
            "drop_duplicates": drop_duplicates,
            "fill_missing_numeric": fill_missing_numeric,
        }
        # Simpan laporan cleaning.
        clean_report_path = self.work_dir / "cleaning_report.json"
        clean_report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return cleaned

    # ------------------------------------------------------------------
    # Descriptive / Trend / Comparative / Anomaly
    # ------------------------------------------------------------------

    def trend(self, df: pd.DataFrame, date_col: str, value_col: str) -> dict[str, Any]:
        """Analisis tren: nilai per periode dan persentase perubahan."""
        if date_col not in df.columns or value_col not in df.columns:
            return {"error": "Kolom tanggal atau nilai tidak ditemukan."}

        d = df.copy()
        d[date_col] = pd.to_datetime(d[date_col], errors="coerce")
        d = d.dropna(subset=[date_col, value_col])
        d = d.sort_values(date_col)

        if len(d) == 0:
            return {"error": "Tidak ada data valid untuk analisis tren."}

        grouped = d.groupby(d[date_col].dt.to_period("M"))[value_col].agg(["sum", "mean", "count"])
        grouped.index = grouped.index.astype(str)

        first_val = float(grouped["sum"].iloc[0])
        last_val = float(grouped["sum"].iloc[-1])
        pct_change = ((last_val - first_val) / first_val * 100) if first_val != 0 else 0.0

        return {
            "periods": grouped.to_dict(),
            "first_period": str(grouped.index[0]),
            "last_period": str(grouped.index[-1]),
            "first_total": first_val,
            "last_total": last_val,
            "percent_change": round(pct_change, 2),
            "trend_direction": "naik" if pct_change > 0 else ("turun" if pct_change < 0 else "stabil"),
        }

    def comparative(self, df: pd.DataFrame, group_col: str,
                    value_col: str) -> dict[str, Any]:
        """Analisis komparatif: agregasi nilai per grup."""
        if group_col not in df.columns or value_col not in df.columns:
            return {"error": "Kolom grup atau nilai tidak ditemukan."}

        d = df.dropna(subset=[group_col, value_col])
        if len(d) == 0:
            return {"error": "Tidak ada data valid untuk analisis komparatif."}

        agg = d.groupby(group_col)[value_col].agg(["sum", "mean", "count", "min", "max"])
        agg = agg.sort_values("sum", ascending=False)

        total = float(d[value_col].sum())
        groups = []
        for name, row in agg.iterrows():
            val = float(row["sum"])
            groups.append({
                "group": str(name),
                "sum": val,
                "mean": float(row["mean"]),
                "count": int(row["count"]),
                "min": float(row["min"]),
                "max": float(row["max"]),
                "percent_of_total": round(val / total * 100, 2) if total != 0 else 0.0,
            })

        return {
            "group_column": group_col,
            "value_column": value_col,
            "total": total,
            "groups": groups,
            "top_group": groups[0]["group"] if groups else None,
        }

    def anomaly(self, df: pd.DataFrame, value_col: str,
                method: str = "zscore", threshold: float = 3.0) -> dict[str, Any]:
        """Identifikasi anomali dengan Z-score atau IQR.

        Hanya pada kolom numerik.
        """
        if value_col not in df.columns:
            return {"error": "Kolom nilai tidak ditemukan."}

        d = df.dropna(subset=[value_col]).copy()
        if len(d) == 0:
            return {"error": "Tidak ada data valid untuk deteksi anomali."}

        values = d[value_col].astype(float)
        mean = float(values.mean())
        std = float(values.std())

        anomalies: list[dict[str, Any]] = []
        if method == "zscore":
            if std == 0:
                return {"anomalies": [], "method": "zscore", "threshold": threshold,
                        "note": "Standar deviasi nol, tidak ada anomali."}
            z_scores = (values - mean) / std
            anomaly_mask = z_scores.abs() > threshold
        elif method == "iqr":
            q1 = float(values.quantile(0.25))
            q3 = float(values.quantile(0.75))
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            anomaly_mask = (values < lower) | (values > upper)
        else:
            return {"error": "Metode tidak didukung. Gunakan 'zscore' atau 'iqr'."}

        anomaly_indices = d.index[anomaly_mask]
        for idx in anomaly_indices:
            anomalies.append({
                "index": int(idx),
                "value": float(values.loc[idx]),
                "z_score": round(float((values.loc[idx] - mean) / std), 3) if std != 0 else None,
            })

        return {
            "method": method,
            "threshold": threshold,
            "mean": mean,
            "std": std,
            "anomaly_count": len(anomalies),
            "anomalies": anomalies[:50],
        }

    # ------------------------------------------------------------------
    # Service performance analysis (contoh use case ASN)
    # ------------------------------------------------------------------

    def service_performance(self, df: pd.DataFrame,
                            service_col: str, date_col: str,
                            duration_col: str) -> dict[str, Any]:
        """Analisis kinerja pelayanan per layanan.

        Memerlukan kolom: layanan, tanggal, durasi (menit).
        """
        for c in [service_col, date_col, duration_col]:
            if c not in df.columns:
                return {"error": f"Kolom {c} tidak ditemukan."}

        d = df.copy()
        d[date_col] = pd.to_datetime(d[date_col], errors="coerce")
        d = d.dropna(subset=[service_col, date_col, duration_col])
        if len(d) == 0:
            return {"error": "Tidak ada data valid untuk analisis kinerja pelayanan."}

        d[duration_col] = pd.to_numeric(d[duration_col], errors="coerce")
        d = d.dropna(subset=[duration_col])

        grouped = d.groupby(service_col)[duration_col].agg(
            total_pelayanan="count",
            rata_rata_durasi="mean",
            durasi_min="min",
            durasi_maks="max",
            total_durasi="sum",
        ).sort_values("total_pelayanan", ascending=False)

        result = {
            "service_column": service_col,
            "date_column": date_col,
            "duration_column": duration_col,
            "period_start": str(d[date_col].min().date()),
            "period_end": str(d[date_col].max().date()),
            "total_transactions": int(duration_col and len(d)),
            "services": [],
        }

        for name, row in grouped.iterrows():
            result["services"].append({
                "service": str(name),
                "total_transactions": int(row["total_pelayanan"]),
                "avg_duration_minutes": round(float(row["rata_rata_durasi"]), 2),
                "min_duration_minutes": round(float(row["durasi_min"]), 2),
                "max_duration_minutes": round(float(row["durasi_maks"]), 2),
                "total_duration_minutes": round(float(row["total_durasi"]), 2),
            })

        return result

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------

    def generate_report(self, df: pd.DataFrame, source_file: str) -> dict[str, Any]:
        """Hasilkan laporan analisis lengkap."""
        return {
            "source_file": source_file,
            "generated_at": datetime.now().isoformat(),
            "method": "deterministic_analytics",
            "llm_used": False,
            "profiling": self.profile(df),
            "data_shape": {"rows": int(df.shape[0]), "columns": int(df.shape[1])},
        }

    def save_report(self, report: dict[str, Any], name: str) -> str:
        out = self.work_dir / (name + ".json")
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return str(out)


def run_sample_analysis() -> dict[str, Any]:
    """Contoh analisis dengan data sintetik agrégat (tidak data pribadi)."""
    engine = DataIntelligenceEngine()
    import numpy as np
    np.random.seed(42)
    n = 100
    df = pd.DataFrame({
        "tanggal": pd.date_range("2024-01-01", periods=n, freq="D"),
        "layanan": np.random.choice(["KTP-el", "KK", "AKLA", "Pindah"], n),
        "durasi_menit": np.random.randint(5, 60, n),
        "biaya": np.random.randint(0, 100000, n),
        "status": np.random.choice(["Selesai", "Proses", "Ditolak"], n),
    })
    profile = engine.profile(df)
    trend = engine.trend(df, "tanggal", "durasi_menit")
    comp = engine.comparative(df, "layanan", "durasi_menit")
    anom = engine.anomaly(df, "durasi_menit")
    svc = engine.service_performance(df, "layanan", "tanggal", "durasi_menit")
    report = {
        "profile": profile,
        "trend": trend,
        "comparative": comp,
        "anomaly": anom,
        "service_performance": svc,
    }
    path = engine.save_report(report, "sample_analysis_report")
    return {"report_path": path, "summary": report}
