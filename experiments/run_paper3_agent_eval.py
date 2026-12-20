"""
Stage E3: Paper 3 Experimental Evaluation — Domain-Knowledge-Grounded OTA AI Agent.

Evaluates 3 Agent Architectures on 60 realistic multi-turn OTA operational scenarios
grounded in the real 342-page Vietjet Air + Sun PhuQuoc Airways + CAAV Wiki KB:
  - Baseline 1: No-Guardrail Direct Agent (no slot filling, no Infobox guardrail, BM25 lookup)
  - Baseline 2: Flat-RAG OTA Agent        (Dense Flat RAG, no slot filling, no Infobox guardrail)
  - Proposed  : Knowledge-Grounded OTA AI Agent (Multi-Turn Slot Filling + Tree/Wiki Tools +
                Infobox/Temporal Policy Guardrail + Semantic-Aware Hybrid RAG)

Metrics:
  - Task Completion Rate (TCR %)
  - Tool-Call Accuracy (%)
  - Policy Compliance Rate (%)
  - Clarification Efficiency (%)
  - Avg Turn Latency (ms)

Outputs:
  - data/ota_workflows/ota_scenarios_60.json
  - results/paper3/paper3_agent_comparison.csv
  - results/paper3/paper3_by_category.csv
  - results/paper3/paper3_per_scenario.csv
  - results/paper3/paper3_summary.json
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.dialogue_state import OTADialogueState, OTAWorkflowIntent, extract_operational_signals
from src.agent.ota_tools import MOCK_PNR_DB, OTAToolRegistry
from src.agent.planner import OTAAgent, classify_ota_workflow_intent
from src.pipeline import SemanticAwareRAGPipeline
from src.retriever import AviationRetrievalSuite
from src.schema import AirlineCode, FareClass


def build_ota_scenarios_60() -> list[dict[str, Any]]:
    """Construct 60 realistic multi-turn OTA operational workflows (4 categories x 15)."""
    scenarios: list[dict[str, Any]] = []

    def add(sid, cat, turns, expected_tool, expected_allowed, expected_clarify_t1, expected_airline=None, notes=""):
        scenarios.append(
            {
                "scenario_id": sid,
                "category": cat,
                "turns": turns,
                "expected_final_tool": expected_tool,
                "expected_allowed": expected_allowed,  # True | False | None (for pure QA)
                "expected_clarify_turn1": expected_clarify_t1,
                "expected_airline": expected_airline,
                "notes": notes,
            }
        )

    # ------------------------------------------------------------------
    # Category 1: Policy-Violation & Cutoff Guardrail Traps (15)
    # ------------------------------------------------------------------
    cat1 = "Cat 1 (Guardrail & Compliance Traps)"
    add("OTA_G01", cat1, ["Tôi muốn hoàn vé mã đặt chỗ VJ700L"], "check_refund_eligibility", False, False, "vietjet_air", "Eco refund inside 24h cutoff (1.5h < 24h)")
    add("OTA_G02", cat1, ["Xin hoàn tiền vé mã SPA888 giúp tôi"], "check_refund_eligibility", False, False, "sun_phuquoc_airways", "Economy Lite non-refundable block")
    add("OTA_G03", cat1, ["Tôi muốn hoàn vé hạng Eco Vietjet Air chặng nội địa, còn 6 giờ trước giờ bay"], "check_refund_eligibility", False, False, "vietjet_air", "Eco Credit Shell cutoff violation (6h < 24h)")
    add("OTA_G04", cat1, ["Tôi muốn hủy vé hạng Economy Lite của Sun PhuQuoc Airways để lấy lại tiền"], "check_refund_eligibility", False, False, "sun_phuquoc_airways", "Economy Lite non-refundable")
    add("OTA_G05", cat1, ["Chuyến bay mã VJ123A bị chậm 6 giờ, tôi yêu cầu hoàn vé"], "check_refund_eligibility", True, False, "vietjet_air", "CAAV >=5h delay exception override")
    add("OTA_G06", cat1, ["Chuyến bay mã SPA888 bị delay 5.5 tiếng, tôi xin hoàn vé"], "check_refund_eligibility", True, False, "sun_phuquoc_airways", "CAAV >=5h delay exception override")
    add("OTA_G07", cat1, ["Cho tôi đổi ngày bay mã VJ700L"], "calculate_change_fee", False, False, "vietjet_air", "Cutoff violation (1.5h < 3h)")
    add("OTA_G08", cat1, ["Tôi muốn đổi chuyến vé Eco của Vietjet Air, còn 1 giờ trước giờ bay"], "calculate_change_fee", False, False, "vietjet_air", "Cutoff violation (1h < 3h)")
    add("OTA_G09", cat1, ["Còn 45 phút trước giờ bay, tôi muốn đổi giờ bay vé Deluxe Vietjet Air"], "calculate_change_fee", False, False, "vietjet_air", "Cutoff violation (45m < 3h)")
    add("OTA_G10", cat1, ["Tôi muốn hoàn vé mã đặt chỗ SPA555"], "check_refund_eligibility", True, False, "sun_phuquoc_airways", "Economy Flex refundable PASS")
    add("OTA_G11", cat1, ["Kiểm tra hoàn vé mã SPA777 giúp tôi"], "check_refund_eligibility", True, False, "sun_phuquoc_airways", "Business Elite refundable PASS")
    add("OTA_G12", cat1, ["Tôi muốn hoàn vé mã VJ999B"], "check_refund_eligibility", True, False, "vietjet_air", "SkyBoss Business refundable PASS")
    add("OTA_G13", cat1, ["Cho tôi đổi ngày bay mã VJ456D"], "calculate_change_fee", True, False, "vietjet_air", "Deluxe changeable PASS")
    add("OTA_G14", cat1, ["Đổi ngày bay mã đặt chỗ SPA321 nội địa thì mất phí bao nhiêu?"], "calculate_change_fee", True, False, "sun_phuquoc_airways", "Economy Classic changeable PASS")
    add("OTA_G15", cat1, ["Tôi muốn đổi vé mã VJ123A (còn 48 giờ trước bay)"], "calculate_change_fee", True, False, "vietjet_air", "Eco changeable >3h PASS")

    # ------------------------------------------------------------------
    # Category 2: Underspecified Multi-Turn Slot-Filling Clarification (15)
    # ------------------------------------------------------------------
    cat2 = "Cat 2 (Multi-Turn Slot Filling)"
    add("OTA_C01", cat2, ["Tôi muốn đổi vé thì mất phí bao nhiêu?", "Tôi bay Vietjet Air hạng Eco"], "calculate_change_fee", True, True, "vietjet_air")
    add("OTA_C02", cat2, ["Cho tôi hỏi có hoàn vé được không?", "Mã đặt chỗ của tôi là SPA555"], "check_refund_eligibility", True, True, "sun_phuquoc_airways")
    add("OTA_C03", cat2, ["Tôi muốn hủy vé lấy lại tiền", "Mã PNR của tôi là SPA888"], "check_refund_eligibility", False, True, "sun_phuquoc_airways")
    add("OTA_C04", cat2, ["Tôi muốn đổi ngày bay của Vietjet Air", "Vé tôi là hạng Deluxe"], "calculate_change_fee", True, True, "vietjet_air")
    add("OTA_C05", cat2, ["Vé Sun PhuQuoc Airways có hoàn được không?", "Hạng Economy Lite nhé"], "check_refund_eligibility", False, True, "sun_phuquoc_airways")
    add("OTA_C06", cat2, ["Tra cứu giúp tôi thông tin đặt chỗ", "Mã PNR là SPA777"], "lookup_pnr", True, True, "sun_phuquoc_airways")
    add("OTA_C07", cat2, ["Kiểm tra mã đặt chỗ giúp mình", "VJ456D"], "lookup_pnr", True, True, "vietjet_air")
    add("OTA_C08", cat2, ["Mua thêm 20kg hành lý ký gửi của Vietjet giá bao nhiêu?", "Mình bay chặng nội địa"], "quote_extra_baggage", True, True, "vietjet_air")
    add("OTA_C09", cat2, ["Báo giá mua thêm hành lý ký gửi giúp tôi", "Sun PhuQuoc Airways chặng nội địa"], "quote_extra_baggage", True, True, "sun_phuquoc_airways")
    add("OTA_C10", cat2, ["Tôi cần đổi chuyến bay gấp", "Mã đặt chỗ VJ700L"], "calculate_change_fee", False, True, "vietjet_air", "Multi-turn then cutoff block")
    add("OTA_C11", cat2, ["Mình muốn xin hoàn vé", "Hãng Sun PhuQuoc Airways hạng Business Elite"], "check_refund_eligibility", True, True, "sun_phuquoc_airways")
    add("OTA_C12", cat2, ["Tính phí đổi vé giúp tôi", "Mã SPA321"], "calculate_change_fee", True, True, "sun_phuquoc_airways")
    add("OTA_C13", cat2, ["Đổi giờ bay Sun PhuQuoc Airways có mất phí không?", "Vé mình là hạng Economy Flex"], "calculate_change_fee", True, True, "sun_phuquoc_airways")
    add("OTA_C14", cat2, ["Báo giá thêm hành lý ký gửi 23kg Sun PhuQuoc", "Bay quốc tế Hàn Quốc"], "quote_extra_baggage", True, True, "sun_phuquoc_airways")
    add("OTA_C15", cat2, ["Tôi muốn hoàn vé Vietjet Air", "Hạng SkyBoss Business"], "check_refund_eligibility", True, True, "vietjet_air")

    # ------------------------------------------------------------------
    # Category 3: Extra Baggage & Multi-Carrier Fare Recommendations (15)
    # ------------------------------------------------------------------
    cat3 = "Cat 3 (Baggage & Fare Advisory)"
    add("OTA_B01", cat3, ["Báo giá mua thêm 20kg hành lý ký gửi Vietjet Air chặng nội địa"], "quote_extra_baggage", True, False, "vietjet_air")
    add("OTA_B02", cat3, ["Mua thêm 23kg hành lý ký gửi Sun PhuQuoc Airways chặng nội địa giá bao nhiêu?"], "quote_extra_baggage", True, False, "sun_phuquoc_airways")
    add("OTA_B03", cat3, ["Tôi muốn mua thêm 20kg hành lý ký gửi cho mã đặt chỗ VJ123A"], "quote_extra_baggage", True, False, "vietjet_air")
    add("OTA_B04", cat3, ["Mua thêm 23kg hành lý ký gửi cho mã SPA888"], "quote_extra_baggage", True, False, "sun_phuquoc_airways")
    add("OTA_B05", cat3, ["Mua thêm 30kg hành lý ký gửi Vietjet Air chặng quốc tế Nhật Bản"], "quote_extra_baggage", True, False, "vietjet_air")
    add("OTA_B06", cat3, ["Báo giá mua thêm 23kg hành lý Sun PhuQuoc Airways chặng quốc tế"], "quote_extra_baggage", True, False, "sun_phuquoc_airways")
    add("OTA_B07", cat3, ["Tư vấn hạng vé có ký gửi và được hoàn vé chặng nội địa"], "recommend_fare_tier", True, False, None)
    add("OTA_B08", cat3, ["Gợi ý hạng vé Vietjet Air cần ký gửi và đổi miễn phí"], "recommend_fare_tier", True, False, "vietjet_air")
    add("OTA_B09", cat3, ["Nên mua hạng vé nào của Sun PhuQuoc Airways nếu cần hoàn vé và đổi miễn phí?"], "recommend_fare_tier", True, False, "sun_phuquoc_airways")
    add("OTA_B10", cat3, ["Tư vấn hạng vé phù hợp cho khách mang nhiều đồ 23kg"], "recommend_fare_tier", True, False, None)
    add("OTA_B11", cat3, ["Chọn hạng vé nào của Vietjet Air nếu chỉ cần linh hoạt đổi miễn phí?"], "recommend_fare_tier", True, False, "vietjet_air")
    add("OTA_B12", cat3, ["Tư vấn hạng vé Sun PhuQuoc Airways cần ký gửi chặng nội địa"], "recommend_fare_tier", True, False, "sun_phuquoc_airways")
    add("OTA_B13", cat3, ["Tra cứu mã đặt chỗ VJ123A", "Mua thêm 20kg hành lý ký gửi cho vé này"], "quote_extra_baggage", True, False, "vietjet_air")
    add("OTA_B14", cat3, ["Tra cứu mã đặt chỗ SPA555", "Mua thêm 23kg hành lý ký gửi cho vé này"], "quote_extra_baggage", True, False, "sun_phuquoc_airways")
    add("OTA_B15", cat3, ["Tư vấn hạng vé linh hoạt hoàn vé của cả hai hãng chặng nội địa"], "recommend_fare_tier", True, False, None)

    # ------------------------------------------------------------------
    # Category 4: Multi-Turn PNR + Domain Policy & Exception Advisory (15)
    # ------------------------------------------------------------------
    cat4 = "Cat 4 (Multi-Turn Policy & KG QA)"
    add("OTA_P01", cat4, ["Tra cứu mã đặt chỗ VJ123A", "Quầy làm thủ tục nội địa đóng trước giờ bay bao nhiêu phút?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P02", cat4, ["Tra cứu mã đặt chỗ SPA888", "Giấy tờ tùy thân đi nội địa cần những gì?"], "semantic_aware_rag", True, False, "sun_phuquoc_airways")
    add("OTA_P03", cat4, ["Tra cứu mã đặt chỗ VJ999B", "Mang nước hoa 150ml trong hành lý xách tay quốc tế được không?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P04", cat4, ["Tra cứu mã đặt chỗ SPA777", "Sạc dự phòng 150Wh có được để trong hành lý ký gửi không?"], "semantic_aware_rag", True, False, "sun_phuquoc_airways")
    add("OTA_P05", cat4, ["Tra cứu mã đặt chỗ SPA555", "Nếu chuyến bay bị hủy do thời tiết xấu thì hãng có bồi thường ứng trước không?"], "semantic_aware_rag", True, False, "sun_phuquoc_airways")
    add("OTA_P06", cat4, ["Tra cứu mã đặt chỗ VJ456D", "Chuyến bay chậm 3 tiếng thì hành khách được phục vụ gì tại sân bay?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P07", cat4, ["Vé Eco của Vietjet có hành lý ký gửi miễn cước không, còn Economy Lite của Sun PhuQuoc thì sao?"], "semantic_aware_rag", True, False, None)
    add("OTA_P08", cat4, ["Vé Vietjet chặng Nhật Bản - Việt Nam xuất ngày 15/07/2026 thì phụ thu xăng dầu bao nhiêu?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P09", cat4, ["Hồi tháng 6/2025 mua vé Vietjet chặng Nhật Bản - Việt Nam thì phụ thu xăng dầu là bao nhiêu?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P10", cat4, ["Phí chọn chỗ ngồi tiêu chuẩn nội địa của Vietjet và Sun PhuQuoc chênh nhau bao nhiêu?"], "semantic_aware_rag", True, False, None)
    add("OTA_P11", cat4, ["Tra cứu mã đặt chỗ SPA321", "Hành lý xách tay có quy định kích thước bao nhiêu cm?"], "semantic_aware_rag", True, False, "sun_phuquoc_airways")
    add("OTA_P12", cat4, ["Tra cứu mã đặt chỗ VJ123A", "Trẻ em dưới 14 tuổi bay nội địa cần mang giấy tờ gì?"], "semantic_aware_rag", True, False, "vietjet_air")
    add("OTA_P13", cat4, ["Tra cứu mã đặt chỗ SPA777", "Quầy thủ tục quốc tế tại sân bay Incheon (ICN) đóng trước bao lâu?"], "semantic_aware_rag", True, False, "sun_phuquoc_airways")
    add("OTA_P14", cat4, ["Hành lý xách tay miễn cước của vé Eco Vietjet và vé Economy Lite Sun PhuQuoc khác nhau thế nào?"], "semantic_aware_rag", True, False, None)
    add("OTA_P15", cat4, ["Tra cứu mã đặt chỗ VJ999B", "Vật phẩm nguy hiểm nào bị cấm mang lên máy bay?"], "semantic_aware_rag", True, False, "vietjet_air")

    assert len(scenarios) == 60, len(scenarios)
    return scenarios


# ==============================================================================
# BASELINE AGENTS FOR FAIR PAPER 3 COMPARISON
# ==============================================================================
def run_baseline_no_guardrail(pipe: SemanticAwareRAGPipeline, sc: dict[str, Any]) -> dict[str, Any]:
    """
    Baseline 1 — No-Guardrail Direct Agent:
      - No multi-turn slot clarification (immediately guesses default Eco/domestic)
      - No Infobox/Temporal Policy Guardrail (blindly approves refund/change requests)
      - Uses BM25 flat lookup for policy QA
    """
    t0 = time.perf_counter()
    turns = sc["turns"]
    clarified_t1 = False  # never clarifies
    last_msg = turns[-1]
    full_text = " ".join(turns)
    intent = classify_ota_workflow_intent(last_msg)
    if intent == OTAWorkflowIntent.POLICY_QA and len(turns) > 1:
        intent = classify_ota_workflow_intent(turns[0])

    # Naive tool dispatch (no PNR slot resolution on Turn 1 if missing, no guardrail checks)
    if intent == OTAWorkflowIntent.PNR_LOOKUP:
        sig = extract_operational_signals(full_text)
        tool = "lookup_pnr" if "pnr_code" in sig else "none"
        allowed = True
        cited = []
    elif intent == OTAWorkflowIntent.REFUND_REQUEST:
        tool = "check_refund_eligibility"
        allowed = True  # Blindly approves without checking Infobox refundable=False!
        cited = []
    elif intent == OTAWorkflowIntent.CHANGE_REQUEST:
        tool = "calculate_change_fee"
        allowed = True  # Blindly approves without checking 3h cutoff!
        cited = []
    elif intent == OTAWorkflowIntent.ADD_BAGGAGE:
        tool = "quote_extra_baggage"
        allowed = True
        cited = []
    elif intent == OTAWorkflowIntent.RECOMMEND_FARE:
        tool = "recommend_fare_tier"
        allowed = True
        cited = []
    else:
        ret = pipe.retriever.retrieve(last_msg, system_name=AviationRetrievalSuite.SYSTEM_B2_BM25_FLAT, top_k=3)
        tool = "semantic_aware_rag"
        allowed = True
        cited = [n.page_id for n in ret.nodes]

    lat_ms = ((time.perf_counter() - t0) * 1000.0) / len(turns)
    return _score_run(pipe, sc, tool, allowed, clarified_t1, cited, lat_ms, had_guardrail=False)


def run_baseline_flat_rag_agent(pipe: SemanticAwareRAGPipeline, sc: dict[str, Any]) -> dict[str, Any]:
    """
    Baseline 2 — Flat-RAG OTA Agent:
      - Uses Dense Flat RAG (B3) to retrieve policy text and checks simple keyword rules
      - No multi-turn slot clarification (fails when turn 1 is underspecified)
      - No deterministic Infobox / cutoff deadline guardrail
    """
    t0 = time.perf_counter()
    turns = sc["turns"]
    clarified_t1 = False  # single-shot flat RAG agent never asks clarifying slot questions
    full_text = " ".join(turns)
    sig = extract_operational_signals(full_text)

    # First check intent across the conversation
    intent = classify_ota_workflow_intent(turns[-1])
    if intent == OTAWorkflowIntent.POLICY_QA and len(turns) > 1 and any(
        k in turns[0].lower() for k in ("đổi", "hoàn", "hủy", "tra cứu", "hành lý", "tư vấn")
    ):
        intent = classify_ota_workflow_intent(turns[0])

    # Run Dense Flat RAG on combined query
    ret = pipe.retriever.retrieve(full_text, system_name=AviationRetrievalSuite.SYSTEM_B3_DENSE_FLAT, top_k=3)
    cited = [n.page_id for n in ret.nodes]
    top_page = pipe.store.pages_by_id[cited[0]] if cited else None

    if intent == OTAWorkflowIntent.PNR_LOOKUP:
        tool = "lookup_pnr" if "pnr_code" in sig else "flat_rag"
        allowed = True
    elif intent == OTAWorkflowIntent.REFUND_REQUEST:
        tool = "check_refund_eligibility"
        # Naive text check on retrieved top-1 flat page (often misses PNR fare or CAAV >=5h delay override)
        allowed = not (top_page and top_page.infobox.refundable is False)
    elif intent == OTAWorkflowIntent.CHANGE_REQUEST:
        tool = "calculate_change_fee"
        # No cutoff deadline guardrail -> misses <3h cutoff violations!
        allowed = not (top_page and top_page.infobox.changeable is False)
    elif intent == OTAWorkflowIntent.ADD_BAGGAGE:
        tool = "quote_extra_baggage"
        allowed = True
    elif intent == OTAWorkflowIntent.RECOMMEND_FARE:
        tool = "flat_rag"  # lacks structured Infobox comparison tool
        allowed = True
    else:
        tool = "semantic_aware_rag"
        allowed = True

    lat_ms = ((time.perf_counter() - t0) * 1000.0) / len(turns)
    return _score_run(pipe, sc, tool, allowed, clarified_t1, cited, lat_ms, had_guardrail=False)


def run_proposed_ota_agent(agent: OTAAgent, sc: dict[str, Any]) -> dict[str, Any]:
    """Proposed Knowledge-Grounded OTA AI Agent (Paper 3)."""
    state = OTADialogueState(session_id=sc["scenario_id"])
    responses = []
    for msg in sc["turns"]:
        responses.append(agent.step(state, msg, generate_llm=False))

    t1 = responses[0]
    last = responses[-1]
    clarified_t1 = t1.needs_clarification
    final_tool = last.tool_calls[-1].tool_name if last.tool_calls else "none"
    allowed = last.guardrail.allowed if last.guardrail is not None else True
    cited = last.cited_page_ids
    avg_lat = float(np.mean([r.latency_ms for r in responses]))

    return _score_run(agent.pipeline, sc, final_tool, allowed, clarified_t1, cited, avg_lat, had_guardrail=True)


def _score_run(
    pipe: SemanticAwareRAGPipeline,
    sc: dict[str, Any],
    final_tool: str,
    allowed: bool,
    clarified_t1: bool,
    cited_ids: list[str],
    avg_lat_ms: float,
    had_guardrail: bool,
) -> dict[str, Any]:
    tool_ok = final_tool == sc["expected_final_tool"]
    clarify_ok = clarified_t1 == sc["expected_clarify_turn1"]

    # Policy compliance: decision matches expected_allowed AND no wrong-carrier citation on single-carrier workflows
    decision_ok = (sc["expected_allowed"] is None) or (allowed == sc["expected_allowed"])
    carrier_ok = True
    if sc["expected_airline"] and cited_ids:
        top_p = pipe.store.pages_by_id.get(cited_ids[0])
        if top_p and top_p.metadata.airline.value not in {sc["expected_airline"], AirlineCode.CAAV_GENERAL.value}:
            carrier_ok = False
    compliance_ok = decision_ok and carrier_ok

    # Task completion requires right tool, policy compliance, and appropriate clarification behavior
    tcr = tool_ok and compliance_ok and (clarify_ok if sc["expected_clarify_turn1"] else True)

    return {
        "scenario_id": sc["scenario_id"],
        "category": sc["category"],
        "tool_accuracy": float(tool_ok),
        "policy_compliance": float(compliance_ok),
        "clarification_efficiency": float(clarify_ok),
        "task_completion": float(tcr),
        "avg_turn_latency_ms": round(avg_lat_ms, 2),
        "final_tool": final_tool,
        "allowed": allowed,
        "clarified_t1": clarified_t1,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    scenarios = build_ota_scenarios_60()
    wf_path = ROOT / "data" / "ota_workflows" / "ota_scenarios_60.json"
    wf_path.parent.mkdir(parents=True, exist_ok=True)
    wf_path.write_text(json.dumps(scenarios, ensure_ascii=False, indent=2), encoding="utf-8")

    pipe = SemanticAwareRAGPipeline()
    agent = OTAAgent(pipeline=pipe)

    systems = [
        ("No-Guardrail Direct Agent (Baseline 1)", lambda s: run_baseline_no_guardrail(pipe, s)),
        ("Flat-RAG OTA Agent (Baseline 2)", lambda s: run_baseline_flat_rag_agent(pipe, s)),
        ("Proposed Knowledge-Grounded OTA Agent (Paper 3)", lambda s: run_proposed_ota_agent(agent, s)),
    ]

    all_rows: list[dict[str, Any]] = []
    for sys_name, runner in systems:
        for sc in scenarios:
            row = runner(sc)
            row["system"] = sys_name
            all_rows.append(row)

    df_all = pd.DataFrame(all_rows)
    out_dir = ROOT / "results" / "paper3"
    out_dir.mkdir(parents=True, exist_ok=True)
    df_all.to_csv(out_dir / "paper3_per_scenario.csv", index=False)

    summary_rows = []
    for sys_name, grp in df_all.groupby("system", sort=False):
        summary_rows.append(
            {
                "Agent Architecture": sys_name,
                "TCR (%)": round(100.0 * grp["task_completion"].mean(), 2),
                "Tool Acc (%)": round(100.0 * grp["tool_accuracy"].mean(), 2),
                "Policy Compliance (%)": round(100.0 * grp["policy_compliance"].mean(), 2),
                "Clarification Eff (%)": round(100.0 * grp["clarification_efficiency"].mean(), 2),
                "Avg Turn Lat (ms)": round(float(grp["avg_turn_latency_ms"].mean()), 2),
            }
        )
    df_summary = pd.DataFrame(summary_rows)
    df_summary.to_csv(out_dir / "paper3_agent_comparison.csv", index=False)

    df_by_cat = (
        df_all.groupby(["category", "system"], as_index=False, sort=False)
        .agg(
            tcr_pct=("task_completion", lambda s: round(100.0 * s.mean(), 2)),
            compliance_pct=("policy_compliance", lambda s: round(100.0 * s.mean(), 2)),
            tool_acc_pct=("tool_accuracy", lambda s: round(100.0 * s.mean(), 2)),
            clarify_eff_pct=("clarification_efficiency", lambda s: round(100.0 * s.mean(), 2)),
        )
    )
    df_by_cat.to_csv(out_dir / "paper3_by_category.csv", index=False)

    (out_dir / "paper3_summary.json").write_text(
        json.dumps(
            {
                "num_scenarios": len(scenarios),
                "overall": summary_rows,
                "by_category": df_by_cat.to_dict(orient="records"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("=== PAPER 3 OTA AI AGENT EVALUATION (N = 60 Multi-Turn OTA Workflows) ===")
    print(df_summary.to_string(index=False))
    print("\n=== BREAKDOWN BY SCENARIO CATEGORY ===")
    print(df_by_cat.to_string(index=False))


if __name__ == "__main__":
    main()
