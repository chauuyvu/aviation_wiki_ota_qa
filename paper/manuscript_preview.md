# An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems

**Chau Uy Vu** — Faculty of Information Technology, Saigon University, Ho Chi Minh City, Vietnam (`vu.cu@sgu.edu.vn`)  
**Luu Gia Huy** — Faculty of Information Technology, Saigon University, Ho Chi Minh City, Vietnam (`huy.lg@sgu.edu.vn`)

> *Bản xem trước (Markdown) đồng bộ 1-1 với bản nguồn IEEE LaTeX tại [main.tex](file:///c:/Users/Lenovo/OneDrive/Desktop/New%20folder/paper/main.tex). Bạn có thể tải `paper/main.tex` lên Overleaf để biên dịch ra PDF chuẩn 2 cột IEEE hoàn chỉnh (có sẵn hình vẽ TikZ và công thức toán sạch lỗi font).*

---

## Abstract
Online Travel Agency (OTA) platforms handle high volumes of customer advisory inquiries regarding airline baggage allowances, ticket refundability, rescheduling fees, check-in deadlines, and regulatory exceptions. These operational policies vary substantially across carriers, fare tiers, route types, and effective validity periods. While Large Language Models (LLMs) paired with standard flat Retrieval-Augmented Generation (RAG) show promise for domain question answering (QA), unstructured chunking and flat vector retrieval routinely suffer from cross-policy interference across airlines, temporal insensitivity to superseded rules, loss of taxonomic context, and incomplete multi-hop coverage of linked fees and exceptions. To address these limitations, this paper proposes an **Aviation Wiki-Based Semantic Knowledge Framework** tailored for intelligent QA in OTA systems. First, we formalize a five-level **Aviation Semantic Tree** ($T$) to organize carrier and civil aviation policies with explicit temporal metadata. Second, we introduce a **Wiki-Style Semantic Knowledge Representation** ($W$) that structures each policy node with typed infobox attributes, bilingual redirects/synonyms, and typed cross-links that automatically induce a lightweight Knowledge Graph ($G$) without heavy ontology engineering overhead. Third, we design a **Semantic-Aware Hybrid RAG** pipeline combining multi-carrier/temporal Natural Language Understanding (NLU), deterministic tree pruning with hierarchical relaxation, constrained hybrid dense–lexical retrieval, bounded 1-hop KG expansion, and grounded LLM generation with explicit citations and abstention. Finally, we establish a leakage-free, four-tier experimental evaluation protocol covering NLU accuracy, retrieval precision/error rates, and end-to-end answer faithfulness against zero-shot LLM, flat RAG, and ablation baselines.

**Keywords:** *Aviation Semantic Tree, Wiki-Based Knowledge Representation, Lightweight Knowledge Graph, Semantic-Aware RAG, Online Travel Agency (OTA), Question Answering, Large Language Models.*

---

## I. Introduction
Online Travel Agency (OTA) platforms serve as unified customer-facing intermediaries aggregating flight inventory and fare policies from multiple domestic and international airlines. In daily OTA advisory operations, passengers frequently ask intricate, multi-conditional questions concerning carry-on and checked baggage limits, refund eligibility, ticket change penalties, check-in cutoff times, and special restrictions such as liquid allowances or no-show fees. Providing inaccurate answers directly causes financial disputes, denied boarding, and loss of customer trust.

Traditional rule-based OTA chatbots rely on rigid intent trees that fail to generalize to colloquial phrasing, abbreviations, and comparative customer queries. Conversely, standalone LLMs frequently hallucinate outdated or conflated airline rules when queried on time-sensitive operational tariffs [1]. While RAG [2] grounds LLMs in external corpora, conventional "flat" RAG pipelines exhibit four structural bottlenecks in OTA aviation advisory:
- **Cross-Policy Interference:** Shared phrasing across carriers causes flat retrievers to surface rules from the wrong airline or fare class.
- **Temporal Insensitivity:** Flat vector search lacks deterministic temporal scoping to separate active policies (2025–2026) from superseded rules (2022–2024).
- **Loss of Taxonomic and Structured Context:** Arbitrary chunking breaks parent–child inheritance and scatters numeric tariff fields (kg limits, VND fees, cutoff minutes).
- **Incomplete Cross-Rule Coverage:** Real passenger questions frequently combine a fare policy with linked exceptions/surcharges (e.g., carry-on weight + 100 ml liquid rule or oversize fees), which single-passage retrieval often misses.

**Contributions (C1–C4):**
1. **C1 — Aviation Semantic Tree Model:** Five-level directed rooted tree $T = (V, E_{\text{hier}}, M)$ with carrier, service, fare-class, route-scope, and temporal metadata $[t_{\text{start}}, t_{\text{end}}]$.
2. **C2 — Wiki-Style Semantic Knowledge Representation:** Structured Wiki page schema encoding concepts, categories, typed infobox attributes, bilingual synonyms/redirects, and typed cross-links inducing a lightweight KG $G$.
3. **C3 — Semantic-Aware Hybrid RAG:** Five-stage inference pipeline combining Hybrid NLU, deterministic Semantic Tree pruning with controlled relaxation, constrained hybrid retrieval (multilingual dense + BM25), bounded 1-hop KG expansion, and citation-grounded LLM generation.
4. **C4 — Multi-Tier Experimental Evaluation:** Leakage-free four-tier benchmark ($N = 240$ queries) evaluating NLU, retrieval quality, and end-to-end RAGAS/factual accuracy across seven baseline and ablation systems.

---

## II. Related Work
- **A. Domain-Specific QA with RAG:** Covers RAG [2], [3], dense/multilingual retrieval [7], [10], BM25 [9], and context-dilution issues ("Lost in the Middle" [6]).
- **B. Structured Knowledge, Semantic Trees, and Lightweight KGs:** Compares RAPTOR [5] and GraphRAG [4], motivating our *Wiki-induced lightweight KG* design that retains multi-hop exception reasoning while avoiding heavy OWL/RDF ontology engineering overhead in fast-changing OTA operations.

---

## III. The Proposed Semantic Knowledge Framework

### A. System Architecture Overview
```mermaid
flowchart LR
    Q["OTA User Query q"] --> NLU["1. Hybrid NLU<br/>E(q), t_ref, I(q)"]
    NLU --> PRUNE["2. Semantic Tree Pruning<br/>P(T, E, t_ref)"]
    PRUNE --> HYB["3. Constrained Hybrid<br/>Dense + BM25"]
    HYB --> KG["4. Bounded 1-Hop<br/>KG Expansion"]
    KG --> LLM["5. Grounded LLM<br/>+ Citations & Abstention"]

    R["Wiki Redirects & Synonyms"] -.-> NLU
    T["Aviation Semantic Tree T"] -.-> PRUNE
    V["Contextualized Dense + BM25 Index"] -.-> HYB
    G["Wiki-Induced Lightweight KG G"] -.-> KG
    IB["Structured Wiki Infoboxes"] -.-> LLM
```

### B. Aviation Semantic Tree Model (C1)
$$T = (V, E_{\text{hier}}, M)$$
- **Level 0:** Root (`aviation`)
- **Level 1:** Carrier / Authority (`vietnam_airlines`, `vietjet_air`, `bamboo_airways`, `vietravel_airlines`, `caav_general`)
- **Level 2:** Service Domain (`carry_on_baggage`, `checked_baggage`, `ticket_refund`, `ticket_change`, `checkin_policy`, `special_rules`)
- **Level 3:** Condition / Fare Tier (`economy_saver`, `economy_flex`, `business`, `general`) & Route Scope (`domestic`, `international`)
- **Level 4 ($V_{\text{leaf}}$):** Time-versioned atomic policy leaves carrying metadata:
$$M(v) = \big\langle \text{airline}(v),\, \text{service}(v),\, \text{fare}(v),\, \text{route}(v),\, t_{\text{start}}(v),\, t_{\text{end}}(v),\, \text{status}(v) \big\rangle$$

### C. Wiki-Style Knowledge Representation & Lightweight KG (C2)
Each policy leaf and auxiliary rule concept $v \in V$ is represented as a structured Wiki page:
$$W(v) = \big\langle \text{id}_v,\, \text{title}_v,\, \mathcal{C}_v,\, \mathcal{A}_v,\, \mathcal{S}_v,\, \mathcal{L}_v,\, \text{body}_v \big\rangle$$
with typed cross-link vocabulary $\mathcal{R} = \{\texttt{requires}, \texttt{related\_fee}, \texttt{has\_exception}, \texttt{supersedes}, \texttt{governed\_by}, \texttt{see\_also}\}$, automatically inducing the lightweight KG:
$$G = (V,\; E_{\text{hier}} \cup E_{\text{rel}}), \qquad E_{\text{rel}} = \bigcup_{v \in V} \mathcal{L}_v$$

### D. Semantic-Aware Hybrid RAG Pipeline (C3)
1. **Hybrid NLU:** Extracts $E(q) = \langle \mathcal{A}_q, \mathcal{S}_q, \mathcal{F}_q, r_q, t_{\text{ref}}, I(q) \rangle$, distinguishing target carrier(s) from background competitors in comparative queries.
2. **Deterministic Semantic Tree Pruning (Eq. 1 — đã sửa sạch lỗi font):**
$$V_{\text{cand}} = P(T, E(q), t_{\text{ref}}) = \left\{ v \in V_{\text{leaf}} \;\middle|\; \text{Match}_{\text{tree}}(v, E(q)) \;\land\; t_{\text{start}}(v) \le t_{\text{ref}} \le t_{\text{end}}(v) \right\}$$
with controlled *Hierarchical Relaxation* (dropping `fare`, then `service` if empty, while strictly preserving carrier and temporal scoping).
3. **Constrained Hybrid Dense–Lexical Scoring (Eq. 2 — đã sửa sạch lỗi font):**
$$\text{Score}(q, v) = \alpha \cdot \frac{\mathbf{e}_q \cdot \mathbf{e}_v}{\|\mathbf{e}_q\|\,\|\mathbf{e}_v\|} + (1 - \alpha) \cdot \widetilde{\text{BM25}}(q, c_v), \quad \forall v \in V_{\text{cand}}$$
4. **Bounded 1-Hop Lightweight KG Expansion (Eq. 3):**
$$V_{\text{exp}} = \left\{ u \in V \;\middle|\; \exists v \in V_{\text{top-}k},\, (v, r, u) \in E_{\text{rel}},\, \text{Sim}(\mathbf{e}_q, \mathbf{e}_u) \ge \tau_{\text{kg}},\, t_{\text{start}}(u) \le t_{\text{ref}} \le t_{\text{end}}(u) \right\}$$
5. **Structured Grounded LLM Generation:** Conditions on $V_{\text{ctx}} = V_{\text{top-}k} \cup \operatorname{TopM}(V_{\text{exp}})$ with explicit `[page_id]` citations, Infobox numeric verification, and abstention when evidence is insufficient.

---

## IV. Experimental Design and Evaluation Protocol (C4)
- **Aviation Wiki KB:** ~155 structured Vietnamese-consistent Wiki pages (120 core versioned policy leaves across 4 Vietnamese airlines × 5 services × 3 fare classes × 2 validity periods + 30–40 CAAV/carrier auxiliary fee & exception pages; 200+ tree nodes; 300+ typed KG links).
- **Benchmark ($N = 240$ independent queries, 4 Tiers × 60):** Tier 1 (Single-Condition), Tier 2 (Multi-Condition & Colloquial), Tier 3 (Temporal & Cross-Airline Traps), Tier 4 (Multi-Hop KG Exceptions & Fees).
- **7 Fair Configurations (shared multilingual dense encoder & LLM):** Zero-Shot LLM (B1), BM25 Flat RAG (B2), Dense Flat RAG (B3), Hybrid Flat RAG (B4), Wiki-Enriched Flat (C2), Semantic Tree + Wiki (C1+C2), and Proposed Semantic-Aware RAG (C1+C2+C3).
- **Tables I & II:** Để trống (`--`) có chủ đích chờ số liệu đo thật từ Bước 2 (đã gỡ bỏ hoàn toàn các con số giả định từ bản nháp cũ để đảm bảo tính trung thực khoa học).

---

## V. Conclusion and Future Work
Summarizes the Aviation Wiki-Based Semantic Knowledge Framework (C1–C3) for OTA QA and explicitly links to the next stage of the 3-paper roadmap: building a **Domain-Knowledge-Grounded OTA AI Agent** supporting multi-turn slot filling, operational tool calls (PNR lookup, refund/change fee computation, ancillary baggage purchase), and strict policy-compliance guardrails.

---

## References
[1] L. Huang et al., *ACM Trans. Inf. Syst.*, vol. 43, no. 2, Art. 42, pp. 1–55, Mar. 2025.  
[2] P. Lewis et al., *NeurIPS*, vol. 33, pp. 9459–9474, 2020.  
[3] Y. Gao et al., *arXiv:2312.10997*, 2024.  
[4] D. Edge et al., *arXiv:2404.16130*, 2024.  
[5] P. Sarthi et al., *ICLR*, 2024.  
[6] N. F. Liu et al., *TACL*, vol. 12, pp. 157–173, 2024.  
[7] V. Karpukhin et al., *EMNLP*, pp. 6769–6781, 2020.  
[8] S. Es et al., *EACL System Demonstrations*, pp. 150–158, 2024.  
[9] S. Robertson and H. Zaragoza, *Found. Trends Inf. Retr.*, vol. 3, no. 4, pp. 333–389, 2009.  
[10] L. Wang et al., *arXiv:2402.05672*, 2024.
