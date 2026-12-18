"""
Stage D: Generate a complete, publication-ready IEEE-style Word (.docx) manuscript
populated 100% with real measured results from Paper 1 & Paper 2 experiments and
embedding all 300 DPI figures (tier.png, ablation.png, sensitivity.png).

Output:
  paper/Aviation_Wiki_Semantic_Knowledge_Framework_IEEE_Complete.docx
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT_DOCX = ROOT / "paper" / "Aviation_Wiki_Semantic_Knowledge_Framework_IEEE_Complete.docx"
FIG_DIR = ROOT / "results" / "paper2" / "figures"


def _set_cell_margins(cell, top=55, bottom=55, left=75, right=75):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_ieee_table_borders(table):
    """Apply clean IEEE booktabs-style horizontal rules (no vertical gridlines)."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="10" w:space="0" w:color="111827"/>'
        '<w:bottom w:val="single" w:sz="10" w:space="0" w:color="111827"/>'
        '<w:left w:val="none"/>'
        '<w:right w:val="none"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _set_no_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _shade_row(row, hex_color="F1F5F9"):
    for cell in row.cells:
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
        cell._tc.get_or_add_tcPr().append(shading)


def _add_run(p, text, size=10, bold=False, italic=False, font_name="Times New Roman", color=None):
    r = p.add_run(text)
    r.font.name = font_name
    r.font.size = Pt(size)
    r.bold = bold
    r.italic = italic
    if color is not None:
        r.font.color.rgb = RGBColor(*color)
    return r


def _add_body(doc, text, space_after=5, indent=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    if indent:
        p.paragraph_format.first_line_indent = Inches(0.22)
    _add_run(p, text, size=10)
    return p


def _add_bullet(doc, lead_bold, text):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    _add_run(p, lead_bold, size=10, bold=True)
    _add_run(p, text, size=10)
    return p


def _add_sec_heading(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    _add_run(p, text, size=11, bold=True)
    return p


def _add_sub_heading(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    _add_run(p, text, size=10.5, bold=True, italic=True)
    return p


def _add_equation(doc, eq_text, eq_num=None):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_no_borders(tbl)
    c0, c1 = tbl.rows[0].cells
    c0.width = Inches(6.2)
    c1.width = Inches(0.8)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(3)
    p0.paragraph_format.space_after = Pt(3)
    _add_run(p0, eq_text, size=10, italic=True, font_name="Cambria Math")
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(3)
    p1.paragraph_format.space_after = Pt(3)
    if eq_num:
        _add_run(p1, f"({eq_num})", size=10)


def _add_table(doc, caption, headers, rows, bold_last_row=False):
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_before = Pt(8)
    pc.paragraph_format.space_after = Pt(3)
    pc.paragraph_format.keep_with_next = True
    _add_run(pc, caption, size=9, bold=True)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_ieee_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    _shade_row(hdr_row, "EFF6FF")
    for idx, h in enumerate(headers):
        cell = hdr_row.cells[idx]
        _set_cell_margins(cell, top=55, bottom=55, left=55, right=55)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
        _add_run(p, h, size=8.5, bold=True)

    # Data rows
    for r_idx, row_vals in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        is_last = bold_last_row and (r_idx == len(rows) - 1)
        if is_last:
            _shade_row(row, "F0FDF4")
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            _set_cell_margins(cell, top=45, bottom=45, left=55, right=55)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx == 0 else WD_ALIGN_PARAGRAPH.CENTER
            _add_run(p, str(val), size=8.5, bold=is_last)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def _add_figure(doc, img_path: Path, caption: str, width_in: float = 6.5):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(7)
    _add_run(p_cap, caption, size=9, italic=True)


def build_docx() -> Path:
    doc = Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    # Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(10)
    _add_run(
        p_title,
        "An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems",
        size=16,
        bold=True,
    )

    # Authors (2-column borderless block)
    auth_tbl = doc.add_table(rows=1, cols=2)
    auth_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_no_borders(auth_tbl)
    authors = [
        ("Chau Uy Vu", "Faculty of Information Technology\nSaigon University\nHo Chi Minh City, Vietnam\nvu.cu@sgu.edu.vn"),
        ("Luu Gia Huy", "Faculty of Information Technology\nSaigon University\nHo Chi Minh City, Vietnam\nhuy.lg@sgu.edu.vn"),
    ]
    for i, (name, affil) in enumerate(authors):
        p = auth_tbl.rows[0].cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_run(p, name + "\n", size=10.5, bold=True)
        _add_run(p, affil, size=9.5, italic=True)

    # Abstract
    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_abs.paragraph_format.space_before = Pt(10)
    p_abs.paragraph_format.space_after = Pt(4)
    p_abs.paragraph_format.line_spacing = 1.12
    _add_run(p_abs, "Abstract—", size=9.5, bold=True, italic=True)
    _add_run(
        p_abs,
        "Online Travel Agency (OTA) platforms handle high volumes of customer advisory inquiries regarding airline baggage allowances, "
        "ticket refundability, rescheduling fees, check-in deadlines, and regulatory exceptions. These operational rules vary substantially "
        "across carriers, fare tiers, route scopes, and effective validity periods. While Large Language Models (LLMs) paired with flat "
        "Retrieval-Augmented Generation (RAG) show promise for domain question answering (QA), unstructured chunking and flat vector retrieval "
        "suffer from cross-policy interference across airlines, temporal insensitivity to superseded tariffs, loss of taxonomic context, and "
        "incomplete multi-hop coverage of linked fees and exceptions. To address these limitations, this paper presents an Aviation Wiki-Based "
        "Semantic Knowledge Framework for intelligent QA in OTA systems. First, we formalize a five-level Aviation Semantic Tree (T) enriched "
        "with carrier, fare, route, and day-level temporal metadata [t_start, t_end]. Second, we introduce a Wiki-Style Semantic Knowledge "
        "Representation (W) encoding typed infobox attributes, bilingual redirects, and typed cross-links that automatically induce a lightweight "
        "Knowledge Graph (G) without heavy ontology overhead. Third, we build a five-stage Semantic-Aware Hybrid RAG pipeline integrating Hybrid "
        "NLU, deterministic tree pruning with hierarchical relaxation, equal-scale constrained hybrid retrieval (multilingual E5 + BM25), bounded "
        "1-hop carrier-safe KG expansion, and grounded LLM generation with explicit citations and abstention. Evaluated on real official regulations "
        "from Vietjet Air, Sun PhuQuoc Airways, and the Civil Aviation Authority of Vietnam (CAAV) (146 crawled pages / 166,970 words / 376 chunks; "
        "342 validated Wiki pages forming 442 tree nodes and 727 KG links; 140 benchmark queries across four tiers including 100 verbatim FAQs and "
        "44 out-of-KB abstention cases), our framework achieves 0.0% temporal error, 85.0% multi-hop coverage (vs. 60.0%–70.0% for flat baselines), "
        "0.778 NDCG@5, 0.326 Context Precision (p < 0.01 over Dense and Hybrid Flat RAG), 65.8% numeric key-fact accuracy (74.1% on temporal/cross-"
        "airline traps vs. 46.3%–51.9% for flat baselines and 19.4% overall for Zero-Shot LLM, p < 0.01), and 70.5% correct out-of-KB abstention.",
        size=9.5,
        bold=False,
    )

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.space_after = Pt(8)
    _add_run(p_kw, "Keywords—", size=9.5, bold=True, italic=True)
    _add_run(
        p_kw,
        "Aviation Semantic Tree, Wiki-Based Knowledge Representation, Lightweight Knowledge Graph, Semantic-Aware RAG, Online Travel Agency (OTA), Question Answering, Large Language Models.",
        size=9.5,
        italic=True,
    )

    # I. INTRODUCTION
    _add_sec_heading(doc, "I. INTRODUCTION")
    _add_body(
        doc,
        "Online Travel Agency (OTA) platforms serve as unified customer-facing intermediaries aggregating flight inventory and fare regulations "
        "from multiple commercial airlines. In daily OTA advisory operations, passengers frequently ask intricate, multi-conditional questions "
        "concerning carry-on and checked baggage limits, refund eligibility, ticket change penalties, check-in cutoffs, and regulatory exceptions "
        "such as liquid restrictions, lithium power-bank limits, or flight-delay compensation. Providing inaccurate guidance directly causes "
        "financial disputes, denied boarding, and loss of customer trust.",
    )
    _add_body(
        doc,
        "Traditional rule-based OTA chatbots rely on rigid intent trees that fail to generalize to colloquial phrasing and comparative customer "
        "queries, whereas standalone Large Language Models (LLMs) frequently hallucinate outdated or conflated airline tariffs [1]. While "
        "Retrieval-Augmented Generation (RAG) [2] grounds LLMs in external corpora, conventional flat RAG pipelines—splitting raw web pages into "
        "uniform chunks and retrieving top-k passages via similarity search—exhibit four structural bottlenecks in OTA aviation QA:",
    )
    _add_bullet(doc, "Cross-Policy Interference: ", "Competing airlines (e.g., Vietjet Air vs. Sun PhuQuoc Airways) share overlapping phrasing across fare families and baggage rules, causing flat retrievers to surface policies from the wrong carrier.")
    _add_bullet(doc, "Temporal Insensitivity: ", "Fuel surcharges, fare conditions, and regulatory circulars evolve over exact effective dates (e.g., seasonal Japan–Vietnam fuel surcharges or Circulars 14/2026/TT-BCA and 48/2026/TT-BXD). Flat vector search lacks deterministic temporal scoping to separate active from superseded rules.")
    _add_bullet(doc, "Loss of Taxonomic and Structured Context: ", "Arbitrary chunking severs parent–child inheritance between general carrier/authority regulations and fare-specific clauses while scattering verifiable numeric tariff fields (kg limits, VND/JPY fees, cutoff minutes).")
    _add_bullet(doc, "Incomplete Cross-Rule Coverage: ", "Real passenger inquiries often span linked rules (e.g., flight cancellation compensation and weather-exemption clauses, or fare rescheduling and no-show penalties), which single-passage flat retrieval frequently misses.")

    _add_body(doc, "To overcome these challenges, this paper introduces an Aviation Wiki-Based Semantic Knowledge Framework with four primary contributions:", indent=False)
    _add_bullet(doc, "C1 — Aviation Semantic Tree Model: ", "A five-level directed rooted tree T = (V, E_hier, M) organizing carrier and CAAV regulations with 29 fine-grained route scopes and day-level validity windows [t_start, t_end].")
    _add_bullet(doc, "C2 — Wiki-Style Semantic Knowledge Representation: ", "A human-maintainable Wiki page schema encoding concepts, categories, typed infobox attributes, bilingual redirects, and six typed cross-link relations inducing a lightweight Knowledge Graph G without heavyweight OWL/RDF ontology overhead, reducing shared-rule OTA maintenance edits by up to 52.1×.")
    _add_bullet(doc, "C3 — Semantic-Aware Hybrid RAG: ", "A five-stage inference pipeline combining Hybrid NLU, deterministic Semantic Tree pruning with controlled hierarchical relaxation, equal-scale constrained hybrid retrieval (multilingual E5 + BM25), bounded 1-hop carrier-safe KG expansion, and citation-grounded LLM generation with explicit abstention.")
    _add_bullet(doc, "C4 — Rigorous Real-Data Multi-Tier Evaluation: ", "A reproducible empirical study over real official policies of Vietjet Air, Sun PhuQuoc Airways, and CAAV (146 crawled pages, 342 validated Wiki pages, 140 benchmark queries including 100 verbatim FAQs and 44 out-of-KB abstention cases), evaluating NLU, retrieval, end-to-end RAGAS/factual verification, sensitivity, and qualitative error analysis.")

    # II. RELATED WORK
    _add_sec_heading(doc, "II. RELATED WORK")
    _add_sub_heading(doc, "A. Domain-Specific Question Answering with RAG")
    _add_body(
        doc,
        "RAG mitigates parametric hallucination by conditioning LLM outputs on retrieved external evidence [2], [3]. Dense passage retrievers [7] "
        "and multilingual bi-encoders such as Multilingual E5 [10] outperform pure lexical BM25 [9] on paraphrased inquiries, yet still struggle "
        "with hard carrier/temporal metadata boundaries and numerical precision. Moreover, Liu et al. [6] demonstrate that LLM performance degrades "
        "when key evidence is diluted inside long or noisy context windows, underscoring the value of high-precision pre-pruned retrieval.",
    )
    _add_sub_heading(doc, "B. Structured Knowledge, Semantic Trees, and Lightweight KGs")
    _add_body(
        doc,
        "Structured RAG approaches incorporate hierarchical trees (RAPTOR [5]) or Knowledge Graphs (GraphRAG [4]) to preserve document structure. "
        "Full ontology-driven KGs incur high maintenance overhead in fast-changing OTA tariff schedules, whereas pure trees cannot express horizontal "
        "cross-cutting regulations shared across fare classes. Our Wiki-induced lightweight KG bridges both paradigms: OTA specialists maintain "
        "structured Wiki pages with typed infoboxes and lightweight cross-links that simultaneously populate a deterministic Semantic Tree for pruning "
        "and a lightweight KG for bounded 1-hop exception expansion.",
    )

    # III. PROPOSED FRAMEWORK
    _add_sec_heading(doc, "III. THE PROPOSED SEMANTIC KNOWLEDGE FRAMEWORK")
    _add_sub_heading(doc, "A. System Architecture Overview")
    _add_body(
        doc,
        "The framework decouples offline Wiki knowledge curation (C1–C2) from online Semantic-Aware Hybrid RAG inference (C3). Offline, official "
        "airline policy bulletins and CAAV circulars are ingested, validated via Pydantic v2 schemas, and indexed simultaneously into the five-level "
        "Aviation Semantic Tree (T), a NetworkX lightweight Knowledge Graph (G), a BM25Okapi lexical index, and a multilingual dense vector index "
        "(intfloat/multilingual-e5-small). Online, incoming OTA user queries execute five stages: (1) Hybrid NLU, (2) Deterministic Semantic Tree "
        "Pruning, (3) Equal-Scale Constrained Hybrid Scoring, (4) Bounded 1-Hop Carrier-Safe KG Expansion, and (5) Grounded LLM Generation with "
        "mandatory [PAGE_ID] citations and abstention.",
    )

    _add_sub_heading(doc, "B. Aviation Semantic Tree Model (C1)")
    _add_body(
        doc,
        "We formalize the aviation policy repository as a five-level directed rooted tree T = (V, E_hier, M) spanning Level 0 (Domain root: aviation), "
        "Level 1 (Carrier / Authority: vietjet_air, sun_phuquoc_airways, caav_general), Level 2 (Six service domains: carry_on_baggage, checked_baggage, "
        "ticket_refund, ticket_change, checkin_policy, special_rules), Level 3 (13 real carrier fare tiers plus general), and Level 4 (Atomic versioned "
        "policy leaves V_leaf). Each leaf v attaches deterministic metadata M(v) = <airline, service, fare, route, t_start, t_end, status>, supporting "
        "both open-ended active rules (t_end = None) and exact date-bounded seasonal tariffs, with status ∈ {active, superseded}.",
    )

    _add_sub_heading(doc, "C. Wiki-Style Knowledge Representation & Lightweight KG (C2)")
    _add_body(
        doc,
        "Each policy leaf v ∈ V_leaf is represented as a structured Wiki page W(v) = <id_v, title_v, C_v, A_v, S_v, L_v, body_v> containing categories "
        "C_v, a typed Infobox A_v (weight_limit_kg, dimensions_cm, fee_vnd, refundable, changeable, deadline_min, route_scope), bilingual redirects "
        "S_v, and typed cross-links L_v over relation set R = {requires, related_fee, has_exception, supersedes, governed_by, see_also}. These links "
        "automatically induce the lightweight Knowledge Graph G = (V, E_hier ∪ E_rel). Each page is serialized into natural-language-first contextual "
        "text c_v = Serialize(title_v, summary_v, body_v, A_v, Path(v)) and encoded into dense vector e_v = Enc(c_v) ∈ R^384.",
    )

    _add_sub_heading(doc, "D. Semantic-Aware Hybrid RAG Pipeline (C3)")
    _add_body(
        doc,
        "Given user query q at reference date t_q (default 2026-12-15), Hybrid NLU extracts E(q) = <A_q, S_q, F_q, r_q, t_ref, I(q)> via bilingual "
        "Wiki redirect matching, contrastive carrier clause parsing, colloquial fare inference, and exact day/month/year temporal extraction. "
        "Deterministic Semantic Tree pruning isolates the admissible leaf subspace:",
    )
    _add_equation(
        doc,
        "V_cand = P(T, E(q), t_ref) = { v ∈ V_leaf | Match_tree(v, E(q))  ∧  t_start(v) ≤ t_ref ≤ t_end(v) }",
        eq_num="1",
    )
    _add_body(
        doc,
        "If V_cand is empty, controlled Hierarchical Relaxation drops fare then service constraints while strictly preserving carrier and temporal "
        "boundaries. Because Multilingual E5 cosine similarities occupy a narrow band [0.78, 0.92] compared to [0, 1] BM25 spread, we apply subset "
        "min–max normalization to both dense and lexical scores within V_cand (default α = 0.80):",
        indent=False,
    )
    _add_equation(
        doc,
        "Score(q, v) = α · cos_norm(e_q, e_v) + (1 − α) · BM25_norm(q, c_v) + δ_tax(v, E(q)),   ∀ v ∈ V_cand",
        eq_num="2",
    )
    _add_body(
        doc,
        "Finally, top-k primary leaves (k = 3) are expanded by at most m = 2 temporally valid, carrier-compatible 1-hop KG neighbors exceeding "
        "similarity threshold τ_kg = 0.87 (blocking competitor leakage across shared CAAV hubs) under a strict 5-page budget:",
        indent=False,
    )
    _add_equation(
        doc,
        "V_exp = { u ∈ V | ∃ v ∈ V_top-k, (v, r, u) ∈ E_rel, CarrierOK(u, A_q), cos(e_q, e_u) ≥ τ_kg, t_start(u) ≤ t_ref ≤ t_end(u) }",
        eq_num="3",
    )
    _add_body(
        doc,
        "The final context V_ctx = V_top-k ∪ TopM(V_exp) is formatted into structured Infobox + Policy blocks for grounded LLM generation with "
        "mandatory [PAGE_ID] citations and explicit abstention when evidence is insufficient.",
        indent=False,
    )

    # IV. EXPERIMENTS AND RESULTS
    _add_sec_heading(doc, "IV. EXPERIMENTS AND RESULTS (C4)")
    _add_sub_heading(doc, "A. Real Aviation Dataset, Measured Crawled Volume, and KB Audit")
    _add_body(
        doc,
        "We collected real official regulations in December 2026 from Vietjet Air (vietjetair.com), Sun PhuQuoc Airways (sunphuquocairways.com), "
        "and shared CAAV rules (including Circulars 14/2026/TT-BCA and 48/2026/TT-BXD). Automated consistency auditing on the 342-page Wiki KB "
        "passes with 0 errors (0 duplicate IDs, 0 broken links, 0 temporal overlaps, 40/40 valid SUPERSEDES chains). The Aviation Semantic Tree "
        "comprises 442 nodes (441 edges; branching factor 4.41) and 727 typed KG links (1,168 unified edges, 1 connected component). Updating one "
        "shared CAAV Wiki page propagates to an average of 52.1 dependent airline policies (maximum 138), reducing OTA edit effort by 52.1×.",
    )

    _add_table(
        doc,
        "TABLE I. MEASURED REAL AVIATION CORPUS VOLUME AND STRUCTURED WIKI KB SCALE",
        ["Source / Carrier", "Crawled Pages", "Raw (KB)", "Clean Text (KB)", "Total Words", "Chunks (600w/100ov)", "Wiki Policy Pages", "Verbatim FAQs"],
        [
            ["Sun PhuQuoc Airways", "98", "7,355.93", "563.94", "97,704", "222", "185", "50"],
            ["Vietjet Air", "48", "1,259.26", "406.96", "69,266", "154", "147", "50"],
            ["CAAV General Rules", "—", "—", "—", "—", "—", "10", "—"],
            ["TOTAL", "146", "8,615.19", "970.90", "166,970", "376", "342 (310 active / 32 old)", "100"],
        ],
        bold_last_row=True,
    )

    _add_sub_heading(doc, "B. Leakage-Free Benchmark and Experimental Setup")
    _add_body(
        doc,
        "Our benchmark contains 140 Vietnamese queries across four tiers: Tier 1 (78) and Tier 2 (22) consist of 100 verbatim official FAQs (50 "
        "Vietjet, 50 Sun PhuQuoc) preserved without synthetic rewriting; 44 of these 100 FAQs reference crawled web prose outside the 342-record "
        "Wiki KB and are separated to evaluate out-of-KB abstention safety, leaving N = 96 in-KB queries (56 FAQ + 40 challenge: 20 Tier 3 "
        "temporal/cross-airline traps and 20 Tier 4 multi-hop KG queries). All neural methods share intfloat/multilingual-e5-small (384-dim, CPU), "
        "BM25Okapi, a strict 5-page retrieval budget, and Qwen2.5-7B-Instruct (Q4 via Ollama, temperature = 0.0) for both generation and RAGAS "
        "judging [8]. Hyperparameters (α = 0.80, τ_kg = 0.87) and NLU rules were frozen prior to evaluation. Significance is verified via both "
        "10,000-sample paired bootstrap and Wilcoxon signed-rank tests (p < 0.01).",
    )

    _add_sub_heading(doc, "C. NLU and Retrieval Results")
    _add_body(
        doc,
        "On all 140 queries, Hybrid NLU achieves 0.980 Airline F1 (1.000 on FAQs, 0.939 on challenge), 1.000 Temporal Accuracy (100%), 0.800 Fare "
        "F1, 0.667 Service F1, and 0.529 Intent Accuracy. As shown in Table II, Proposed Semantic-Aware RAG leads in Recall@3 (0.790), Recall@5 "
        "(0.856), MRR (0.738), NDCG@5 (0.778), Temporal Error (0.0%), and Multi-Hop Coverage (85.0% vs. 60.0%–70.0% for flat baselines) at 7.8 ms "
        "latency. Improvements over BM25 Flat RAG are significant across all core metrics (p < 0.01). On Tier 3 and Tier 4 specifically (Fig. 1a "
        "and Fig. 2), Recall@5 reaches 0.925 and 0.950 respectively.",
    )

    _add_table(
        doc,
        "TABLE II. RETRIEVAL AND ERROR-RATE COMPARISON (N = 96 IN-KB QUERIES; EQUAL 5-PAGE BUDGET; † p < 0.01 VS. PROPOSED)",
        ["Method", "P@1", "R@3", "R@5", "MRR", "NDCG@5", "Cross-Air (%)", "Temp. (%)", "Multi-Hop (%)", "Lat. (ms)"],
        [
            ["BM25 Flat RAG (B2)", "0.344†", "0.599†", "0.705", "0.500†", "0.587†", "19.8†", "4.2", "60.0", "1.3"],
            ["Dense Flat RAG (B3)", "0.656", "0.722", "0.785", "0.728", "0.732", "3.1", "1.0", "60.0", "0.1"],
            ["Hybrid Flat RAG (B4)", "0.625", "0.748", "0.826", "0.725", "0.749", "3.1", "2.1", "70.0", "1.4"],
            ["Wiki-Enriched Flat (C2)", "0.635", "0.764", "0.800", "0.731", "0.744", "3.1", "1.0", "75.0", "1.5"],
            ["Tree + Wiki (C1+C2)", "0.635", "0.790", "0.826", "0.734", "0.769", "5.2", "0.0", "80.0", "7.7"],
            ["Proposed (C1+C2+C3)", "0.635", "0.790", "0.856", "0.738", "0.778", "5.2", "0.0", "85.0", "7.8"],
        ],
        bold_last_row=True,
    )

    _add_figure(
        doc,
        FIG_DIR / "tier.png",
        "Fig. 1. Per-tier performance breakdown with 95% bootstrap confidence intervals: (a) Retrieval NDCG@5 (N = 96 in-KB queries); (b) End-to-end numeric key-fact accuracy (N = 55 queries with numeric facts).",
        width_in=6.5,
    )
    _add_figure(
        doc,
        FIG_DIR / "ablation.png",
        "Fig. 2. Ablation study from Hybrid Flat RAG (B4) through Wiki representation (+C2), Semantic Tree pruning (+C1+C2), and bounded 1-hop KG expansion (Proposed).",
        width_in=6.5,
    )

    _add_sub_heading(doc, "D. End-to-End QA Evaluation, Judge Calibration, and Sensitivity")
    _add_body(
        doc,
        "Calibrating the Qwen2.5-7B-Instruct Faithfulness judge on 36 controlled pairs confirmed strong discrimination between gold answers (0.81) "
        "and numerically corrupted answers (0.09). Across 560 generated answers (Table III), Proposed significantly beats Zero-Shot LLM (p < 0.01) "
        "on Key-Fact Accuracy (65.8% vs. 19.4%), Hallucination lower bound (1.0% vs. 36.5%), and out-of-KB abstention (70.5% vs. 0.0%). Against "
        "Dense and Hybrid Flat RAG, Proposed achieves statistically significant gains in Context Precision (0.326 vs. 0.225/0.237, p < 0.01), "
        "higher Context Recall (0.851), Faithfulness (0.732), Key-Fact Accuracy (65.8% vs. 53.6%/54.8%; p = 0.013/0.027 < 0.05), and out-of-KB "
        "abstention (70.5% vs. 59.1%/54.5%; p = 0.014 < 0.05 over Hybrid). On Tier 3 traps (Fig. 1b), Proposed raises numeric accuracy to 74.1% "
        "versus 46.3% (Dense), 51.9% (Hybrid), and 8.3% (Zero-Shot). Fig. 3 shows stable sensitivity across α ∈ [0.6, 0.9] and τ_kg ∈ [0.80, 0.94].",
    )

    _add_table(
        doc,
        "TABLE III. END-TO-END QA EVALUATION VIA RAGAS & FACTUAL VERIFICATION (QWEN2.5-7B-INSTRUCT Q4; † p < 0.01 VS. PROPOSED)",
        ["Method", "Ctx. P", "Ctx. R", "Faith.", "Ans. Rel.", "Fact Acc.", "Halluc. (%)", "Abstain Out-of-KB (%)", "Lat. (s)"],
        [
            ["Zero-Shot LLM (B1)", "N/A", "N/A", "N/A", "0.383", "0.194†", "36.5†", "0.0†", "7.8"],
            ["Dense Flat RAG (B3)", "0.225†", "0.785", "0.702", "0.566", "0.536", "0.0", "59.1", "7.4"],
            ["Hybrid Flat RAG (B4)", "0.237†", "0.832", "0.705", "0.549", "0.548", "0.0", "54.5", "7.0"],
            ["Proposed (C1+C2+C3)", "0.326", "0.851", "0.732", "0.568", "0.658", "1.0", "70.5", "7.8"],
        ],
        bold_last_row=True,
    )

    _add_figure(
        doc,
        FIG_DIR / "sensitivity.png",
        "Fig. 3. Hyperparameter sensitivity analysis: (a) Dense–BM25 fusion weight α (deployed α = 0.80); (b) 1-hop KG similarity threshold τ_kg (deployed τ_kg = 0.87).",
        width_in=6.5,
    )

    _add_sub_heading(doc, "E. Qualitative Case Studies, Error Analysis, and Limitations")
    _add_bullet(doc, "Cross-Airline Comparative Win (BQ_T3_002): ", "Comparing checked baggage for Vietjet Eco vs. Sun PhuQuoc Economy Lite, Zero-Shot LLM hallucinates that Sun PhuQuoc excludes checked baggage and Flat RAG misses both fare records; Proposed retrieves both leaves and answers accurately (not included vs. 1 piece × 23 kg).")
    _add_bullet(doc, "Temporal Versioning Win (BQ_T3_013): ", "For Vietjet's Japan–Vietnam fuel surcharge on 15/07/2026, Zero-Shot fabricates '15,000 VND/ticket' and Flat RAG abstains; Proposed prunes to VJ_SPECIAL_GEN_INT_JP_004 (2026-07-01..2026-08-30) and reports 18,200 JPY accurately.")
    _add_bullet(doc, "1-Hop KG Win (BQ_T4_008) & Out-of-KB Abstention (BQ_FAQ_VJ_027): ", "On weather-cancellation compensation, Proposed's 1-hop KG retrieves both exemption (CAAV_SPECIAL_GEN_ALL_004) and compensation schedule (CAAV_SPECIAL_GEN_ALL_003) within 5 pages, while Dense Flat misses the latter. On an out-of-KB exit-row FAQ, Zero-Shot fabricates eligibility rules while Proposed safely abstains.")
    _add_bullet(doc, "Error Analysis — Tier 3b NLU Contrastive Trap (BQ_T3_008–012): ", "All 5 Cross-Airline Errors of Proposed (5.2% overall; 25% on Tier 3) arise from five questions phrased as 'Carrier A allows X, what about Carrier B?' without explicit contrast markers ('so với'/'thay vì'). Upgrading NLU with a trained classifier evaluated on a fresh held-out trap set is our immediate next step.")
    _add_bullet(doc, "Limitations: ", "(1) With N = 96 in-KB queries (55 numeric), several end-to-end improvements over Dense/Hybrid Flat RAG reach p < 0.05 rather than p < 0.01; (2) Stronger Tier-4 retrieval (0.950 R@5) did not yet raise Tier-4 answer accuracy (0.647 vs. 0.657) due to 7B multi-page synthesis limits; (3) Shared generator/judge backbone may introduce mild self-evaluation bias despite our 36-pair calibration check.")

    # V. CONCLUSION AND FUTURE WORK
    _add_sec_heading(doc, "V. CONCLUSION AND FUTURE WORK")
    _add_body(
        doc,
        "We presented an Aviation Wiki-Based Semantic Knowledge Framework uniting a five-level Aviation Semantic Tree (C1), a Wiki-style knowledge "
        "representation inducing a lightweight KG (C2), and a five-stage Semantic-Aware Hybrid RAG pipeline (C3). Validated on real Vietjet Air, "
        "Sun PhuQuoc Airways, and CAAV policy data (146 crawled pages, 342 structured Wiki pages, 140 benchmark queries), the framework achieves "
        "0.0% temporal error, 52.1× OTA shared-rule maintenance reduction, 85.0% multi-hop coverage, significantly higher Context Precision (p < 0.01), "
        "74.1% numeric accuracy on temporal/cross-airline traps, and 70.5% safe abstention on out-of-KB inquiries. Next (Paper 3), we will integrate "
        "this verified knowledge foundation into a Domain-Knowledge-Grounded OTA AI Agent supporting multi-turn slot filling, operational tool "
        "workflows (PNR lookup, fee computation, ancillary baggage), and Infobox-enforced policy guardrails.",
    )

    # REFERENCES
    _add_sec_heading(doc, "REFERENCES")
    refs = [
        "[1] L. Huang, W. Yu, W. Ma, W. Zhong, Z. Feng, H. Wang, Q. Chen, W. Peng, X. Feng, B. Qin, and T. Liu, \"A survey on hallucination in large language models: Principles, taxonomy, challenges, and open questions,\" ACM Trans. Inf. Syst., vol. 43, no. 2, Art. no. 42, pp. 1–55, Mar. 2025.",
        "[2] P. Lewis et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" in Proc. Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 33, 2020, pp. 9459–9474.",
        "[3] Y. Gao et al., \"Retrieval-augmented generation for large language models: A survey,\" arXiv preprint arXiv:2312.10997, 2024.",
        "[4] D. Edge et al., \"From local to global: A Graph RAG approach to query-focused summarization,\" arXiv preprint arXiv:2404.16130, 2024.",
        "[5] P. Sarthi et al., \"RAPTOR: Recursive abstractive processing for tree-organized retrieval,\" in Proc. Int. Conf. Learn. Represent. (ICLR), 2024.",
        "[6] N. F. Liu et al., \"Lost in the middle: How language models use long contexts,\" Trans. Assoc. Comput. Linguist. (TACL), vol. 12, pp. 157–173, 2024.",
        "[7] V. Karpukhin et al., \"Dense passage retrieval for open-domain question answering,\" in Proc. EMNLP, 2020, pp. 6769–6781.",
        "[8] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, \"RAGAS: Automated evaluation of retrieval augmented generation,\" in Proc. EACL: System Demonstrations, 2024, pp. 150–158.",
        "[9] S. Robertson and H. Zaragoza, \"The probabilistic relevance framework: BM25 and beyond,\" Found. Trends Inf. Retr., vol. 3, no. 4, pp. 333–389, 2009.",
        "[10] L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, and F. Wei, \"Multilingual E5 text embeddings: A technical report,\" arXiv preprint arXiv:2402.05672, 2024.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.28)
        p.paragraph_format.first_line_indent = Inches(-0.28)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2.5)
        _add_run(p, ref, size=8.8)

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    return OUT_DOCX


if __name__ == "__main__":
    out = build_docx()
    print(f"Generated Word report: {out} ({out.stat().st_size / 1024:.1f} KB)")
