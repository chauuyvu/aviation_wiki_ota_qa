"""
Stage A1: Crawled Airline Information Volume Profiler.

Measures exact empirical volume across all real crawled web pages in
data/raw/crawled/ (Vietjet Air & Sun PhuQuoc Airways), replacing the
"Available; volume to be measured" placeholder in the paper/report.

Chunking aligns strictly with scripts/chunk_to_postgres.py (advisor specification:
600 words per chunk, 100-word overlap) and also computes a 512-word reference
chunk count for standard RAG literature comparability.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ADVISOR_CHUNK_SIZE = 600
ADVISOR_CHUNK_OVERLAP = 100
REF_CHUNK_SIZE = 512
REF_CHUNK_OVERLAP = 64


def chunk_words(text: str, size: int = ADVISOR_CHUNK_SIZE, overlap: int = ADVISOR_CHUNK_OVERLAP) -> list[tuple[int, int, int, str]]:
    """
    Split text into overlapping word chunks (space-delimited words, matching
    scripts/chunk_to_postgres.py verbatim).
    Returns [(chunk_index, start_word, end_word, content), ...].
    """
    step = size - overlap
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    out: list[tuple[int, int, int, str]] = []
    s = 0
    while s == 0 or s + overlap < len(spans):
        e = min(s + size, len(spans))
        content = text[spans[s][0] : spans[e - 1][1]] if spans else ""
        out.append((len(out) + 1, s + 1, e, content))
        s += step
    return out


def _raw_source_size_bytes(txt_path: Path) -> int:
    """Measure paired raw .html or .json file size alongside extracted .txt."""
    for ext in (".html", ".json", ".pdf", ".md"):
        cand = txt_path.with_suffix(ext)
        if cand.exists():
            return cand.stat().st_size
    return txt_path.stat().st_size


def profile_crawled_corpus(
    sources_csv: Path | str = ROOT / "data" / "raw" / "crawled" / "sources.csv",
    out_dir: Path | str = ROOT / "results" / "paper1",
) -> dict[str, Any]:
    """Compute exact document, byte, character, word, and chunk volume statistics."""
    sources_path = Path(sources_csv)
    df_src = pd.read_csv(sources_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    doc_records: list[dict[str, Any]] = []
    all_chunks: list[dict[str, Any]] = []

    for _, row in df_src.iterrows():
        local_rel = str(row["local_file"]).strip()
        txt_path = ROOT / local_rel
        text = txt_path.read_text(encoding="utf-8") if txt_path.exists() else ""
        words = re.findall(r"\S+", text)
        n_words = len(words)
        n_chars = len(text)
        n_lines = len([ln for ln in text.splitlines() if ln.strip()])
        txt_bytes = txt_path.stat().st_size if txt_path.exists() else 0
        raw_bytes = _raw_source_size_bytes(txt_path) if txt_path.exists() else 0

        adv_chunks = chunk_words(text, ADVISOR_CHUNK_SIZE, ADVISOR_CHUNK_OVERLAP)
        ref_chunks = chunk_words(text, REF_CHUNK_SIZE, REF_CHUNK_OVERLAP)

        doc_records.append(
            {
                "doc_id": row["doc_id"],
                "airline": row["airline"],
                "category": row["category"],
                "title": row["title"],
                "language": row.get("language", "vi"),
                "raw_bytes": raw_bytes,
                "txt_bytes": txt_bytes,
                "chars": n_chars,
                "words": n_words,
                "non_empty_lines": n_lines,
                "chunks_600_100": len(adv_chunks),
                "chunks_512_64": len(ref_chunks),
            }
        )

        for c_idx, w_start, w_end, content in adv_chunks:
            all_chunks.append(
                {
                    "chunk_id": f"{row['doc_id']}_C{c_idx:03d}",
                    "doc_id": row["doc_id"],
                    "airline": row["airline"],
                    "category": row["category"],
                    "title": row["title"],
                    "source_url": row["source_url"],
                    "chunk_index": c_idx,
                    "start_word": w_start,
                    "end_word": w_end,
                    "word_count": w_end - w_start + 1 if content else 0,
                    "content": content,
                }
            )

    df_docs = pd.DataFrame(doc_records)

    # Aggregate by airline
    airline_rows = []
    for airline, grp in df_docs.groupby("airline"):
        airline_rows.append(
            {
                "airline": airline,
                "pages": int(len(grp)),
                "raw_size_kb": round(float(grp["raw_bytes"].sum()) / 1024.0, 2),
                "extracted_txt_kb": round(float(grp["txt_bytes"].sum()) / 1024.0, 2),
                "total_chars": int(grp["chars"].sum()),
                "total_words": int(grp["words"].sum()),
                "avg_words_per_page": round(float(grp["words"].mean()), 1),
                "median_words_per_page": round(float(grp["words"].median()), 1),
                "max_words_page": int(grp["words"].max()),
                "chunks_600w_100ov": int(grp["chunks_600_100"].sum()),
                "chunks_512w_64ov": int(grp["chunks_512_64"].sum()),
            }
        )

    # Add TOTAL row
    airline_rows.append(
        {
            "airline": "TOTAL",
            "pages": int(len(df_docs)),
            "raw_size_kb": round(float(df_docs["raw_bytes"].sum()) / 1024.0, 2),
            "extracted_txt_kb": round(float(df_docs["txt_bytes"].sum()) / 1024.0, 2),
            "total_chars": int(df_docs["chars"].sum()),
            "total_words": int(df_docs["words"].sum()),
            "avg_words_per_page": round(float(df_docs["words"].mean()), 1),
            "median_words_per_page": round(float(df_docs["words"].median()), 1),
            "max_words_page": int(df_docs["words"].max()),
            "chunks_600w_100ov": int(df_docs["chunks_600_100"].sum()),
            "chunks_512w_64ov": int(df_docs["chunks_512_64"].sum()),
        }
    )
    df_by_airline = pd.DataFrame(airline_rows)
    df_by_airline.to_csv(out / "crawl_volume_by_airline.csv", index=False)

    # Aggregate by (airline, category)
    df_by_cat = (
        df_docs.groupby(["airline", "category"], as_index=False)
        .agg(
            pages=("doc_id", "count"),
            total_words=("words", "sum"),
            chunks_600w_100ov=("chunks_600_100", "sum"),
            txt_kb=("txt_bytes", lambda s: round(float(s.sum()) / 1024.0, 2)),
        )
        .sort_values(["airline", "pages"], ascending=[True, False])
    )
    df_by_cat.to_csv(out / "crawl_volume_by_category.csv", index=False)

    # Also save chunks JSONL for reproducible Flat RAG baseline evaluation (Paper 1 & 2)
    chunks_path = ROOT / "data" / "wiki_pages" / "crawled_chunks_600w.json"
    chunks_path.parent.mkdir(parents=True, exist_ok=True)
    chunks_path.write_text(
        json.dumps(
            {
                "chunk_size_words": ADVISOR_CHUNK_SIZE,
                "chunk_overlap_words": ADVISOR_CHUNK_OVERLAP,
                "total_docs": int(len(df_docs)),
                "total_chunks": len(all_chunks),
                "chunks": all_chunks,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    summary = {
        "sources_csv": str(sources_path.relative_to(ROOT)).replace("\\", "/"),
        "chunking_spec": {
            "advisor_standard": {"chunk_size_words": ADVISOR_CHUNK_SIZE, "overlap_words": ADVISOR_CHUNK_OVERLAP},
            "literature_reference": {"chunk_size_words": REF_CHUNK_SIZE, "overlap_words": REF_CHUNK_OVERLAP},
        },
        "total_pages": int(len(df_docs)),
        "total_raw_size_mb": round(float(df_docs["raw_bytes"].sum()) / (1024.0 * 1024.0), 3),
        "total_extracted_txt_kb": round(float(df_docs["txt_bytes"].sum()) / 1024.0, 2),
        "total_chars": int(df_docs["chars"].sum()),
        "total_words": int(df_docs["words"].sum()),
        "total_chunks_600w_100ov": int(df_docs["chunks_600_100"].sum()),
        "total_chunks_512w_64ov": int(df_docs["chunks_512_64"].sum()),
        "by_airline": airline_rows,
    }
    (out / "crawl_volume_profile.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    res = profile_crawled_corpus()
    print("=== CRAWLED AIRLINE CORPUS VOLUME PROFILE (MEASURED) ===")
    df = pd.DataFrame(res["by_airline"])
    print(df.to_string(index=False))
