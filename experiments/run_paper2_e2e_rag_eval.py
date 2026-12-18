"""
Giai đoạn C3: đánh giá hỏi-đáp End-to-End của 4 hệ thống trên benchmark 4 tier, dùng LLM thật.

  python experiments/run_paper2_e2e_rag_eval.py generate   # 140 câu x 4 hệ -> e2e_answers.jsonl
  python experiments/run_paper2_e2e_rag_eval.py judge      # RAGAS chấm bằng LLM -> e2e_judgements.jsonl
  python experiments/run_paper2_e2e_rag_eval.py report     # tổng hợp -> e2e_summary.csv, e2e_significance.csv, ...
Hai bước đầu ghi từng dòng và bỏ qua dòng đã có, nên bị ngắt thì chạy lại là tiếp tục.
LLM lấy từ .env (GEMINI_API_KEY hoặc OLLAMA_BASE_URL + OLLAMA_MODEL); JUDGE_MODEL là model giám khảo trên Ollama.

Chỉ số (96 câu có đáp án trong KB, trừ Abstain ngoài KB đo trên 44 FAQ còn lại):
  - Context Precision/Recall: bản ID-based của RAGAS (trang lấy về so với gt_primary_ids + gt_kg_ids), không cần giám khảo.
  - Faithfulness, Answer Relevancy: thư viện ragas, giám khảo là LLM. Câu từ chối: bỏ khỏi Faithfulness, Relevancy = 0.
    Giám khảo qwen2.5:7b hay coi nhầm câu trả lời thẳng là "né tránh" (Relevancy = 0): chỉ dùng điểm này để tham khảo.
    strictness = 1 vì temperature = 0 nên sinh 3 câu hỏi ngược cũng như nhau.
  - Key-Fact Accuracy: tỉ lệ con số (kèm đơn vị) trong gt_key_facts xuất hiện trong câu trả lời; chỉ tính con số mà
    trang đáp án trong KB có ghi. So theo giá trị: "07kg" = "7 kg", "200,000 VND" = "200.000 đồng", "3 giờ" = "180 phút".
  - Hallucination: tỉ lệ câu trả lời có ít nhất 1 con số kèm đơn vị không nằm trong câu hỏi, trang lấy về hay trang đáp án.
    Đây là cận dưới: con số có thật trong trang nhưng gán nhầm hãng hoặc nhầm điều kiện không bị bắt.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import random
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")  # không gửi thống kê sử dụng ra ngoài

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.run_paper1_kb_eval import _contextualize_faq_query  # noqa: E402
from experiments.run_paper2_retrieval_eval import BUDGET, OUT, SEED, load_benchmark, paired_test  # noqa: E402
from src.pipeline import SemanticAwareRAGPipeline  # noqa: E402
from src.retriever import AviationRetrievalSuite as Suite  # noqa: E402

ZERO = SemanticAwareRAGPipeline.SYSTEM_B1_ZERO_SHOT
SYSTEMS = [ZERO, Suite.SYSTEM_B3_DENSE_FLAT, Suite.SYSTEM_B4_HYBRID_FLAT, Suite.SYSTEM_PROPOSED]
ANSWERS, JUDGED, CALIB = OUT / "e2e_answers.jsonl", OUT / "e2e_judgements.jsonl", OUT / "e2e_judge_calibration.jsonl"
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "qwen2.5:7b")

_UNITS = {
    "kg": "kg|ký|kí", "vnd": "vnđ|vnd|đồng|đ", "usd": "usd|đô la|đô", "jpy": "jpy|yên", "giờ": "giờ|tiếng|h", "phút": "phút",
    "ngày": "ngày", "tuần": "tuần", "tháng": r"tháng(?!\s*\d)", "năm": r"năm(?!\s*\d)", "tuổi": "tuổi", "cm": "cm", "wh": "wh",
    "ml": "ml", "lít": "lít", "%": "%", "kiện": "kiện", "lần": "lần",
}
_NUM_RE = re.compile(
    r"(?<![\w.,])(\d[\d.,]*\d|\d)(?:\s*(?:" + "|".join(f"(?P<u{i}>{p})(?!\\w)" for i, p in enumerate(_UNITS.values())) + "))?", re.I)


def numbers(text: str) -> set[tuple[float, str | None]]:
    """Các (giá trị, đơn vị) trong văn bản; giờ đổi ra phút, '200,000' = '200.000' = 200000."""
    out = set()
    for m in _NUM_RE.finditer(re.sub(r"\[[A-Z0-9_]+\]", " ", text)):
        raw = m.group(1)
        plain = re.sub(r"[.,]", "", raw) if re.fullmatch(r"\d{1,3}([.,]\d{3})+", raw) else raw.replace(",", ".")
        if plain.count(".") > 1:
            continue
        unit = next((u for i, u in enumerate(_UNITS) if m.group(f"u{i}")), None)
        out.add((float(plain) * 60, "phút") if unit == "giờ" else (float(plain), unit))
    return out


def supported(n: tuple[float, str | None], pool: set[tuple[float, str | None]]) -> bool:
    return any(v == n[0] and (u == n[1] or u is None or n[1] is None) for v, u in pool)


def self_check() -> None:
    assert numbers("07kg, 200,000 VND") == {(7, "kg"), (200000, "vnd")} == numbers("7 kg và 200.000 đồng")
    assert numbers("3 giờ") == numbers("180 phút") == numbers("3 tiếng") == numbers("3h")
    assert numbers("15 tháng 7 năm 2026 [VJ_A_001]") == {(15, None), (7, None), (2026, None)}
    assert numbers("15-20 phút") == {(15, None), (20, "phút")} and numbers("10,5 kg") == {(10.5, "kg")}
    assert supported((7, "kg"), {(7, None)}) and not supported((7, "kg"), {(7, "ngày")})


def read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def cases() -> list[tuple]:
    return [(q, _contextualize_faq_query(q.gt_airlines[0], q.query) if q.qid.startswith("BQ_FAQ") else q.query)
            for q, _ in load_benchmark()]


# ---------------------------------------------------------------------------
def generate() -> None:
    pipe = SemanticAwareRAGPipeline()
    assert pipe.llm.backend != "extractive_fallback", "Chưa có LLM: đặt GEMINI_API_KEY hoặc OLLAMA_BASE_URL trong .env"
    done = {(r["system"], r["qid"]) for r in read(ANSWERS) if r["model"] == pipe.llm.model}
    print(f"LLM {pipe.llm.backend}/{pipe.llm.model}, đã có {len(done)}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with ANSWERS.open("a", encoding="utf-8") as fh:
        for system in SYSTEMS:
            for q, text in cases():
                if (system, q.qid) in done:
                    continue
                r = pipe.answer(text, q.qid, system, top_k=3 if system == Suite.SYSTEM_PROPOSED else BUDGET)
                fh.write(json.dumps({
                    "system": system, "qid": q.qid, "model": pipe.llm.model, "question": text, "answer": r.answer,
                    "retrieved": [n.page_id for n in r.retrieved_nodes], "cited": r.cited_ids, "abstained": r.abstained,
                    "latency_s": round(r.total_latency_ms / 1000, 3)}, ensure_ascii=False) + "\n")
                fh.flush()
            print("xong", system, flush=True)


# ---------------------------------------------------------------------------
async def judge() -> None:
    import instructor
    from openai import AsyncOpenAI
    from ragas.embeddings.base import BaseRagasEmbedding
    from ragas.llms.base import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, Faithfulness

    from src.wiki_store import AviationWikiStore
    from src.embeddings import DenseEmbedder
    from src.pipeline import DEFAULT_KB_PATH

    class E5(BaseRagasEmbedding):
        model = DenseEmbedder()

        def embed_text(self, text, **_):
            return self.model.encode_query(text).tolist()

        async def aembed_text(self, text, **_):
            return self.embed_text(text)

    client = AsyncOpenAI(base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1"), api_key="ollama", timeout=600)
    llm = llm_factory(JUDGE_MODEL, client=client, mode=instructor.Mode.JSON_SCHEMA, temperature=0.0, max_tokens=3000)
    faith, relevancy = Faithfulness(llm=llm), AnswerRelevancy(llm=llm, embeddings=E5(), strictness=1)
    pages = AviationWikiStore.from_json(DEFAULT_KB_PATH).pages_by_id
    bench = {q.qid: q for q, _ in cases()}

    async def score(coro):
        try:
            v = (await coro).value
            return None if v is None or math.isnan(v) else float(v)
        except Exception as e:  # giám khảo trả JSON hỏng: ghi None và đếm trong báo cáo, không đoán điểm
            print("  lỗi giám khảo:", type(e).__name__, str(e)[:120], flush=True)
            return None

    # Kiểm giám khảo: đáp án chuẩn + trang chuẩn phải được điểm cao, cùng đáp án bị đổi số phải bị điểm thấp
    seen, rng = {(r["qid"], r["kind"]) for r in read(CALIB) if r["judge"] == JUDGE_MODEL}, random.Random(SEED)
    with CALIB.open("a", encoding="utf-8") as fh:
        for q in (q for q in bench.values() if not q.qid.startswith("BQ_FAQ") and any(u for _, u in numbers(q.gt_answer))):
            ctx = [pages[i].to_prompt_block() for i in q.gt_primary_ids + q.gt_kg_ids]
            bad = re.sub(r"\d+", lambda m: str(int(m.group()) + rng.randint(1, 8)).zfill(len(m.group())), q.gt_answer)
            for kind, ans in (("đúng", q.gt_answer), ("sai số", bad)):
                if (q.qid, kind) not in seen:
                    v = await score(faith.ascore(user_input=q.query, response=ans, retrieved_contexts=ctx))
                    fh.write(json.dumps({"qid": q.qid, "kind": kind, "judge": JUDGE_MODEL, "faithfulness": v}, ensure_ascii=False) + "\n")
                    fh.flush()
    print("xong kiểm giám khảo", flush=True)
    if "calibrate" in sys.argv:
        return

    done = {(r["system"], r["qid"], r["model"]) for r in read(JUDGED) if r["judge"] == JUDGE_MODEL}
    with JUDGED.open("a", encoding="utf-8") as fh:
        for r in read(ANSWERS):
            if (r["system"], r["qid"], r["model"]) in done or any(i not in pages for i in bench[r["qid"]].gt_primary_ids):
                continue
            f = None
            if not r["abstained"] and r["retrieved"]:
                f = await score(faith.ascore(user_input=r["question"], response=r["answer"],
                                             retrieved_contexts=[pages[i].to_prompt_block() for i in r["retrieved"]]))
            a = 0.0 if r["abstained"] else await score(relevancy.ascore(user_input=r["question"], response=r["answer"]))
            fh.write(json.dumps({"system": r["system"], "qid": r["qid"], "model": r["model"], "judge": JUDGE_MODEL,
                                 "faithfulness": f, "answer_relevancy": a}, ensure_ascii=False) + "\n")
            fh.flush()
    print("xong chấm", flush=True)


# ---------------------------------------------------------------------------
def report() -> None:
    from src.pipeline import DEFAULT_KB_PATH
    from src.wiki_store import AviationWikiStore

    pages = AviationWikiStore.from_json(DEFAULT_KB_PATH).pages_by_id
    bench = {q.qid: q for q, _ in cases()}
    judged = {(r["system"], r["qid"], r["model"]): r for r in read(JUDGED) if r["judge"] == JUDGE_MODEL}
    rows = []
    for r in read(ANSWERS):
        q = bench[r["qid"]]
        in_kb = all(i in pages for i in q.gt_primary_ids)
        row = {"system": r["system"], "qid": r["qid"], "tier": q.tier.value, "model": r["model"], "in_kb": in_kb,
               "group": "FAQ" if q.qid.startswith("BQ_FAQ") else "Challenge",
               "abstained": float(r["abstained"]), "latency_s": r["latency_s"]}
        if in_kb:
            gold, got = set(q.gt_primary_ids) | set(q.gt_kg_ids), set(r["retrieved"])
            gold_nums = set().union(*(numbers(pages[i].to_prompt_block()) for i in gold))
            answer_nums = numbers(r["answer"])
            facts = [n for n in (numbers(f) for f in q.gt_key_facts) if n and all(supported(x, gold_nums) for x in n)]
            evidence = gold_nums | numbers(r["question"]) | numbers(q.gt_answer)
            evidence = evidence.union(*(numbers(pages[i].to_prompt_block()) for i in got))
            j = judged.get((r["system"], r["qid"], r["model"]), {})
            row |= {
                "context_precision": len(got & gold) / len(got) if got else math.nan,
                "context_recall": len(got & gold) / len(gold) if got else math.nan,
                "faithfulness": j.get("faithfulness"), "answer_relevancy": j.get("answer_relevancy"),
                "key_fact_accuracy": np.mean([all(supported(x, answer_nums) for x in f) for f in facts]) if facts else math.nan,
                "hallucination": float(any(u and not supported((v, u), evidence) for v, u in answer_nums)),
            }
        rows.append(row)
    df = pd.DataFrame(rows).astype({"faithfulness": float, "answer_relevancy": float})
    assert (df.groupby("system").qid.nunique() == len(bench)).all() and len(df) == len(bench) * len(SYSTEMS), "Chưa sinh đủ câu trả lời"
    kb = df[df.in_kb]

    metrics = ["context_precision", "context_recall", "faithfulness", "answer_relevancy", "key_fact_accuracy", "hallucination",
               "abstained", "latency_s"]
    summary, sig, rng = [], [], np.random.default_rng(SEED)
    for scope, d in {"All": kb, "FAQ": kb[kb.group == "FAQ"], "Challenge": kb[kb.group == "Challenge"],
                     **{t: kb[kb.tier == t] for t in sorted(kb.tier.unique())}}.items():
        for s in SYSTEMS:
            g = d[d.system == s]
            summary.append({"scope": scope, "system": s, "n": len(g), **g[metrics].mean(), "n_fact": g.key_fact_accuracy.count(),
                            "n_faithfulness": g.faithfulness.count(), "n_relevancy": g.answer_relevancy.count()})
    out_kb = df[~df.in_kb].groupby("system").abstained.mean()
    for metric, name, d in [(m, m, kb) for m in metrics[:7]] + [("abstained", "abstained_out_of_kb", df[~df.in_kb])]:
        wide = d.pivot(index="qid", columns="system", values=metric)
        for other in SYSTEMS[:-1]:
            diff = (wide[Suite.SYSTEM_PROPOSED] - wide[other]).dropna().to_numpy()
            if len(diff):
                res = paired_test(diff, rng)
                sig.append({"metric": name, "proposed_vs": other, "n": len(diff), **res,
                            "significant_p01": max(res["p_bootstrap"], res["p_wilcoxon"]) < 0.01})
    summary, sig = pd.DataFrame(summary), pd.DataFrame(sig)
    summary.loc[summary.scope == "All", "abstained_out_of_kb"] = summary.system.map(out_kb)
    for name, d in (("e2e_summary", summary), ("e2e_significance", sig), ("e2e_per_query", df)):
        d.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig", float_format="%.6f")

    pd.set_option("display.width", 260, "display.max_columns", 30)
    print(f"Sinh: {df.model.unique()} | Giám khảo: {JUDGE_MODEL}")
    print(summary.round(3).to_string(index=False), "\n\n", sig.round(4).to_string(index=False))
    cal = pd.DataFrame([r for r in read(CALIB) if r["judge"] == JUDGE_MODEL])
    if len(cal):
        print("\nKiểm giám khảo (faithfulness):\n", cal.groupby("kind").faithfulness.describe()[["count", "mean", "min", "max"]].round(3))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    self_check()
    stage = sys.argv[1] if len(sys.argv) > 1 else "report"
    {"generate": generate, "judge": lambda: asyncio.run(judge()), "report": report}[stage]()
