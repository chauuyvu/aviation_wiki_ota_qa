"""
Paper 1 Evaluation Script: Wiki-Based Semantic Knowledge Model for Aviation (C1 + C2).

Executes and records:
  1. Build & persist the curated Aviation Wiki KB (156 structured pages).
  2. Automated KB Integrity & Consistency Audit (schema, referential, temporal,
     supersession chains, Infobox completeness, tree topology).
  3. Structural Statistics of the 5-level Semantic Tree & Wiki-Induced Lightweight KG.
  4. OTA Policy Maintenance Locality Analysis (atomic Wiki updates vs flat duplication).
  5. Fair Structured Knowledge Resolution Evaluation across all 120 core policy states
     (Vietnamese-consistent corpus & queries, comparing Flat Store vs Wiki Flat vs C1+C2).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Ensure project root is on sys.path when invoked as a script
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_kb import AIRLINE_META, FARE_META, SERVICE_META, save_wiki_kb
from src.schema import AirlineCode, PolicyStatus
from src.wiki_store import AviationWikiStore


def build_paper1_resolution_suite(store: AviationWikiStore) -> list[dict]:
    """
    Create a balanced 120-case Vietnamese resolution test suite covering every
    (airline, service, fare_class, period) combination in the KB using natural
    Vietnamese phrasing (same language as the KB for a fair lexical comparison).
    """
    cases: list[dict] = []
    idx = 0
    for page in store.pages:
        if page.is_auxiliary:
            continue
        idx += 1
        m = page.metadata
        aname = AIRLINE_META[m.airline]["name"]
        sname = SERVICE_META[m.service]["name"].lower()
        fname = FARE_META[m.fare_class]["name"]

        if m.status == PolicyStatus.ACTIVE:
            ref_year = 2026
            query = (
                f"Quy định hiện hành năm 2026 về {sname} của hãng {aname} "
                f"dành cho hạng vé {fname} như thế nào?"
            )
        else:
            ref_year = 2023
            query = (
                f"Quy định cũ năm 2023 về {sname} của hãng {aname} "
                f"dành cho hạng vé {fname} trước đây là gì?"
            )

        expected_aux = [
            nbr.page_id for nbr, _, _ in store.get_1hop_neighbors(page.page_id, ref_year=ref_year)
        ]
        cases.append(
            {
                "cid": f"P1_Q{idx:03d}",
                "query": query,
                "ref_year": ref_year,
                "gt_page_id": page.page_id,
                "gt_airline": m.airline,
                "gt_service": m.service,
                "gt_fare": m.fare_class,
                "expected_aux_count": len(expected_aux),
            }
        )
    return cases


def extract_year(query: str, default_year: int = 2026) -> int:
    q = query.lower()
    if "2023" in q or "2022" in q or "2024" in q or "quy định cũ" in q or "trước đây" in q:
        return 2023
    return default_year


def evaluate_resolution_models(store: AviationWikiStore) -> pd.DataFrame:
    cases = build_paper1_resolution_suite(store)
    pages = store.pages

    flat_vec = TfidfVectorizer(ngram_range=(1, 2))
    flat_mat = flat_vec.fit_transform([p.to_flat_text() for p in pages])

    wiki_vec = TfidfVectorizer(ngram_range=(1, 2))
    wiki_mat = wiki_vec.fit_transform([p.to_contextual_text() for p in pages])

    def run_flat_store(query: str, top_k: int = 3):
        t0 = time.perf_counter()
        sims = cosine_similarity(flat_vec.transform([query]), flat_mat)[0]
        top_idx = np.argsort(sims)[::-1][:top_k]
        res = [pages[i] for i in top_idx]
        return res, 0, (time.perf_counter() - t0) * 1000.0

    def run_wiki_flat(query: str, top_k: int = 3):
        t0 = time.perf_counter()
        sims = cosine_similarity(wiki_vec.transform([query]), wiki_mat)[0]
        top_idx = np.argsort(sims)[::-1][:top_k]
        res = [pages[i] for i in top_idx]
        return res, 0, (time.perf_counter() - t0) * 1000.0

    def run_semantic_tree_wiki(query: str, top_k: int = 3):
        t0 = time.perf_counter()
        resolved = store.resolve_redirects(query)
        ref_year = extract_year(query)
        pruned = store.tree.prune(
            airlines=resolved["airlines"],
            services=resolved["services"],
            fare_classes=resolved["fare_classes"],
            ref_year=ref_year,
            include_caav=False,
            include_auxiliary=False,
        )
        cand_pages = pruned.pages
        if len(cand_pages) > 1:
            cand_indices = [pages.index(p) for p in cand_pages]
            sims = cosine_similarity(wiki_vec.transform([query]), wiki_mat[cand_indices])[0]
            order = np.argsort(sims)[::-1][:top_k]
            res = [cand_pages[i] for i in order]
        else:
            res = cand_pages[:top_k]
        aux_reached = len(store.get_1hop_neighbors(res[0].page_id, ref_year=ref_year)) if res else 0
        return res, aux_reached, (time.perf_counter() - t0) * 1000.0

    models = [
        ("Flat Policy Document Store", run_flat_store),
        ("Wiki-Enriched Flat Store (C2 Only)", run_wiki_flat),
        ("Aviation Semantic Tree + Wiki Model (C1+C2)", run_semantic_tree_wiki),
    ]

    rows = []
    for name, fn in models:
        acc1, r3, mrr_list, lat_list = [], [], [], []
        cross_err, temp_err, reach_hits = 0, 0, 0
        for c in cases:
            docs, aux_reached, lat = fn(c["query"], top_k=3)
            ids = [d.page_id for d in docs]
            gt = c["gt_page_id"]

            acc1.append(1.0 if (ids and ids[0] == gt) else 0.0)
            r3.append(1.0 if gt in ids else 0.0)
            mrr_list.append(1.0 / (ids.index(gt) + 1) if gt in ids else 0.0)
            lat_list.append(lat)

            if not docs or docs[0].metadata.airline != c["gt_airline"]:
                cross_err += 1
            if not docs or not docs[0].metadata.temporal.contains_year(c["ref_year"]):
                temp_err += 1
            if c["expected_aux_count"] > 0 and aux_reached >= c["expected_aux_count"]:
                reach_hits += 1

        rows.append(
            {
                "Knowledge Model": name,
                "Acc@1": round(float(np.mean(acc1)), 4),
                "Recall@3": round(float(np.mean(r3)), 4),
                "MRR": round(float(np.mean(mrr_list)), 4),
                "Cross-Airline Err (%)": round(100.0 * cross_err / len(cases), 2),
                "Temporal Err (%)": round(100.0 * temp_err / len(cases), 2),
                "1-Hop KG Reachability (%)": round(100.0 * reach_hits / len(cases), 2),
                "Avg Latency (ms)": round(float(np.mean(lat_list)), 3),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    out_dir = ROOT / "results" / "paper1"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Build & persist Wiki KB JSON
    kb_path = ROOT / "data" / "wiki_pages" / "aviation_wiki_kb.json"
    save_wiki_kb(kb_path)

    # 2) Reload via AviationWikiStore (verifies full JSON serialization round-trip)
    store = AviationWikiStore.from_json(kb_path)

    # 3) Run automated consistency audit
    val_report = store.validate_kb()
    (out_dir / "validation_report.json").write_text(
        json.dumps(val_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 4) Gather Tree, KG & OTA maintenance stats
    tree_stats = store.tree.summary_stats()
    kg_stats = store.kg_stats()
    maint_stats = store.maintenance_impact_analysis()
    kb_stats = {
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

    # 5) Evaluate structured knowledge resolution
    res_df = evaluate_resolution_models(store)
    res_df.to_csv(out_dir / "paper1_resolution_comparison.csv", index=False)

    # Print clean summary report
    print("=== [1] KB INTEGRITY & CONSISTENCY VALIDATION ===")
    print(json.dumps(val_report, ensure_ascii=False, indent=2))
    print("\n=== [2] AVIATION SEMANTIC TREE (C1) & LIGHTWEIGHT KG (C2) STATS ===")
    print(f"Total Wiki Pages     : {len(store.pages)} (Core: {tree_stats['core_leaves']}, Auxiliary: {tree_stats['auxiliary_leaves']})")
    print(f"Semantic Tree Nodes  : {tree_stats['total_tree_nodes']} | Depth: {tree_stats['depth']} | Valid Tree: {tree_stats['is_valid_tree']}")
    print(f"Nodes by Level       : {tree_stats['nodes_by_level']}")
    print(f"Hierarchical Edges   : {tree_stats['hierarchical_edges']} | Avg Branching Factor: {tree_stats['avg_branching_factor']}")
    print(f"KG Semantic Edges    : {kg_stats['kg_semantic_edges']} | Unified Graph Edges: {kg_stats['unified_graph_total_edges']}")
    print(f"KG Avg Out-Degree    : {kg_stats['avg_out_degree']} | Density: {kg_stats['simple_graph_density']} | WCC: {kg_stats['weakly_connected_components']}")
    print("\nEdges by Relation Type:")
    print(rel_df.to_string(index=False))

    print("\n=== [3] OTA POLICY MAINTENANCE LOCALITY ===")
    print(json.dumps(maint_stats, ensure_ascii=False, indent=2))

    print("\n=== [4] STRUCTURED KNOWLEDGE RESOLUTION (N = 120 Core Policy States, Vietnamese-Consistent) ===")
    print(res_df.to_string(index=False))

    if not val_report["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
