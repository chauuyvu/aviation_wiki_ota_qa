"""
Stage B Verification Script:
Tests all 4 Stage B modules end-to-end on the REAL 342-page Wiki KB + 100 REAL FAQs:
  1. Hybrid NLU accuracy on tricky comparative, colloquial, temporal & KG queries.
  2. Real Multilingual Dense Embedding (intfloat/multilingual-e5-small) + BM25Okapi.
  3. All 6 Retrieval Architectures (B2, B3, B4, A1, A2, Proposed) on 100 REAL VERBATIM FAQs.
  4. End-to-End Grounded Generation with [page_id] citations & 1-hop KG expansion demo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pipeline import SemanticAwareRAGPipeline
from src.retriever import AviationRetrievalSuite
from src.schema import AirlineCode, PolicyStatus
from src.taxonomy import AIRLINE_META


def _contextualize(airline: AirlineCode, question: str) -> str:
    q_low = question.lower()
    if any(s.lower() in q_low for s in AIRLINE_META[airline]["synonyms"]):
        return question
    return f"[{AIRLINE_META[airline]['name']}] {question}"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("Initializing SemanticAwareRAGPipeline (loading intfloat/multilingual-e5-small & caching 342 pages)...")
    pipe = SemanticAwareRAGPipeline()
    print(f"LLM backend active: {pipe.llm.backend} ({pipe.llm.model})\n")

    # 1) NLU + End-to-End Smoke Tests on tricky OTA scenarios
    tricky_queries = [
        ("Comparative Trap", "So với Vietjet Air, hạng Economy Classic của Sun PhuQuoc Airways được mang bao nhiêu kg hành lý ký gửi?"),
        ("Side-by-Side Compare", "So sánh hành lý xách tay hạng Eco của Vietjet và Economy Lite của Sun PhuQuoc Airways"),
        ("Colloquial + KG Liquid", "Đi Sun PhuQuoc vé rẻ nhất mang nước hoa 100ml và sạc dự phòng trong hành lý xách tay được không?"),
        ("Temporal Query", "Phụ thu quản trị chặng Nhật Bản của Vietjet Air giai đoạn tháng 8/2025 là bao nhiêu?"),
    ]

    print("=== [1] HYBRID NLU + END-TO-END GROUNDED RAG SMOKE TESTS ===")
    for label, q in tricky_queries:
        resp = pipe.answer(q, query_id=label, system_name=AviationRetrievalSuite.SYSTEM_PROPOSED, top_k=3)
        ent = resp.extracted_entities
        print(f"\n[{label}] Q: {q}")
        print(
            f"  NLU -> target={ent.target_airlines if ent else []}, other={ent.mentioned_other_airlines if ent else []}, "
            f"fares={ent.fare_classes if ent else []}, year={ent.ref_year if ent else ''}, intent={ent.intent.value if ent else ''}, kg={ent.needs_kg_expansion if ent else False}"
        )
        print(
            f"  Pruned={resp.pruned_candidate_count} (fb={resp.fallback_level}) | "
            f"Retrieved={[(n.page_id, n.source, round(n.score, 3)) for n in resp.retrieved_nodes]}"
        )
        print(f"  Cited={resp.cited_ids} | Abstained={resp.abstained} | Latency={resp.total_latency_ms:.1f}ms")
        print("  Answer preview:", resp.answer.splitlines()[0] if resp.answer else "")

    # 2) Benchmark all 6 Retrieval Systems on ALL 100 REAL VERBATIM FAQs
    df_faq = pd.read_csv(ROOT / "data" / "raw" / "faq" / "faq_100.csv")
    cases = []
    for _, row in df_faq.iterrows():
        airline = AirlineCode(str(row["airline"]).strip())
        q_ota = _contextualize(airline, str(row["question"]).strip())
        gt_ids = {x.strip() for x in str(row["related_record_ids"]).split(";") if x.strip()}
        cases.append((airline, q_ota, gt_ids))

    # Pre-encode all 100 queries once (shared fairly across all dense/hybrid systems)
    q_vecs = [pipe.embedder.encode_query(q) for _, q, _ in cases]

    print("\n=== [2] 6-SYSTEM REAL RETRIEVAL CHECK ON 100 REAL VERBATIM FAQs (E5-small + BM25) ===")
    rows = []
    for sys_name in AviationRetrievalSuite.ALL_SYSTEMS:
        h1, h3, h5, mrr, lats = [], [], [], [], []
        cross_err, sup_err, kg_exp_cnt = 0, 0, 0
        for (airline, q_ota, gt_ids), qv in zip(cases, q_vecs):
            out = pipe.retriever.retrieve(q_ota, system_name=sys_name, top_k=5, query_vec=qv)
            primary_ids = [n.page_id for n in out.nodes if n.source != "kg_1hop"]
            all_ids = [n.page_id for n in out.nodes]
            if any(n.source == "kg_1hop" for n in out.nodes):
                kg_exp_cnt += 1

            h1.append(1.0 if (primary_ids and primary_ids[0] in gt_ids) else 0.0)
            h3.append(1.0 if any(x in gt_ids for x in primary_ids[:3]) else 0.0)
            h5.append(1.0 if any(x in gt_ids for x in all_ids[:5]) else 0.0)
            rank = next((i + 1 for i, pid in enumerate(all_ids) if pid in gt_ids), None)
            mrr.append(1.0 / rank if rank else 0.0)
            lats.append(out.latency_ms)

            top1_page = pipe.store.pages_by_id[primary_ids[0]] if primary_ids else None
            if top1_page is None or top1_page.metadata.airline not in {airline, AirlineCode.CAAV_GENERAL}:
                cross_err += 1
            if top1_page is None or top1_page.metadata.status == PolicyStatus.SUPERSEDED:
                sup_err += 1

        rows.append(
            {
                "System": sys_name,
                "Hit@1": round(float(np.mean(h1)), 4),
                "Hit@3": round(float(np.mean(h3)), 4),
                "Hit@5": round(float(np.mean(h5)), 4),
                "MRR": round(float(np.mean(mrr)), 4),
                "Cross-Air Err (%)": round(100.0 * cross_err / len(cases), 2),
                "Superseded Err (%)": round(100.0 * sup_err / len(cases), 2),
                "KG Expanded (%)": round(100.0 * kg_exp_cnt / len(cases), 1),
                "Avg Lat (ms)": round(float(np.mean(lats)), 2),
            }
        )

    df_res = pd.DataFrame(rows)
    print(df_res.to_string(index=False))


if __name__ == "__main__":
    main()
