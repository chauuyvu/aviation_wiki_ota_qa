"""
Paper 1 Evaluation Script (REAL DATA — Stage A3):
Aviation Wiki-Based Semantic Knowledge Model for Vietjet Air & Sun PhuQuoc Airways.

Executes and records:
  1. Crawled Airline Corpus Volume Profiling (146 real pages -> 376 chunks, 600w/100w).
  2. Real Aviation Wiki KB Build (332 airline policies + 10 CAAV = 342 validated Wiki pages)
     + merged 100 verbatim FAQ benchmark (data/raw/faq/faq_100.csv).
  3. Automated KB Integrity & Consistency Audit (schema, referential, temporal chains,
     Infobox coverage, Semantic Tree validity).
  4. Structural Statistics of the 5-level Semantic Tree (C1) & Wiki-Induced KG (C2).
  5. OTA Policy Maintenance Locality Analysis on real shared CAAV & carrier hub rules.
  6. Real-World Knowledge Resolution Evaluation on ALL 100 REAL VERBATIM FAQs
     (50 Vietjet Air + 50 Sun PhuQuoc Airways — zero synthetic queries!).
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingest.build_real_wiki_kb import save_real_wiki_kb
from src.ingest.volume_profiler import profile_crawled_corpus
from src.schema import AirlineCode, PolicyStatus
from src.taxonomy import AIRLINE_META
from src.wiki_store import AviationWikiStore

REFERENCE_DATE = date(2026, 12, 15)


def _contextualize_faq_query(airline_code: AirlineCode, question: str) -> str:
    """
    In an OTA system, a customer asking a carrier-specific FAQ either names the
    airline or queries within the carrier's booking context. Only prepend the
    carrier name if the verbatim FAQ question omits it.
    """
    q_low = question.lower()
    syns = [s.lower() for s in AIRLINE_META[airline_code]["synonyms"]]
    if any(s in q_low for s in syns):
        return question
    return f"[{AIRLINE_META[airline_code]['name']}] {question}"


def evaluate_on_real_faqs(store: AviationWikiStore, df_faq: pd.DataFrame) -> pd.DataFrame:
    """
    Evaluate knowledge organization models on ALL 100 real verbatim FAQs
    (50 Vietjet Air + 50 Sun PhuQuoc Airways) against their official ground-truth
    related_record_ids.
    """
    pages = store.pages
    page_index = {p.page_id: i for i, p in enumerate(pages)}

    # Load 376 real crawled chunks for carrier-level Cross-Airline Error baseline
    chunks_raw = json.loads((ROOT / "data" / "wiki_pages" / "crawled_chunks_600w.json").read_text(encoding="utf-8"))
    chunks = chunks_raw["chunks"]
    chunk_vec = TfidfVectorizer(ngram_range=(1, 2))
    chunk_mat = chunk_vec.fit_transform([f"{c['title']}. {c['content']}" for c in chunks])

    flat_vec = TfidfVectorizer(ngram_range=(1, 2))
    flat_mat = flat_vec.fit_transform([p.to_flat_text() for p in pages])

    wiki_vec = TfidfVectorizer(ngram_range=(1, 2))
    wiki_mat = wiki_vec.fit_transform([p.to_contextual_text() for p in pages])

    cases: list[dict[str, Any]] = []
    for _, row in df_faq.iterrows():
        airline = AirlineCode(str(row["airline"]).strip())
        q_raw = str(row["question"]).strip()
        q_ota = _contextualize_faq_query(airline, q_raw)
        gt_ids = [x.strip() for x in str(row["related_record_ids"]).split(";") if x.strip()]
        cases.append(
            {
                "faq_id": row["faq_id"],
                "airline": airline,
                "query": q_ota,
                "gt_ids": set(gt_ids),
            }
        )

    # 1) Measure Cross-Airline Error on Flat Crawled Chunks (376 chunks, 600w/100w)
    chunk_cross_err = 0
    chunk_lats = []
    for c in cases:
        t0 = time.perf_counter()
        sims = cosine_similarity(chunk_vec.transform([c["query"]]), chunk_mat)[0]
        top_i = int(np.argmax(sims))
        chunk_lats.append((time.perf_counter() - t0) * 1000.0)
        if chunks[top_i]["airline"] != c["airline"].value:
            chunk_cross_err += 1

    def run_flat_policies(query: str, top_k: int = 5):
        t0 = time.perf_counter()
        sims = cosine_similarity(flat_vec.transform([query]), flat_mat)[0]
        top_idx = np.argsort(sims)[::-1][:top_k]
        return [pages[i] for i in top_idx], 0, (time.perf_counter() - t0) * 1000.0

    def run_wiki_flat(query: str, top_k: int = 5):
        t0 = time.perf_counter()
        sims = cosine_similarity(wiki_vec.transform([query]), wiki_mat)[0]
        top_idx = np.argsort(sims)[::-1][:top_k]
        return [pages[i] for i in top_idx], 0, (time.perf_counter() - t0) * 1000.0

    def run_semantic_tree_wiki(query: str, top_k: int = 5):
        t0 = time.perf_counter()
        resolved = store.resolve_redirects(query)
        # Prune strictly by carrier + active temporal validity (keep all carrier services/fares so multi-topic FAQs don't over-prune)
        pruned = store.tree.prune(
            airlines=resolved["airlines"],
            services=[],
            fare_classes=resolved["fare_classes"],
            ref_date=REFERENCE_DATE,
            include_caav=True,
            include_auxiliary=True,
            active_only=True,
        )
        cand_pages = pruned.pages
        cand_indices = [page_index[p.page_id] for p in cand_pages]
        sims = cosine_similarity(wiki_vec.transform([query]), wiki_mat[cand_indices])[0]

        # Soft taxonomic boost when resolved service domain matches candidate node
        resolved_svcs = set(resolved["services"])
        if resolved_svcs:
            boosts = np.array([0.08 if p.metadata.service in resolved_svcs else 0.0 for p in cand_pages])
            scores = sims + boosts
        else:
            scores = sims

        order = np.argsort(scores)[::-1][:top_k]
        res = [cand_pages[i] for i in order]
        aux_reached = len(store.get_1hop_neighbors(res[0].page_id, ref_year=REFERENCE_DATE.year)) if res else 0
        return res, aux_reached, (time.perf_counter() - t0) * 1000.0

    rows: list[dict[str, Any]] = [
        {
            "Knowledge Model": "Flat Crawled Chunks (376 chunks, 600w/100w)",
            "Hit@1": None,
            "Hit@3": None,
            "Hit@5": None,
            "MRR": None,
            "Cross-Airline Err (%)": round(100.0 * chunk_cross_err / len(cases), 2),
            "Superseded Err (%)": None,
            "1-Hop KG Reachability (%)": 0.0,
            "Avg Latency (ms)": round(float(np.mean(chunk_lats)), 3),
        }
    ]

    models = [
        ("Flat Policy Document Store (342 records)", run_flat_policies),
        ("Wiki-Enriched Flat Store (C2 Only)", run_wiki_flat),
        ("Aviation Semantic Tree + Wiki Model (C1+C2)", run_semantic_tree_wiki),
    ]

    for name, fn in models:
        h1_list, h3_list, h5_list, mrr_list, lat_list = [], [], [], [], []
        cross_err, sup_err, reach_hits = 0, 0, 0
        for c in cases:
            docs, aux_reached, lat = fn(c["query"], top_k=5)
            ids = [d.page_id for d in docs]
            gt = c["gt_ids"]

            h1_list.append(1.0 if (ids and ids[0] in gt) else 0.0)
            h3_list.append(1.0 if any(x in gt for x in ids[:3]) else 0.0)
            h5_list.append(1.0 if any(x in gt for x in ids[:5]) else 0.0)
            first_rank = next((idx + 1 for idx, pid in enumerate(ids) if pid in gt), None)
            mrr_list.append(1.0 / first_rank if first_rank else 0.0)
            lat_list.append(lat)

            top1 = docs[0] if docs else None
            if top1 is None or (top1.metadata.airline not in {c["airline"], AirlineCode.CAAV_GENERAL}):
                cross_err += 1
            if top1 is None or top1.metadata.status == PolicyStatus.SUPERSEDED:
                sup_err += 1
            if aux_reached > 0:
                reach_hits += 1

        rows.append(
            {
                "Knowledge Model": name,
                "Hit@1": round(float(np.mean(h1_list)), 4),
                "Hit@3": round(float(np.mean(h3_list)), 4),
                "Hit@5": round(float(np.mean(h5_list)), 4),
                "MRR": round(float(np.mean(mrr_list)), 4),
                "Cross-Airline Err (%)": round(100.0 * cross_err / len(cases), 2),
                "Superseded Err (%)": round(100.0 * sup_err / len(cases), 2),
                "1-Hop KG Reachability (%)": round(100.0 * reach_hits / len(cases), 2),
                "Avg Latency (ms)": round(float(np.mean(lat_list)), 3),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    out_dir = ROOT / "results" / "paper1"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Profile crawled corpus volume (146 real pages -> 376 chunks)
    crawl_profile = profile_crawled_corpus(out_dir=out_dir)

    # 2) Build & persist REAL 342-page Wiki KB + merged 100-FAQ dataset
    _, df_faq = save_real_wiki_kb()

    # 3) Reload via AviationWikiStore (verifies full JSON serialization round-trip)
    store = AviationWikiStore.from_json(ROOT / "data" / "wiki_pages" / "aviation_wiki_kb_real.json")

    # 4) Automated KB Consistency Audit
    val_report = store.validate_kb()
    (out_dir / "validation_report.json").write_text(
        json.dumps(val_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 5) Tree, KG & Maintenance Locality Stats
    tree_stats = store.tree.summary_stats()
    kg_stats = store.kg_stats()
    maint_stats = store.maintenance_impact_analysis()
    kb_stats = {
        "dataset_scope": "REAL DATA: Vietjet Air (147) + Sun PhuQuoc Airways (185) + CAAV (10) = 342 Wiki pages | 146 crawled pages (376 chunks) | 100 real FAQs",
        "crawled_volume_summary": {
            "total_pages": crawl_profile["total_pages"],
            "total_raw_size_mb": crawl_profile["total_raw_size_mb"],
            "total_extracted_txt_kb": crawl_profile["total_extracted_txt_kb"],
            "total_words": crawl_profile["total_words"],
            "total_chunks_600w_100ov": crawl_profile["total_chunks_600w_100ov"],
            "total_chunks_512w_64ov": crawl_profile["total_chunks_512w_64ov"],
        },
        "semantic_tree": tree_stats,
        "lightweight_kg": kg_stats,
        "ota_maintenance_locality": maint_stats,
    }
    (out_dir / "kb_stats.json").write_text(
        json.dumps(kb_stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    rel_df = pd.DataFrame(
        [{"Relation Type": k, "Edge Count": v} for k, v in kg_stats["edges_by_relation"].items()]
    )
    rel_df.to_csv(out_dir / "paper1_kg_relations.csv", index=False)

    # 6) Evaluate Knowledge Resolution on 100 REAL VERBATIM FAQs
    res_df = evaluate_on_real_faqs(store, df_faq)
    res_df.to_csv(out_dir / "paper1_resolution_comparison.csv", index=False)

    print("=== [1] CRAWLED CORPUS VOLUME (MEASURED — 146 REAL PAGES) ===")
    print(pd.DataFrame(crawl_profile["by_airline"]).to_string(index=False))

    print("\n=== [2] REAL KB INTEGRITY & CONSISTENCY VALIDATION (342 PAGES) ===")
    print(json.dumps(val_report, ensure_ascii=False, indent=2))

    print("\n=== [3] AVIATION SEMANTIC TREE (C1) & LIGHTWEIGHT KG (C2) STATS ===")
    print(f"Total Wiki Pages     : {len(store.pages)} (Active: {val_report['active_pages']}, Superseded: {val_report['superseded_pages']})")
    print(f"Semantic Tree Nodes  : {tree_stats['total_tree_nodes']} | Depth: {tree_stats['depth']} | Valid Tree: {tree_stats['is_valid_tree']}")
    print(f"Nodes by Level       : {tree_stats['nodes_by_level']}")
    print(f"Hierarchical Edges   : {tree_stats['hierarchical_edges']} | Avg Branching Factor: {tree_stats['avg_branching_factor']}")
    print(f"KG Semantic Edges    : {kg_stats['kg_semantic_edges']} | Unified Graph Edges: {kg_stats['unified_graph_total_edges']}")
    print(f"KG Avg Out-Degree    : {kg_stats['avg_out_degree']} | Density: {kg_stats['simple_graph_density']} | Unified WCC: {kg_stats['unified_graph_wcc']}")
    print("\nEdges by Relation Type:")
    print(rel_df.to_string(index=False))

    print("\n=== [4] OTA POLICY MAINTENANCE LOCALITY (REAL DATA) ===")
    print(json.dumps(maint_stats, ensure_ascii=False, indent=2))

    print("\n=== [5] REAL-WORLD FAQ KNOWLEDGE RESOLUTION (N = 100 VERBATIM FAQs: 50 VJ + 50 SPA) ===")
    print(res_df.to_string(index=False))

    if not val_report["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
