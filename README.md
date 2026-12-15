# An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems

> **Vietnamese Title:** *Một mô hình tri thức ngữ nghĩa dựa trên cấu trúc Wiki cho hệ thống hỏi đáp thông minh trong lĩnh vực đại lý du lịch trực tuyến (OTA).*

**Authors:** Chau Uy Vu (`chauuyvu`), Luu Gia Huy (`huy1108-h`) — Faculty of Information Technology, Saigon University, Ho Chi Minh City, Vietnam.

> **Theo dõi tiến độ & quy trình làm việc nhóm:**  
> - Xem nhanh trên GitHub (checkbox Markdown): [**PROJECT_WORKFLOW.md**](PROJECT_WORKFLOW.md)  
> - Mở giao diện Dashboard tương tác (tick checkbox, chỉnh sửa mục chưa làm & kiến thức hướng dẫn): [**PROJECT_WORKFLOW.html**](PROJECT_WORKFLOW.html)  
> *(Checkpoint hiện tại: Đã xong kiến trúc & lõi thử nghiệm Paper 1 → **Đang tới bước Tự thu thập dữ liệu thật** cho Vietjet Air & Sun PhuQuoc Airways).*

---

## 1. Research Overview & 3-Paper Roadmap

This repository serves as the unified research and engineering codebase for a three-stage publication track:

| Stage | Research Focus | Core Contributions | Key Modules |
|---|---|---|---|
| **Paper 1** | **Wiki-Based Semantic Knowledge Model** for Aviation Regulations in OTA Systems | **C1:** 5-level Aviation Semantic Tree $T=(V, E_{\text{hier}}, M)$ with temporal scoping<br>**C2:** Wiki-style representation (Concept, Categories, Typed Infobox, Bilingual Redirects, Typed Cross-Links inducing Lightweight KG $G$) + automated KB consistency validator | `src/schema.py`, `src/semantic_tree.py`, `src/wiki_store.py`, `src/build_kb.py`, `experiments/run_paper1_kb_eval.py` |
| **Paper 2** | **Semantic-Aware Hybrid RAG** for Aviation Question Answering | **C3:** Hybrid NLU + Deterministic Tree Pruning + Constrained Hybrid Dense/BM25 Retrieval + Bounded 1-Hop KG Expansion + Grounded LLM Generation<br>**C4:** Leakage-free multi-tier benchmark & RAGAS/factual evaluation | `paper/main.tex`, `src/nlu.py`, `src/retriever.py`, `src/kg_expander.py`, `src/generator.py` *(Phase 2B)* |
| **Paper 3** | **Domain-Knowledge-Grounded OTA AI Agent** | Multi-turn slot filling, OTA operational tool calling (PNR lookup, refund/change fee calculation, ancillary baggage), and Infobox/Temporal policy guardrails | `src/agent/`, `app/streamlit_app.py` *(Phase 2C)* |

---

## 2. Target Project Data Scope

| Source | Target Volume | Target Airlines | Directory |
|---|---|---|---|
| Airline policy records | 300 records | Vietjet Air, Sun PhuQuoc Airways (+ CAAV general rules) | `data/raw/policies/` |
| FAQ | 100 questions | Vietjet Air, Sun PhuQuoc Airways | `data/raw/faq/` |
| Crawled airline information | Volume measured via profiler | Vietjet Air, Sun PhuQuoc Airways | `data/raw/crawled/` |
| Curated Wiki KB (Paper 1 baseline) | 156 structured Wiki pages | Multi-carrier Vietnam aviation KB | `data/wiki_pages/aviation_wiki_kb.json` |

---

## 3. Repository Structure

```text
.
├── PROJECT_WORKFLOW.html                   # Dashboard tương tác (checkbox, kiến thức hướng dẫn, chỉnh sửa tiến độ)
├── PROJECT_WORKFLOW.md                     # Quy trình nhóm, tiến độ hiện tại & kế hoạch thu thập data / báo cáo
├── docs/
│   └── 01_SYSTEM_SPECIFICATION.md          # Formal architecture, LaTeX math (C1-C4) & 3-paper roadmap
├── src/
│   ├── schema.py                           # Pydantic v2 schemas for Tree, Wiki, KG, RAG & Evaluation
│   ├── build_kb.py                         # Curated Aviation Wiki KB builder (156 pages)
│   ├── semantic_tree.py                    # C1: 5-level Aviation Semantic Tree & pruning (Eq. 1)
│   └── wiki_store.py                       # C2: Wiki KB store, Lightweight KG (NetworkX) & validator
├── data/
│   ├── raw/                                # Raw policies (300), FAQ (100), crawled web info
│   └── wiki_pages/                         # Validated Wiki KB JSON
├── experiments/
│   └── run_paper1_kb_eval.py               # Paper 1 KB integrity, KG stats, maintenance & resolution eval
├── results/
│   └── paper1/                             # Verified Paper 1 outputs (JSON & CSV)
├── paper/
│   ├── main.tex                            # IEEEtran LaTeX manuscript (upload-ready for Overleaf)
│   └── manuscript_preview.md               # Markdown preview synced with main.tex
├── requirements.txt
└── README.md
```

---

## 4. Quickstart

### Install Core Dependencies
```bash
pip install -r requirements.txt
```

### Run Paper 1 Knowledge Base Build, Validation & Evaluation
```bash
python experiments/run_paper1_kb_eval.py
```

### Verified Paper 1 Summary (`results/paper1/`)
- **KB Integrity Audit:** `PASSED` (`156` Wiki pages, `0` broken links, `0` temporal overlaps, `100%` supersession chain & Infobox completeness).
- **Graph Scale:** `274` Semantic Tree nodes (`273` hierarchical edges) + `540` typed KG semantic links = **`813` unified graph edges**.
- **OTA Maintenance Locality:** Updating 1 shared CAAV Wiki page propagates to an average of **`29.5`** dependent policy leaves (**29.5×** fewer edits than flat document duplication).
- **Structured Resolution (`N = 120` core policy states, Vietnamese-consistent):**

| Knowledge Model | Acc@1 | Recall@3 | MRR | Cross-Airline Err (%) | Temporal Err (%) | 1-Hop KG Reachability (%) |
|---|---:|---:|---:|---:|---:|---:|
| Flat Policy Document Store | 0.5333 | 0.8167 | 0.6625 | 18.33 | 31.67 | 0.0 |
| Wiki-Enriched Flat Store (C2 Only) | 0.6333 | 0.9750 | 0.7972 | 6.67 | 31.67 | 0.0 |
| **Aviation Semantic Tree + Wiki (C1+C2)** | **1.0000** | **1.0000** | **1.0000** | **0.00** | **0.00** | **100.0** |

---

## 5. Compiling the IEEE Paper
Upload `paper/main.tex` to [Overleaf](https://www.overleaf.com/) (pdfLaTeX compiler) to build the 2-column IEEE PDF including the TikZ system architecture diagram (Figure 1) and clean `amsmath` equations.
