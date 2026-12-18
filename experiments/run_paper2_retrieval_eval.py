"""
Giai đoạn C2: đo NLU + Retrieval của 6 hệ thống trên benchmark 4 tier (data/benchmark/benchmark_queries.csv).

Quy ước đo (áp dụng giống nhau cho mọi hệ thống):
  - Phép đo chính: 96 câu có đáp án trong Wiki KB (56 FAQ + 40 challenge). 44 FAQ còn lại không có trang nào
    trong KB trả lời (gt là trang crawl) nên hệ nào cũng trượt; giữ trong file per-query với in_kb=False,
    dùng cho phép đo abstention ở C3.
  - Ngân sách 5 trang: baseline/ablation lấy top-5; Proposed lấy 3 trang + tối đa 2 trang KG (đúng cấu hình chạy
    thật trong SemanticAwareRAGPipeline.answer), nên Proposed không được lợi vì trả về nhiều trang hơn.
  - FAQ không nhắc tên hãng được thêm tiền tố "[Tên hãng]" như experiments/run_paper1_kb_eval.py.
  - P@1, R@3, R@5, MRR: so với gt_primary_ids. NDCG@5: so với gt_primary_ids + gt_kg_ids (nhị phân).
  - Cross-Airline Err: top-1 thuộc hãng không được hỏi (trang CAAV không tính lỗi).
  - Temporal Err: top-1 không có hiệu lực tại ngày được hỏi (ref_date trong notes, mặc định 2026-12-15).
  - Multi-Hop Coverage (chỉ Tier 4): 5 trang có đủ mọi gt_primary_ids và gt_kg_ids.
  - Latency không gồm bước encode câu hỏi (dùng chung cho mọi hệ).
Không chỉnh alpha, tau_kg hay từ khóa NLU theo kết quả ở đây.
"""

from __future__ import annotations

import csv
import math
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.run_paper1_kb_eval import _contextualize_faq_query  # noqa: E402
from src.nlu import DEFAULT_REFERENCE_DATE  # noqa: E402
from src.pipeline import SemanticAwareRAGPipeline  # noqa: E402
from src.retriever import AviationRetrievalSuite as Suite  # noqa: E402
from src.schema import AirlineCode, BenchmarkQuery, NLUMetrics, QueryTier, RetrievalMetrics  # noqa: E402

BENCH = ROOT / "data" / "benchmark" / "benchmark_queries.csv"
OUT = ROOT / "results" / "paper2"
LIST_COLS = ("gt_primary_ids", "gt_kg_ids", "gt_airlines", "gt_services", "gt_fare_classes", "gt_key_facts")
BUDGET, N_BOOT, SEED = 5, 10_000, 42


def load_benchmark() -> list[tuple[BenchmarkQuery, date]]:
    out = []
    with BENCH.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            q = BenchmarkQuery.model_validate({**r, **{c: [x for x in r[c].split(";") if x] for c in LIST_COLS}})
            m = re.search(r"ref_date=(\d{4}-\d{2}-\d{2})", q.notes)
            out.append((q, date.fromisoformat(m.group(1)) if m else DEFAULT_REFERENCE_DATE))
    return out


def rank_metrics(ids: list[str], primary: set[str], kg: set[str]) -> dict[str, float]:
    ids, rel = ids[:BUDGET], primary | kg
    rank = next((i for i, x in enumerate(ids, 1) if x in primary), None)
    dcg = sum(1 / math.log2(i + 1) for i, x in enumerate(ids, 1) if x in rel)
    return {
        "precision_at_1": float(bool(ids) and ids[0] in primary),
        "recall_at_3": len(primary & set(ids[:3])) / len(primary),
        "recall_at_5": len(primary & set(ids)) / len(primary),
        "mrr": 1 / rank if rank else 0.0,
        "ndcg_at_5": dcg / sum(1 / math.log2(i + 1) for i in range(1, min(len(rel), BUDGET) + 1)),
        "multihop": float(rel <= set(ids)) if kg else math.nan,
    }


def micro_f1(pairs: list[tuple[set, set]]) -> float:
    tp = sum(len(p & g) for p, g in pairs)
    total = sum(len(p) + len(g) for p, g in pairs)
    return 2 * tp / total if total else math.nan


def paired_test(diff: np.ndarray, rng: np.random.Generator) -> dict[str, float]:
    """Chênh lệch trung bình, CI 95% + p hai phía (paired bootstrap), p Wilcoxon signed-rank."""
    boots = diff[rng.integers(0, len(diff), (N_BOOT, len(diff)))].mean(axis=1)
    tail = min((boots <= 0).sum(), (boots >= 0).sum())
    return {
        "mean_diff": diff.mean(), "ci95_low": np.percentile(boots, 2.5), "ci95_high": np.percentile(boots, 97.5),
        "p_bootstrap": min(1.0, 2 * (tail + 1) / (N_BOOT + 1)),
        "p_wilcoxon": wilcoxon(diff).pvalue if diff.any() else 1.0,
        "n_better": int((diff > 0).sum()), "n_worse": int((diff < 0).sum()),
    }


def self_check() -> None:
    m = rank_metrics(["x", "a", "k"], {"a", "b"}, {"k"})
    assert (m["precision_at_1"], m["recall_at_3"], m["mrr"], m["multihop"]) == (0.0, 0.5, 0.5, 0.0)
    assert rank_metrics(["a", "k"], {"a"}, {"k"})["ndcg_at_5"] == 1.0 == rank_metrics(["a", "k"], {"a"}, {"k"})["multihop"]
    assert rank_metrics(["x"] * 5 + ["a"], {"a"}, set())["mrr"] == 0.0  # ngoài ngân sách 5 trang không được tính
    assert micro_f1([({1}, {1, 2}), (set(), set())]) == 2 / 3
    rng = np.random.default_rng(0)
    assert paired_test(np.ones(30), rng)["p_bootstrap"] < 0.01 and paired_test(np.zeros(30), rng)["p_bootstrap"] == 1.0


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    self_check()
    pipe = SemanticAwareRAGPipeline()
    pages, suite = pipe.store.pages_by_id, pipe.retriever

    cases = []
    for q, ref in load_benchmark():
        is_faq = q.qid.startswith("BQ_FAQ")
        text = _contextualize_faq_query(q.gt_airlines[0], q.query) if is_faq else q.query
        cases.append((q, ref, text, "FAQ" if is_faq else "Challenge", all(i in pages for i in q.gt_primary_ids)))
    vecs = [pipe.embedder.encode_query(c[2]) for c in cases]

    # --- NLU ---------------------------------------------------------------
    nlu_rows, preds = [], [suite.nlu.extract(c[2]) for c in cases]
    dated = [(q, d) for (q, *_), (_, d) in zip(cases, preds) if "ref_date=" in q.notes]
    for group in ("All", "FAQ", "Challenge"):
        sel = [(c[0], e) for c, (e, _) in zip(cases, preds) if group in ("All", c[3])]
        m = NLUMetrics(
            airline_f1=micro_f1([(set(e.target_airlines), set(q.gt_airlines)) for q, e in sel]),
            service_f1=micro_f1([(set(e.services), set(q.gt_services)) for q, e in sel]),
            fare_f1=micro_f1([(set(e.fare_classes), set(q.gt_fare_classes)) for q, e in sel]),
            temporal_accuracy=float(np.mean([e.ref_year == q.ref_year for q, e in sel])),
            intent_accuracy=float(np.mean([e.intent == q.gt_intent for q, e in sel])),
        )
        nlu_rows.append({"scope": group, "n": len(sel), **m.model_dump()})
    # Riêng các câu có mốc thời gian: ngày NLU trích được có rơi vào khoảng hiệu lực của trang đáp án không
    date_ok = sum(d is not None and pages[q.gt_primary_ids[0]].metadata.temporal.contains_date(d) for q, d in dated)

    # --- Retrieval ---------------------------------------------------------
    per_query = []
    for system in Suite.ALL_SYSTEMS:
        top_k = 3 if system == Suite.SYSTEM_PROPOSED else BUDGET
        suite.retrieve(cases[0][2], system, top_k=top_k, query_vec=vecs[0])  # làm nóng, không tính giờ
        for (q, ref, text, group, in_kb), vec in zip(cases, vecs):
            out = suite.retrieve(text, system, top_k=top_k, query_vec=vec)
            ids = [n.page_id for n in out.nodes]
            top1 = pages[ids[0]].metadata if ids else None
            per_query.append({
                "system": system, "qid": q.qid, "tier": q.tier.value, "group": group, "in_kb": in_kb,
                **rank_metrics(ids, set(q.gt_primary_ids), set(q.gt_kg_ids)),
                "cross_airline_err": float(top1 is None or top1.airline not in {*q.gt_airlines, AirlineCode.CAAV_GENERAL}),
                "temporal_err": float(top1 is None or not top1.temporal.contains_date(ref)),
                "latency_ms": out.latency_ms, "retrieved": ";".join(ids),
            })
    pq = pd.DataFrame(per_query)
    main_set = pq[pq.in_kb]

    scopes = {"All": main_set, "FAQ": main_set[main_set.group == "FAQ"], "Challenge": main_set[main_set.group == "Challenge"],
              **{t.value: main_set[main_set.tier == t.value] for t in QueryTier}}
    rows = []
    for scope, df in scopes.items():
        for system in Suite.ALL_SYSTEMS:
            g = df[df.system == system]
            m = RetrievalMetrics(
                **{c: g[c].mean() for c in ("precision_at_1", "recall_at_3", "recall_at_5", "mrr", "ndcg_at_5")},
                cross_airline_error_pct=100 * g.cross_airline_err.mean(), temporal_error_pct=100 * g.temporal_err.mean(),
                multihop_coverage_pct=100 * g.multihop.mean(), avg_retrieval_latency_ms=g.latency_ms.mean(),
            )
            rows.append({"scope": scope, "n": len(g), "system": system, **m.model_dump()})
    summary = pd.DataFrame(rows)

    # --- Kiểm định thống kê: Proposed so với từng hệ ------------------------
    rng, sig = np.random.default_rng(SEED), []
    for scope in ("All", "FAQ", "Challenge"):
        for metric in ("precision_at_1", "recall_at_3", "mrr", "ndcg_at_5", "cross_airline_err", "temporal_err"):
            wide = scopes[scope].pivot(index="qid", columns="system", values=metric)
            for other in Suite.ALL_SYSTEMS[:-1]:
                res = paired_test((wide[Suite.SYSTEM_PROPOSED] - wide[other]).to_numpy(), rng)
                sig.append({"scope": scope, "metric": metric, "proposed_vs": other, **res,
                            "significant_p01": max(res["p_bootstrap"], res["p_wilcoxon"]) < 0.01})

    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in (("nlu_metrics", pd.DataFrame(nlu_rows)), ("retrieval_summary", summary),
                     ("retrieval_significance", pd.DataFrame(sig)), ("retrieval_per_query", pq)):
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig", float_format="%.6f")

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(pd.DataFrame(nlu_rows).round(3).to_string(index=False))
    print(f"Câu có mốc thời gian: NLU trích đúng ngày trong khoảng hiệu lực {date_ok}/{len(dated)}\n")
    print(summary.round(3).to_string(index=False))
    print("\n", pd.DataFrame(sig).query("scope != 'FAQ'").round(4).to_string(index=False))


if __name__ == "__main__":
    main()
