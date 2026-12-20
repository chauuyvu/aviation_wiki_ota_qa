"""
Stage E1 (Part 3): Infobox & Temporal Policy-Compliance Guardrail (Paper 3).

Before the OTA AI Agent approves or executes any operational action (ticket refund,
flight change, extra baggage purchase, or policy advisory), PolicyGuardrail verifies
four hard domain invariants directly against the validated 342-page Aviation Wiki KB:
  1. Non-refundable fare protection (allows override ONLY on CAAV >=5h delay/cancel exception)
  2. Non-changeable fare & cutoff-deadline enforcement (blocks/warns inside cutoff window)
  3. Temporal validity verification (blocks superseded tariff pages for active bookings)
  4. Carrier boundary enforcement (blocks cross-airline policy mismatches)
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from src.agent.dialogue_state import GuardrailVerdict, OTADialogueState, OTAWorkflowIntent
from src.schema import AirlineCode, PolicyStatus
from src.wiki_store import AviationWikiStore


class PolicyGuardrail:
    """Deterministic domain-policy compliance verifier backed by Wiki Infoboxes & Tree metadata."""

    def __init__(self, store: AviationWikiStore) -> None:
        self.store = store

    def verify_action(
        self,
        intent: OTAWorkflowIntent,
        state: OTADialogueState,
        tool_result: dict[str, Any],
        cited_page_ids: list[str],
        ref_date: Optional[date] = None,
    ) -> GuardrailVerdict:
        check_date = ref_date or state.ref_date
        violated: list[str] = []
        verified_ids: list[str] = []

        # Invariant 3 & 4: Verify every cited page exists, is carrier-consistent, and temporally valid
        for pid in cited_page_ids:
            page = self.store.pages_by_id.get(pid)
            if page is None:
                violated.append(f"UNKNOWN_PAGE:{pid}")
                continue
            if state.airline and page.metadata.airline not in {state.airline, AirlineCode.CAAV_GENERAL}:
                if intent != OTAWorkflowIntent.RECOMMEND_FARE:
                    violated.append(f"CROSS_AIRLINE_MISMATCH:{pid}")
                    continue
            if page.metadata.status == PolicyStatus.SUPERSEDED and check_date >= date(2026, 12, 1):
                violated.append(f"SUPERSEDED_POLICY:{pid}")
                continue
            verified_ids.append(pid)

        if violated:
            return GuardrailVerdict(
                allowed=False,
                status="BLOCKED",
                reason="Phát hiện vi phạm ràng buộc phạm vi hãng hoặc hiệu lực thời gian của chính sách.",
                violated_rules=violated,
                verified_page_ids=verified_ids,
            )

        # Invariant 1: Refund compliance check (non-refundable block + refund cutoff deadline)
        if intent == OTAWorkflowIntent.REFUND_REQUEST and tool_result.get("found"):
            refundable = tool_result.get("refundable")
            delayed_h = state.flight_delayed_hours or 0.0
            if refundable is False:
                if delayed_h >= 5.0:
                    return GuardrailVerdict(
                        allowed=True,
                        status="WARNING",
                        reason=(
                            f"Hạng vé mặc định KHÔNG hoàn tự nguyện [{tool_result.get('page_id')}], "
                            f"nhưng được kích hoạt NGOẠI LỆ hoàn vé do chuyến bay chậm {delayed_h:.1f} giờ "
                            f"(>=5h theo quy định CAAV / TT 48/2026/TT-BXD)."
                        ),
                        verified_page_ids=verified_ids,
                    )
                return GuardrailVerdict(
                    allowed=False,
                    status="BLOCKED",
                    reason=(
                        f"BỊ CHẶN BỞI POLICY GUARDRAIL: Hạng vé {tool_result.get('fare_class')} của "
                        f"{tool_result.get('airline')} KHÔNG ĐƯỢC PHÉP HOÀN VÉ tự nguyện theo Infobox "
                        f"[{tool_result.get('page_id')}] (refundable=False)."
                    ),
                    violated_rules=["NON_REFUNDABLE_FARE"],
                    verified_page_ids=verified_ids,
                )
            refund_cutoff = tool_result.get("deadline_min")
            if (
                refund_cutoff is not None
                and delayed_h < 5.0
                and state.hours_before_departure is not None
                and state.hours_before_departure * 60.0 < refund_cutoff
            ):
                return GuardrailVerdict(
                    allowed=False,
                    status="BLOCKED",
                    reason=(
                        f"BỊ CHẶN BỞI POLICY GUARDRAIL: Còn {state.hours_before_departure:.1f} giờ trước giờ bay, "
                        f"đã quá hạn yêu cầu hoàn/bảo lưu tối thiểu {refund_cutoff // 60} giờ ({refund_cutoff} phút) "
                        f"theo [{tool_result.get('page_id')}]."
                    ),
                    violated_rules=["REFUND_CUTOFF_VIOLATION"],
                    verified_page_ids=verified_ids,
                )
            if refundable is None and "bảo lưu định danh" in str(tool_result.get("summary", "")).lower():
                return GuardrailVerdict(
                    allowed=True,
                    status="WARNING",
                    reason=(
                        f"Hạng vé {tool_result.get('fare_class')} chỉ hỗ trợ HOÀN BẢO LƯU ĐỊNH DANH (Credit Shell) "
                        f"có thu phí và báo trước hạn quy định, không hoàn tiền mặt tự nguyện [{tool_result.get('page_id')}]."
                    ),
                    verified_page_ids=verified_ids,
                )

        # Invariant 2: Ticket change & departure cutoff check
        if intent == OTAWorkflowIntent.CHANGE_REQUEST and tool_result.get("found"):
            changeable = tool_result.get("changeable")
            if changeable is False:
                return GuardrailVerdict(
                    allowed=False,
                    status="BLOCKED",
                    reason=(
                        f"BỊ CHẶN BỞI POLICY GUARDRAIL: Hạng vé {tool_result.get('fare_class')} "
                        f"KHÔNG ĐƯỢC PHÉP ĐỔI VÉ theo Infobox [{tool_result.get('page_id')}] (changeable=False)."
                    ),
                    violated_rules=["NON_CHANGEABLE_FARE"],
                    verified_page_ids=verified_ids,
                )
            cutoff_min = tool_result.get("deadline_min") or 180
            if state.hours_before_departure is not None and state.hours_before_departure * 60.0 < cutoff_min:
                return GuardrailVerdict(
                    allowed=False,
                    status="BLOCKED",
                    reason=(
                        f"BỊ CHẶN BỞI POLICY GUARDRAIL: Còn {state.hours_before_departure:.1f} giờ trước giờ bay, "
                        f"đã quá hạn đổi vé tối thiểu {cutoff_min} phút ({cutoff_min // 60} giờ) "
                        f"theo [{tool_result.get('page_id')}] — nguy cơ phát sinh phí No-show."
                    ),
                    violated_rules=["CHANGE_CUTOFF_VIOLATION"],
                    verified_page_ids=verified_ids,
                )

        return GuardrailVerdict(
            allowed=True,
            status="PASS",
            reason="Đã kiểm chứng tuân thủ 100% Infobox, phạm vi hãng bay và thời gian hiệu lực.",
            verified_page_ids=verified_ids,
        )
