"""
Giai đoạn C4: xuất bảng LaTeX và biểu đồ 300 DPI cho Paper 2 từ kết quả C2 + C3 trong results/paper2.

  python experiments/generate_paper_artifacts.py
Ra: results/paper2/tables/{retrieval,qa}.tex, results/paper2/figures/{tier,ablation,sensitivity}.png, results/paper2/sensitivity.csv
Mọi con số đọc từ CSV của C2/C3; riêng độ nhạy alpha và tau_kg được quét lại ở đây trên cùng 96 câu.
Biểu đồ độ nhạy chỉ để báo cáo: không chọn lại tham số theo nó, vì như vậy là chỉnh hệ thống trên chính tập kiểm tra.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.run_paper2_e2e_rag_eval import ZERO, cases  # noqa: E402
from experiments.run_paper2_retrieval_eval import BUDGET, N_BOOT, OUT, SEED, rank_metrics  # noqa: E402
from src.pipeline import SemanticAwareRAGPipeline  # noqa: E402
from src.retriever import AviationRetrievalSuite as Suite  # noqa: E402

BM25, DENSE, HYBRID, WIKI, TREE, PROPOSED = Suite.ALL_SYSTEMS
SHORT = {ZERO: "Zero-shot LLM", BM25: "BM25", DENSE: "Dense", HYBRID: "Hybrid", WIKI: "+ Wiki (C2)", TREE: "+ Tree (C1)",
         PROPOSED: "Proposed"}
COLOR = {PROPOSED: "#257de0", DENSE: "#f47230", HYBRID: "#00b894", BM25: "#6a4ce2", ZERO: "#8a8a8a"}
CI_NOTE = "Error bars: 95% bootstrap confidence interval"
INK, MUTED, GRID, GRAY = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def mean_ci(x: pd.Series) -> tuple[float, float, float]:
    """Trung bình và khoảng tin cậy 95% bootstrap."""
    v = x.dropna().to_numpy()
    boots = v[np.random.default_rng(SEED).integers(0, len(v), (N_BOOT, len(v)))].mean(axis=1)
    return v.mean(), *np.percentile(boots, [2.5, 97.5])


# --- Bảng LaTeX --------------------------------------------------------------
def latex_rows(summary: pd.DataFrame, cols: dict[str, tuple[int, bool]], sig: set[tuple[str, str]], rule_before: set[str]) -> str:
    """cols: cột -> (số lẻ, True nếu càng cao càng tốt). In đậm giá trị tốt nhất; dagger = Proposed khác hệ đó, p < 0.01."""
    best = {c: f"{summary[c].max() if up else summary[c].min():.{d}f}" for c, (d, up) in cols.items()}
    lines = []
    for _, r in summary.iterrows():
        cells = []
        for c, (d, _) in cols.items():
            if pd.isna(r[c]):
                cells.append("N/A")
                continue
            text = f"{r[c]:.{d}f}"
            cells.append((rf"\textbf{{{text}}}" if text == best[c] else text) + (r"$^\dagger$" if (c, r.system) in sig else ""))
        lines += ([r"\midrule"] if r.system in rule_before else []) + [" & ".join([r.system, *cells]) + r" \\"]
    return "\n".join(lines)


def write_tables() -> None:
    folder = OUT / "tables"
    folder.mkdir(parents=True, exist_ok=True)
    note = r"Bold: best value. $^\dagger$: differs from the proposed system (paired bootstrap and Wilcoxon, both $p<0.01$)."

    s = pd.read_csv(OUT / "retrieval_summary.csv").query("scope == 'All'")
    g = pd.read_csv(OUT / "retrieval_significance.csv").query("scope == 'All' and significant_p01")
    rename = {"cross_airline_err": "cross_airline_error_pct", "temporal_err": "temporal_error_pct"}
    rows = latex_rows(s, {"precision_at_1": (3, True), "recall_at_3": (3, True), "recall_at_5": (3, True), "mrr": (3, True),
                          "ndcg_at_5": (3, True), "cross_airline_error_pct": (1, False), "temporal_error_pct": (1, False),
                          "multihop_coverage_pct": (1, True), "avg_retrieval_latency_ms": (1, False)},
                      {(rename.get(m, m), o) for m, o in zip(g.metric, g.proposed_vs)}, {WIKI})
    (folder / "retrieval.tex").write_text(rf"""\begin{{table*}}[t]
\centering
\caption{{Retrieval and Error-Rate Comparison Across Baselines and Ablations ($N = {s.n.iloc[0]}$ queries answerable from the KB; budget of {BUDGET} pages per query; multi-hop coverage on the 20 Tier-4 queries). {note}}}
\label{{tab:retrieval_results}}
\resizebox{{\textwidth}}{{!}}{{
\begin{{tabular}}{{lccccccccc}}
\toprule
\textbf{{Method}} & \textbf{{P@1}} & \textbf{{R@3}} & \textbf{{R@5}} & \textbf{{MRR}} & \textbf{{NDCG@5}} & \textbf{{Cross-Air.\ Err (\%)}} & \textbf{{Temp.\ Err (\%)}} & \textbf{{Multi-Hop Cov.\ (\%)}} & \textbf{{Lat.\ (ms)}} \\
\midrule
{rows}
\bottomrule
\end{{tabular}}
}}
\end{{table*}}
""", encoding="utf-8")

    s = pd.read_csv(OUT / "e2e_summary.csv").query("scope == 'All'").copy()
    s["hallucination"] *= 100
    s["abstained_out_of_kb"] *= 100
    g = pd.read_csv(OUT / "e2e_significance.csv").query("significant_p01")
    rows = latex_rows(s, {"context_precision": (3, True), "context_recall": (3, True), "faithfulness": (3, True),
                          "answer_relevancy": (3, True), "key_fact_accuracy": (3, True), "hallucination": (1, False),
                          "abstained_out_of_kb": (1, True), "latency_s": (1, False)}, set(zip(g.metric, g.proposed_vs)), set())
    (folder / "qa.tex").write_text(rf"""\begin{{table*}}[t]
\centering
\caption{{End-to-End QA Evaluation via RAGAS and Factual Verification ($N = {s.n.iloc[0]}$ queries answerable from the KB; key-fact accuracy on the {int(s.n_fact.iloc[0])} queries with numeric facts; abstention on the 44 queries whose answer is not in the KB). Generator and RAGAS judge: Qwen2.5-7B-Instruct (Q4). Answer relevancy is indicative only: the judge scores some direct answers as noncommittal (0). Halluc.\ counts answers with a number found in no source page, a lower bound. {note}}}
\label{{tab:qa_results}}
\begin{{tabular}}{{lcccccccc}}
\toprule
\textbf{{Method}} & \textbf{{Ctx.\ P}} & \textbf{{Ctx.\ R}} & \textbf{{Faith.}} & \textbf{{Ans.\ Rel.}} & \textbf{{Fact Acc.}} & \textbf{{Halluc.\ (\%)}} & \textbf{{Abstain (\%)}} & \textbf{{Lat.\ (s)}} \\
\midrule
{rows}
\bottomrule
\end{{tabular}}
\end{{table*}}
""", encoding="utf-8")


# --- Biểu đồ -----------------------------------------------------------------
def save(fig: plt.Figure, name: str) -> None:
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "figures" / f"{name}.png", dpi=300, facecolor="white")
    plt.close(fig)


def fig_tier(ret: pd.DataFrame, e2e: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.6), layout="constrained")
    for ax, df, metric, systems, title in (
        (axes[0], ret, "ndcg_at_5", [BM25, DENSE, HYBRID, PROPOSED], "(a) Retrieval: NDCG@5"),
        (axes[1], e2e, "key_fact_accuracy", [ZERO, DENSE, HYBRID, PROPOSED], "(b) Answers: numeric key-fact accuracy"),
    ):
        tiers = sorted(df.tier.unique())
        for k, system in enumerate(systems):
            stats = np.array([mean_ci(df[(df.system == system) & (df.tier == t)][metric]) for t in tiers])
            x = np.arange(len(tiers)) + (k - 1.5) * 0.2
            ax.bar(x, stats[:, 0], 0.18, color=COLOR[system], label=SHORT[system], zorder=2)
            ax.errorbar(x, stats[:, 0], [stats[:, 0] - stats[:, 1], stats[:, 2] - stats[:, 0]], fmt="none", ecolor=INK, elinewidth=0.8, zorder=3)
            for xi, (m, _, hi) in zip(x, stats):
                ax.text(xi, hi + 0.02, f"{m:.2f}", ha="center", va="bottom", fontsize=7, color=MUTED)
        n = [df[(df.system == systems[0]) & (df.tier == t)][metric].count() for t in tiers]
        ax.set_xticks(range(len(tiers)), [f"{t[:6]} (n = {c})\n{t[8:-1]}" for t, c in zip(tiers, n)], fontsize=7)
        ax.set_ylim(0, 1.12)
        ax.set_yticks(np.arange(0, 1.01, 0.25))
        ax.set_title(title, loc="left")
        ax.legend(ncols=4, loc="lower right", bbox_to_anchor=(1, 1), borderaxespad=0.2)
    fig.supxlabel(CI_NOTE, fontsize=7, color=MUTED)
    save(fig, "tier")


def fig_ablation(ret: pd.DataFrame) -> None:
    systems = [HYBRID, WIKI, TREE, PROPOSED]
    labels = ["Hybrid flat (B4)", "+ Wiki (C2)", "+ Tree (C1+C2)", "+ KG = Proposed"]
    fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.3), layout="constrained", sharey=True)
    for ax, (metric, title, top) in zip(axes, (("ndcg_at_5", "NDCG@5 (%)\nhigher is better", 100),
                                               ("multihop", "Multi-hop cov. (%)\nhigher is better", 100),
                                               ("cross_airline_err", "Cross-airline err. (%)\nlower is better", 15),
                                               ("temporal_err", "Temporal err. (%)\nlower is better", 15))):
        stats = 100 * np.array([mean_ci(ret[ret.system == s][metric]) for s in systems])
        y = np.arange(len(systems))
        ax.barh(y, stats[:, 0], 0.5, color=[GRAY] * 3 + [COLOR[PROPOSED]], zorder=2)
        ax.errorbar(stats[:, 0], y, xerr=[stats[:, 0] - stats[:, 1], stats[:, 2] - stats[:, 0]], fmt="none", ecolor=INK, elinewidth=0.8, zorder=3)
        for yi, (m, _, hi) in zip(y, stats):
            ax.text(hi + top * 0.04, yi, f"{m:.1f}", va="center", fontsize=7, color=INK, bbox={"fc": "white", "ec": "none", "pad": 0.6})
        ax.set_xlim(0, top * 1.22)
        ax.set_xticks([0, top / 3, 2 * top / 3, top] if top == 15 else [0, 50, 100])
        ax.set_yticks(y, labels)
        ax.set_title(title, loc="left", fontsize=7.5)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
    axes[0].invert_yaxis()
    fig.supxlabel(CI_NOTE, fontsize=7, color=MUTED)
    save(fig, "ablation")


def sweep() -> pd.DataFrame:
    """NDCG@5 (96 câu) và Multi-Hop Coverage (Tier 4) khi đổi alpha hoặc tau_kg, giữ tham số còn lại ở giá trị mặc định."""
    pipe = SemanticAwareRAGPipeline()
    suite = pipe.retriever
    todo = [(q, text, pipe.embedder.encode_query(text)) for q, text in cases() if all(i in pipe.store.pages_by_id for i in q.gt_primary_ids)]
    runs = [("alpha", float(a), s) for s in (HYBRID, PROPOSED) for a in np.linspace(0, 1, 11).round(2)]
    runs += [("tau_kg", float(t), PROPOSED) for t in np.arange(0.80, 0.9401, 0.01).round(2)]
    rows = []
    for param, value, system in runs:
        m, kg_pages = [], 0
        for q, text, vec in todo:
            nodes = suite.retrieve(text, system, top_k=3 if system == PROPOSED else BUDGET, query_vec=vec, **{param: value}).nodes
            m.append(rank_metrics([n.page_id for n in nodes], set(q.gt_primary_ids), set(q.gt_kg_ids)))
            kg_pages += sum(n.source == "kg_1hop" for n in nodes)
        m = pd.DataFrame(m)
        rows.append({"param": param, "value": value, "system": system, "ndcg_at_5": m.ndcg_at_5.mean(), "multihop": m.multihop.mean(),
                     "kg_pages_per_query": kg_pages / len(todo), "deployed": value == getattr(suite, param)})
    df = pd.DataFrame(rows)
    # Tại cấu hình đang dùng, kết quả quét phải trùng số C2
    ref = pd.read_csv(OUT / "retrieval_summary.csv").query("scope == 'All'").set_index("system")
    used = df[df.deployed]
    assert len(used) == 3 and np.allclose(used.ndcg_at_5, ref.ndcg_at_5[used.system], atol=1e-4)
    assert np.allclose(100 * used.multihop, ref.multihop_coverage_pct[used.system], atol=1e-2)
    return df


def fig_sensitivity(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), layout="constrained", sharey=True)
    for ax, param, label, title in ((axes[0], "alpha", r"$\alpha$ (0 = BM25 only, 1 = dense only)", r"(a) Fusion weight $\alpha$"),
                                    (axes[1], "tau_kg", r"$\tau_{kg}$ (higher = fewer KG pages)", r"(b) KG similarity threshold $\tau_{kg}$")):
        d = df[df.param == param]
        for system in d.system.unique():
            for metric, style, name in (("ndcg_at_5", "-", "NDCG@5"), ("multihop", "--", "multi-hop cov.")):
                g = d[d.system == system]
                ax.plot(g.value, g[metric], style, color=COLOR[system], lw=1.6, marker="o", ms=4, mec="white", mew=0.7,
                        label=f"{SHORT[system]}, {name}", zorder=3)
        used = d[d.deployed].value.iloc[0]
        ax.axvline(used, color=MUTED, lw=1, ls=(0, (6, 4)), zorder=1)
        ax.text(used, 1.01, f"deployed {used:.2f}", ha="center", va="bottom", fontsize=7, color=MUTED)
        ax.set_xlabel(label)
        ax.set_title(title, loc="left", pad=14)
        ax.legend(loc="lower left")
    axes[0].set_ylim(0, 1)
    axes[0].set_ylabel("Score")
    save(fig, "sensitivity")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 8, "axes.titlesize": 9,
        "axes.titleweight": "bold", "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.edgecolor": GRAY, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "ytick.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "legend.fontsize": 7, "legend.labelcolor": MUTED})

    sens = sweep()
    sens.to_csv(OUT / "sensitivity.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    fig_sensitivity(sens)
    ret = pd.read_csv(OUT / "retrieval_per_query.csv").query("in_kb")
    fig_ablation(ret)
    e2e = pd.read_csv(OUT / "e2e_per_query.csv").query("in_kb")
    fig_tier(ret, e2e)
    write_tables()
    print(sens.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
