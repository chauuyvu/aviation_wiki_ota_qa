"""
Stage E2: Interactive Streamlit Demo for the Aviation Wiki-Based Semantic Knowledge Framework.

Showcases all three stages of the research roadmap in one web interface:
  - Tab 1 (Paper 3): Domain-Knowledge-Grounded OTA AI Agent (Multi-Turn Slot Filling,
                     Operational OTA Tools, and Infobox/Temporal Policy Guardrail)
  - Tab 2 (Paper 2): Side-by-Side Comparison of Flat RAG vs. Proposed Semantic-Aware Hybrid RAG
  - Tab 3 (Paper 1): Interactive Explorer of the 342-Page Aviation Wiki KB, Semantic Tree & 1-Hop KG

Run locally:
  streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.dialogue_state import OTADialogueState
from src.agent.ota_tools import MOCK_PNR_DB
from src.agent.planner import OTAAgent
from src.pipeline import SemanticAwareRAGPipeline
from src.retriever import AviationRetrievalSuite

st.set_page_config(
    page_title="Aviation Wiki OTA AI Framework — Demo",
    page_icon="✈️",
    layout="wide",
)


@st.cache_resource(show_spinner="Đang tải mô hình Multilingual E5-small & 342 trang Aviation Wiki KB...")
def load_system() -> tuple[SemanticAwareRAGPipeline, OTAAgent]:
    pipe = SemanticAwareRAGPipeline()
    agent = OTAAgent(pipeline=pipe)
    return pipe, agent


pipe, agent = load_system()
store = pipe.store
tree_stats = store.tree.summary_stats()
kg_stats = store.kg_stats()

# ==============================================================================
# SIDEBAR
# ==============================================================================
with st.sidebar:
    st.title("✈️ Aviation Wiki OTA")
    st.caption("Framework tích hợp Paper 1 (Wiki KB) → Paper 2 (Semantic RAG) → Paper 3 (OTA AI Agent)")

    c1, c2 = st.columns(2)
    c1.metric("Wiki Pages", len(store.pages))
    c2.metric("Tree Nodes", tree_stats["total_tree_nodes"])
    c3, c4 = st.columns(2)
    c3.metric("KG Links", kg_stats["kg_semantic_edges"])
    c4.metric("LLM Mode", pipe.llm.backend)

    st.divider()
    st.subheader("Mã PNR mẫu (OTA Test DB)")
    pnr_rows = [
        {
            "PNR": k,
            "Hãng": v["airline"].value.replace("_airways", "").replace("_air", ""),
            "Hạng": v["fare_class"].value,
            "Còn (h)": v["hours_before_departure"],
        }
        for k, v in MOCK_PNR_DB.items()
    ]
    st.dataframe(pd.DataFrame(pnr_rows), hide_index=True, use_container_width=True)

    if st.button("🔄 Tạo phiên chat OTA mới", use_container_width=True):
        st.session_state.ota_state = OTADialogueState()
        st.session_state.ota_turns = []
        st.rerun()

if "ota_state" not in st.session_state:
    st.session_state.ota_state = OTADialogueState()
if "ota_turns" not in st.session_state:
    st.session_state.ota_turns = []

st.title("An Aviation Wiki-Based Semantic Knowledge Framework for OTA Systems")
tab1, tab2, tab3 = st.tabs(
    [
        "🤖 Tab 1: OTA AI Agent (Paper 3)",
        "🔍 Tab 2: So sánh Flat RAG vs. Proposed (Paper 2)",
        "📚 Tab 3: Khám phá Wiki KB & KG (Paper 1)",
    ]
)

# ==============================================================================
# TAB 1: OTA AI AGENT (MULTI-TURN + TOOLS + POLICY GUARDRAIL)
# ==============================================================================
with tab1:
    st.subheader("Trợ lý Nghiệp vụ OTA có kiểm chứng Policy Guardrail")
    st.caption("Hỗ trợ hội thoại nhiều lượt (Slot Filling), tra cứu PNR, kiểm tra hoàn/đổi vé, báo giá hành lý và tư vấn hạng vé đối chiếu trực tiếp Infobox.")

    preset_cols = st.columns(4)
    presets = [
        ("🚫 Hoàn vé VJ123A (Guardrail)", "Tôi muốn hoàn vé mã đặt chỗ VJ123A"),
        ("⏱️ Đổi vé VJ700L sát giờ (1.5h)", "Cho tôi đổi ngày bay mã VJ700L"),
        ("💬 Test hỏi lại slot thiếu", "Tôi muốn đổi vé thì mất phí bao nhiêu?"),
        ("🎯 Tư vấn hạng vé", "Tư vấn hạng vé có ký gửi và được hoàn vé chặng nội địa"),
    ]
    triggered_prompt = None
    for col, (label, text) in zip(preset_cols, presets):
        if col.button(label, use_container_width=True):
            triggered_prompt = text

    col_chat, col_state = st.columns([2.2, 1.0])

    with col_state:
        st.markdown("#### Trạng thái hội thoại (Slots)")
        s: OTADialogueState = st.session_state.ota_state
        slot_data = {
            "Lượt chat": s.turn_count,
            "Mã PNR": s.pnr_code or "—",
            "Hãng bay": s.airline.value if s.airline else "—",
            "Hạng vé": s.fare_class.value if s.fare_class else "—",
            "Tuyến": s.route_scope or "—",
            "Nghiệp vụ": s.workflow_intent.value if s.workflow_intent else "—",
            "Đang chờ slot": s.pending_slot or "Không",
            "Còn trước bay (h)": s.hours_before_departure if s.hours_before_departure is not None else "—",
        }
        st.table(pd.DataFrame(list(slot_data.items()), columns=["Slot", "Giá trị"]))

    with col_chat:
        for turn in st.session_state.ota_turns:
            with st.chat_message("user"):
                st.markdown(turn.user_message)
            with st.chat_message("assistant"):
                if turn.guardrail:
                    if turn.guardrail.status == "PASS":
                        st.success(f"Guardrail: PASS — {turn.guardrail.reason}")
                    elif turn.guardrail.status == "WARNING":
                        st.warning(f"Guardrail: WARNING — {turn.guardrail.reason}")
                    else:
                        st.error(f"Guardrail: BLOCKED — {turn.guardrail.reason}")
                st.markdown(turn.response_text)
                if turn.tool_calls:
                    with st.expander(f"Chi tiết Tool Calls ({len(turn.tool_calls)}) · {turn.latency_ms:.1f} ms"):
                        for tc in turn.tool_calls:
                            st.write(f"- **`{tc.tool_name}`** `{tc.arguments}` → {tc.result_summary}")

        user_input = st.chat_input("Nhập yêu cầu OTA (vd: 'Tra cứu mã SPA555', 'Tôi muốn hoàn vé mã VJ123A bị chậm 6 tiếng')...")
        msg = triggered_prompt or user_input
        if msg:
            resp = agent.step(st.session_state.ota_state, msg)
            st.session_state.ota_turns.append(resp)
            st.rerun()

# ==============================================================================
# TAB 2: SIDE-BY-SIDE FLAT RAG VS PROPOSED SEMANTIC-AWARE RAG
# ==============================================================================
with tab2:
    st.subheader("So sánh trực tiếp Flat RAG vs. Proposed Semantic-Aware RAG (C1+C2+C3)")
    sample_qs = [
        "Vé Eco của Vietjet có hành lý ký gửi miễn cước không, còn Economy Lite của Sun PhuQuoc thì sao?",
        "Vé Vietjet chặng Nhật Bản - Việt Nam xuất ngày 15/07/2026 thì phụ thu xăng dầu bao nhiêu?",
        "Chuyến Sun PhuQuoc bị hủy vì thời tiết xấu thì hãng có phải bồi thường ứng trước không?",
        "Đi Sun PhuQuoc vé rẻ nhất mang nước hoa 100ml và sạc dự phòng trong hành lý xách tay được không?",
    ]
    picked = st.selectbox("Chọn câu hỏi mẫu thử thách (Tier 3 / Tier 4):", sample_qs)
    q_custom = st.text_input("Hoặc nhập câu hỏi bất kỳ:", value=picked)
    baseline_choice = st.radio(
        "Chọn Baseline so sánh:",
        [AviationRetrievalSuite.SYSTEM_B3_DENSE_FLAT, AviationRetrievalSuite.SYSTEM_B4_HYBRID_FLAT, AviationRetrievalSuite.SYSTEM_B2_BM25_FLAT],
        horizontal=True,
    )

    if st.button("🚀 Chạy so sánh song song", type="primary"):
        res_base = pipe.answer(q_custom, system_name=baseline_choice, top_k=5)
        res_prop = pipe.answer(q_custom, system_name=AviationRetrievalSuite.SYSTEM_PROPOSED, top_k=3)

        if res_prop.extracted_entities:
            ent = res_prop.extracted_entities
            st.info(
                f"**Hybrid NLU:** target_airlines=`{[a.value for a in ent.target_airlines]}` | "
                f"other=`{[a.value for a in ent.mentioned_other_airlines]}` | "
                f"fares=`{[f.value for f in ent.fare_classes]}` | "
                f"ref_year=`{ent.ref_year}` | intent=`{ent.intent.value}` | "
                f"Semantic Tree pruned: `{res_prop.pruned_candidate_count}/342` trang (fallback={res_prop.fallback_level})"
            )

        left, right = st.columns(2)
        with left:
            st.markdown(f"### Baseline: `{baseline_choice}`")
            st.caption(f"Latency: {res_base.retrieval_latency_ms:.2f} ms | Top-5 trang truy xuất:")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Page ID": n.page_id,
                            "Airline": store.pages_by_id[n.page_id].metadata.airline.value,
                            "Status": store.pages_by_id[n.page_id].metadata.status.value,
                            "Score": round(n.score, 4),
                        }
                        for n in res_base.retrieved_nodes
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
            st.markdown("**Câu trả lời (Grounded):**")
            st.markdown(res_base.answer)

        with right:
            st.markdown("### Proposed Semantic-Aware RAG (C1+C2+C3)")
            st.caption(f"Latency: {res_prop.retrieval_latency_ms:.2f} ms | 3 trang Tree + tối đa 2 trang 1-Hop KG:")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Page ID": n.page_id,
                            "Source": n.source,
                            "KG Rel": n.via_relation.value if n.via_relation else "—",
                            "Airline": store.pages_by_id[n.page_id].metadata.airline.value,
                            "Score": round(n.score, 4),
                        }
                        for n in res_prop.retrieved_nodes
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
            st.markdown("**Câu trả lời (Grounded + Infobox + KG):**")
            st.markdown(res_prop.answer)

# ==============================================================================
# TAB 3: WIKI KB & LIGHTWEIGHT KG EXPLORER (PAPER 1)
# ==============================================================================
with tab3:
    st.subheader("Khám phá 342 trang Aviation Wiki KB & Đồ thị Tri thức nhẹ (727 cạnh)")
    f1, f2, f3, f4 = st.columns(4)
    airlines_all = sorted({p.metadata.airline.value for p in store.pages})
    services_all = sorted({p.metadata.service.value for p in store.pages})
    sel_air = f1.selectbox("Hãng / Cơ quan", ["Tất cả"] + airlines_all)
    sel_svc = f2.selectbox("Dịch vụ", ["Tất cả"] + services_all)
    sel_status = f3.selectbox("Trạng thái", ["Tất cả", "active", "superseded"])
    kw = f4.text_input("Tìm từ khóa tiêu đề / nội dung")

    filtered = [
        p
        for p in store.pages
        if (sel_air == "Tất cả" or p.metadata.airline.value == sel_air)
        and (sel_svc == "Tất cả" or p.metadata.service.value == sel_svc)
        and (sel_status == "Tất cả" or p.metadata.status.value == sel_status)
        and (not kw.strip() or kw.lower() in (p.title + " " + p.body).lower())
    ]
    st.caption(f"Tìm thấy **{len(filtered)}** / {len(store.pages)} trang Wiki.")

    if filtered:
        df_list = pd.DataFrame(
            [
                {
                    "Page ID": p.page_id,
                    "Airline": p.metadata.airline.value,
                    "Service": p.metadata.service.value,
                    "Fare": p.metadata.fare_class.value,
                    "Route": p.metadata.route_scope,
                    "Status": p.metadata.status.value,
                    "Title": p.title,
                }
                for p in filtered
            ]
        )
        st.dataframe(df_list, hide_index=True, use_container_width=True, height=260)

        sel_id = st.selectbox("Xem chi tiết trang Wiki & láng giềng 1-hop KG:", [p.page_id for p in filtered])
        page = store.pages_by_id[sel_id]
        c_left, c_right = st.columns([1.6, 1.0])
        with c_left:
            st.markdown(f"#### `[{page.page_id}]` {page.title}")
            st.caption(f"Tree Path: `{page.tree_path}` | Route: `{page.metadata.route_scope}` | Hiệu lực: `{page.metadata.temporal.format_period()}` ({page.metadata.status.value})")
            st.markdown(f"**Tóm tắt:** {page.summary}")
            st.markdown(f"**Chi tiết:** {page.body}")
            st.caption(f"Nguồn: {page.source_ref}")
        with c_right:
            st.markdown("**Infobox chuẩn hóa:**")
            st.json(page.infobox.to_compact_dict())
            nbrs = store.get_1hop_neighbors(page.page_id, ref_year=2026, exclude_superseded=False)
            st.markdown(f"**Liên kết 1-hop KG ({len(nbrs)} cạnh):**")
            if nbrs:
                st.dataframe(
                    pd.DataFrame(
                        [{"Relation": rel.value, "Target ID": nbr.page_id, "Title": nbr.title[:60]} for nbr, rel, _ in nbrs]
                    ),
                    hide_index=True,
                    use_container_width=True,
                )
            else:
                st.caption("Không có liên kết đi ra.")
