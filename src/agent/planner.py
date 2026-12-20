"""
Stage E1 (Part 4): Domain-Knowledge-Grounded OTA AI Agent Planner (Paper 3).

Orchestrates:
  1. Multi-Turn Dialogue State & Slot Filling (targeted clarification when slots missing)
  2. Operational OTA Tool Execution (PNR lookup, refund, change fee, extra baggage, fare advisor)
  3. Infobox & Temporal Policy-Compliance Guardrail Verification
  4. Semantic-Aware Hybrid RAG (Paper 2) for open-ended & multi-hop policy advisory

Also exposes two clean Paper 3 baseline agents (NoGuardrailAgent, FlatRAGOTAAgent)
for fair head-to-head evaluation in experiments/run_paper3_agent_eval.py.
"""

from __future__ import annotations

import time
from typing import Optional

from src.agent.dialogue_state import (
    AgentTurnResponse,
    GuardrailVerdict,
    OTADialogueState,
    OTAWorkflowIntent,
    ToolCallRecord,
    extract_operational_signals,
)
from src.agent.guardrails import PolicyGuardrail
from src.agent.ota_tools import OTAToolRegistry
from src.pipeline import SemanticAwareRAGPipeline
from src.retriever import AviationRetrievalSuite
from src.schema import AirlineCode, FareClass, RouteScope


def classify_ota_workflow_intent(message: str, current_intent: Optional[OTAWorkflowIntent] = None, pending_slot: Optional[str] = None) -> OTAWorkflowIntent:
    """Classify the user's operational OTA workflow intent (preserving active workflow during slot filling)."""
    low = message.lower()

    # When awaiting a clarification slot, answering with a PNR/airline/fare/route stays in current workflow
    # unless the user explicitly asks to switch to a new operational action.
    explicit_switch_pnr = any(k in low for k in ("tra cứu", "kiểm tra mã", "thông tin vé của tôi", "thông tin đặt chỗ"))
    if any(k in low for k in ("tư vấn hạng vé", "nên mua hạng", "chọn hạng vé nào", "gợi ý hạng vé", "hạng nào phù hợp")):
        return OTAWorkflowIntent.RECOMMEND_FARE
    if any(k in low for k in ("mua thêm hành lý", "thêm hành lý ký gửi", "báo giá hành lý", "báo giá thêm hành lý", "mua gói hành lý", "mua thêm 15kg", "mua thêm 20kg", "mua thêm 23kg", "mua thêm 30kg")):
        return OTAWorkflowIntent.ADD_BAGGAGE
    if any(k in low for k in ("hoàn vé", "hủy vé", "trả vé", "xin hoàn tiền", "có được hoàn", "có hoàn được")):
        return OTAWorkflowIntent.REFUND_REQUEST
    if any(k in low for k in ("đổi vé", "đổi ngày bay", "đổi giờ bay", "đổi chuyến", "tính phí đổi")):
        return OTAWorkflowIntent.CHANGE_REQUEST
    if explicit_switch_pnr:
        return OTAWorkflowIntent.PNR_LOOKUP

    if pending_slot is not None and current_intent is not None:
        return current_intent

    if any(k in low for k in ("mã đặt chỗ", "pnr")):
        return OTAWorkflowIntent.PNR_LOOKUP

    return OTAWorkflowIntent.POLICY_QA


class OTAAgent:
    """Proposed Domain-Knowledge-Grounded OTA AI Agent (Paper 3)."""

    def __init__(self, pipeline: Optional[SemanticAwareRAGPipeline] = None) -> None:
        self.pipeline = pipeline or SemanticAwareRAGPipeline()
        self.store = self.pipeline.store
        self.nlu = self.pipeline.retriever.nlu
        self.tools = OTAToolRegistry(self.store)
        self.guardrail = PolicyGuardrail(self.store)

    def _update_state_from_message(self, state: OTADialogueState, message: str) -> OTAWorkflowIntent:
        entities, ref_date = self.nlu.extract(message)
        signals = extract_operational_signals(message)

        if "pnr_code" in signals:
            if state.pending_slot is None and state.pnr_code not in (None, signals["pnr_code"]):
                # Switching to another booking: drop slots that belong to the previous one
                state.passenger_name = state.airline = state.fare_class = state.route_scope = None
                state.hours_before_departure = state.flight_delayed_hours = None
            state.pnr_code = signals["pnr_code"]
        if "extra_baggage_kg" in signals:
            state.extra_baggage_kg = signals["extra_baggage_kg"]
        if "flight_delayed_hours" in signals:
            state.flight_delayed_hours = signals["flight_delayed_hours"]
        if "hours_before_departure" in signals:
            state.hours_before_departure = signals["hours_before_departure"]
        for flag in ("needs_checked_baggage", "needs_refundable", "needs_free_change"):
            if flag in signals:
                setattr(state, flag, signals[flag])

        if entities.target_airlines and len(entities.target_airlines) == 1:
            state.airline = entities.target_airlines[0]
        if entities.fare_classes:
            state.fare_class = entities.fare_classes[0]
        if entities.route_scope is not None:
            state.route_scope = entities.route_scope.value
        if entities.services:
            state.service_domain = entities.services[0]
        if ref_date is not None:
            state.ref_date = ref_date

        intent = classify_ota_workflow_intent(message, state.workflow_intent, state.pending_slot)
        state.workflow_intent = intent
        return intent

    def step(self, state: OTADialogueState, message: str, generate_llm: bool = False) -> AgentTurnResponse:
        """Process one user turn with slot filling, tool execution, guardrail check, and RAG fallback."""
        t0 = time.perf_counter()
        state.turn_count += 1
        state.history.append({"role": "user", "content": message})

        intent = self._update_state_from_message(state, message)
        tool_calls: list[ToolCallRecord] = []

        # Step 1: If a PNR code was provided (or already active without airline/fare), auto-populate via lookup_pnr
        if state.pnr_code and (
            intent == OTAWorkflowIntent.PNR_LOOKUP
            or state.pnr_code in message.upper()
            or state.airline is None
            or state.fare_class is None
        ):
            pnr_res = self.tools.lookup_pnr(state.pnr_code)
            tool_calls.append(
                ToolCallRecord(
                    tool_name="lookup_pnr",
                    arguments={"pnr_code": state.pnr_code},
                    result_summary=(
                        f"{pnr_res.get('airline_name')} | {pnr_res.get('fare_name')} | {pnr_res.get('route')}"
                        if pnr_res.get("found")
                        else pnr_res.get("error", "")
                    ),
                    cited_page_ids=pnr_res.get("cited_page_ids", []),
                    success=bool(pnr_res.get("found")),
                )
            )
            if pnr_res.get("found"):
                state.passenger_name = pnr_res["passenger_name"]
                state.airline = pnr_res["airline"]
                state.fare_class = pnr_res["fare_class"]
                state.route_scope = pnr_res["route_scope"]
                if state.hours_before_departure is None:
                    state.hours_before_departure = pnr_res["hours_before_departure"]
            elif intent == OTAWorkflowIntent.PNR_LOOKUP:
                verdict = GuardrailVerdict(allowed=False, status="WARNING", reason=pnr_res["error"])
                resp = AgentTurnResponse(
                    turn_index=state.turn_count,
                    user_message=message,
                    workflow_intent=intent,
                    tool_calls=tool_calls,
                    guardrail=verdict,
                    response_text=pnr_res["error"],
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                )
                state.history.append({"role": "assistant", "content": resp.response_text})
                return resp

            if intent == OTAWorkflowIntent.PNR_LOOKUP and pnr_res.get("found"):
                verdict = self.guardrail.verify_action(intent, state, pnr_res, pnr_res["cited_page_ids"])
                text = (
                    f"**Thông tin đặt chỗ `{pnr_res['pnr_code']}`** (Hành khách: {pnr_res['passenger_name']}):\n"
                    f"- **Hãng bay / Chuyến bay:** {pnr_res['airline_name']} — `{pnr_res['flight_no']}` ({pnr_res['route']})\n"
                    f"- **Hạng vé:** {pnr_res['fare_name']} | Ngày bay: `{pnr_res['departure_date']}`\n"
                    f"- **Hành lý xách tay:** {pnr_res['carry_on_summary']}\n"
                    f"- **Hành lý ký gửi:** {pnr_res['checked_summary']}\n"
                    f"- **Nguồn kiểm chứng:** {', '.join(f'[{x}]' for x in pnr_res['cited_page_ids'])}"
                )
                state.pending_slot = None
                resp = AgentTurnResponse(
                    turn_index=state.turn_count,
                    user_message=message,
                    workflow_intent=intent,
                    tool_calls=tool_calls,
                    guardrail=verdict,
                    cited_page_ids=pnr_res["cited_page_ids"],
                    response_text=text,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                )
                state.history.append({"role": "assistant", "content": text})
                return resp

        # Step 2: Check for missing required slots before running operational tools
        missing = state.missing_slots_for_intent(intent)
        if missing:
            q_text, slot_label = state.build_clarification_question(missing, intent)
            state.pending_slot = slot_label
            state.clarification_turns += 1
            resp = AgentTurnResponse(
                turn_index=state.turn_count,
                user_message=message,
                workflow_intent=intent,
                needs_clarification=True,
                clarification_slot=slot_label,
                tool_calls=tool_calls,
                response_text=q_text,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
            state.history.append({"role": "assistant", "content": q_text})
            return resp

        state.pending_slot = None
        route = state.route_scope or "domestic"

        # Step 3: Execute operational tool + Policy Guardrail verification
        if intent == OTAWorkflowIntent.REFUND_REQUEST:
            res = self.tools.check_refund_eligibility(state.airline, state.fare_class, route, state.ref_date)  # type: ignore[arg-type]
            tool_calls.append(
                ToolCallRecord(
                    tool_name="check_refund_eligibility",
                    arguments={"airline": state.airline.value, "fare_class": state.fare_class.value, "route_scope": route},  # type: ignore[union-attr]
                    result_summary=res.get("summary", ""),
                    cited_page_ids=res.get("cited_page_ids", []),
                    success=bool(res.get("found")),
                )
            )
            verdict = self.guardrail.verify_action(intent, state, res, res.get("cited_page_ids", []))
            if not verdict.allowed:
                text = (
                    f"**Không thể thực hiện hoàn vé tự nguyện.**\n"
                    f"- {verdict.reason}\n"
                    f"- **Quy định chính thức:** {res.get('summary', '')} [{res.get('page_id', '')}]"
                )
            elif verdict.status == "WARNING":
                title = (
                    "Đủ điều kiện hoàn vé theo diện ngoại lệ chậm/hủy chuyến!"
                    if (state.flight_delayed_hours or 0.0) >= 5.0
                    else "Chỉ được hoàn bảo lưu định danh (Credit Shell), không hoàn tiền mặt."
                )
                text = (
                    f"**{title}**\n"
                    f"- {verdict.reason}\n"
                    f"- **Quy định gốc hạng vé:** {res.get('summary', '')} [{res.get('page_id', '')}]"
                )
            else:
                fee_str = f"{res['fee_vnd']:,} VNĐ" if res.get("fee_vnd") is not None else "theo biểu phí hạng vé"
                text = (
                    f"**Đủ điều kiện hoàn vé** (Guardrail: `PASS`):\n"
                    f"- **Chính sách:** {res.get('title')}\n"
                    f"- **Chi tiết:** {res.get('summary')} (Phí tham chiếu: {fee_str})\n"
                    f"- **Nguồn kiểm chứng:** [{res.get('page_id')}]"
                )
            return self._finalize(state, message, intent, tool_calls, verdict, res.get("cited_page_ids", []), text, t0)

        if intent == OTAWorkflowIntent.CHANGE_REQUEST:
            res = self.tools.calculate_change_fee(state.airline, state.fare_class, route, state.ref_date)  # type: ignore[arg-type]
            tool_calls.append(
                ToolCallRecord(
                    tool_name="calculate_change_fee",
                    arguments={"airline": state.airline.value, "fare_class": state.fare_class.value, "route_scope": route},  # type: ignore[union-attr]
                    result_summary=res.get("summary", ""),
                    cited_page_ids=res.get("cited_page_ids", []),
                    success=bool(res.get("found")),
                )
            )
            verdict = self.guardrail.verify_action(intent, state, res, res.get("cited_page_ids", []))
            if not verdict.allowed:
                text = (
                    f"**Không thể thực hiện đổi vé theo yêu cầu hiện tại.**\n"
                    f"- {verdict.reason}\n"
                    f"- **Quy định chính thức:** {res.get('summary', '')} [{res.get('page_id', '')}]"
                )
            else:
                fee_str = (
                    "Miễn phí đổi (chỉ thu chênh lệch giá vé nếu có)"
                    if res.get("fee_vnd") == 0
                    else (f"{res['fee_vnd']:,} VNĐ + chênh lệch giá vé" if res.get("fee_vnd") else "theo điều kiện hạng vé + chênh lệch")
                )
                extra_fee_line = f"\n- **Biểu phí tham chiếu:** {res['fee_source_summary']}" if res.get("fee_source_summary") else ""
                text = (
                    f"**Đủ điều kiện đổi vé** (Guardrail: `PASS`):\n"
                    f"- **Chính sách:** {res.get('title')}\n"
                    f"- **Phí đổi dự kiến:** {fee_str}{extra_fee_line}\n"
                    f"- **Quy định chi tiết:** {res.get('summary')}\n"
                    f"- **Nguồn kiểm chứng:** {', '.join(f'[{x}]' for x in res.get('cited_page_ids', []))}"
                )
            return self._finalize(state, message, intent, tool_calls, verdict, res.get("cited_page_ids", []), text, t0)

        if intent == OTAWorkflowIntent.ADD_BAGGAGE:
            kg = state.extra_baggage_kg or (20 if state.airline == AirlineCode.VIETJET_AIR else 23)
            res = self.tools.quote_extra_baggage(state.airline, state.fare_class, route, kg, state.ref_date)  # type: ignore[arg-type]
            tool_calls.append(
                ToolCallRecord(
                    tool_name="quote_extra_baggage",
                    arguments={"airline": state.airline.value, "route_scope": route, "extra_kg": kg},  # type: ignore[union-attr]
                    result_summary=res.get("extra_fee_summary", ""),
                    cited_page_ids=res.get("cited_page_ids", []),
                    success=bool(res.get("found")),
                )
            )
            verdict = self.guardrail.verify_action(intent, state, res, res.get("cited_page_ids", []))
            inc_line = f"- **Hành lý ký gửi đã gồm trong vé:** {res['included_summary']}\n" if res.get("included_summary") else ""
            text = (
                f"**Báo giá mua thêm hành lý ký gửi ({kg}kg — {route})** (Guardrail: `PASS`):\n"
                f"{inc_line}"
                f"- **Biểu phí mua thêm:** {res.get('extra_fee_summary')}\n"
                f"- **Nguồn kiểm chứng:** {', '.join(f'[{x}]' for x in res.get('cited_page_ids', []))}"
            )
            return self._finalize(state, message, intent, tool_calls, verdict, res.get("cited_page_ids", []), text, t0)

        if intent == OTAWorkflowIntent.RECOMMEND_FARE:
            res = self.tools.recommend_fare_tier(
                airline=state.airline,
                needs_checked_baggage=bool(state.needs_checked_baggage),
                needs_refundable=bool(state.needs_refundable),
                needs_free_change=bool(state.needs_free_change),
                route_scope=route,
                ref_date=state.ref_date,
            )
            tool_calls.append(
                ToolCallRecord(
                    tool_name="recommend_fare_tier",
                    arguments={
                        "airline": state.airline.value if state.airline else "both",
                        "needs_checked_baggage": bool(state.needs_checked_baggage),
                        "needs_refundable": bool(state.needs_refundable),
                        "needs_free_change": bool(state.needs_free_change),
                    },
                    result_summary=f"{len(res.get('recommendations', []))} khuyến nghị hạng vé",
                    cited_page_ids=res.get("cited_page_ids", []),
                    success=bool(res.get("found")),
                )
            )
            verdict = self.guardrail.verify_action(intent, state, res, res.get("cited_page_ids", []))
            lines = ["**Gợi ý hạng vé phù hợp dựa trên Infobox chính sách chính thức:**"]
            for rec in res.get("recommendations", []):
                lines.append(
                    f"- **{rec['airline']} → `{rec['recommended_fare']}`**: "
                    f"Ký gửi: {rec['checked_baggage']} | Hoàn vé: {rec['refund_rule']} | Đổi vé: {rec['change_rule']} "
                    f"({', '.join(f'[{x}]' for x in rec['page_ids'])})"
                )
            return self._finalize(state, message, intent, tool_calls, verdict, res.get("cited_page_ids", []), "\n".join(lines), t0)

        # Step 4: Fallback to Paper 2 Semantic-Aware Hybrid RAG (C1+C2+C3) for open-ended policy QA
        enriched_query = message
        if state.airline and state.airline.value.replace("_", " ") not in message.lower():
            enriched_query = f"[{state.airline.value}] {message}"
        rag_resp = self.pipeline.answer(
            query=enriched_query,
            system_name=AviationRetrievalSuite.SYSTEM_PROPOSED,
            top_k=3,
            generate=True if (generate_llm or self.pipeline.llm.backend == "extractive_fallback") else False,
        )
        cited = rag_resp.cited_ids or [n.page_id for n in rag_resp.retrieved_nodes[:3]]
        tool_calls.append(
            ToolCallRecord(
                tool_name="semantic_aware_rag",
                arguments={"query": enriched_query, "top_k": 3},
                result_summary=f"Pruned={rag_resp.pruned_candidate_count}, Retrieved={len(rag_resp.retrieved_nodes)}",
                cited_page_ids=cited,
                success=not rag_resp.abstained,
            )
        )
        verdict = self.guardrail.verify_action(intent, state, {"found": not rag_resp.abstained}, cited)
        return self._finalize(state, message, intent, tool_calls, verdict, cited, rag_resp.answer, t0)

    def _finalize(
        self,
        state: OTADialogueState,
        message: str,
        intent: OTAWorkflowIntent,
        tool_calls: list[ToolCallRecord],
        verdict: GuardrailVerdict,
        cited_ids: list[str],
        text: str,
        t0: float,
    ) -> AgentTurnResponse:
        resp = AgentTurnResponse(
            turn_index=state.turn_count,
            user_message=message,
            workflow_intent=intent,
            needs_clarification=False,
            tool_calls=tool_calls,
            guardrail=verdict,
            cited_page_ids=cited_ids,
            response_text=text,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
        state.history.append({"role": "assistant", "content": text})
        return resp
