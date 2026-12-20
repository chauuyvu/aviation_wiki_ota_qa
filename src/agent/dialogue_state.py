"""
Stage E1 (Part 1): Multi-Turn Dialogue State & Slot Tracking for OTA AI Agent.

Maintains conversational slots across turns (PNR code, airline, fare class,
route scope, operational intent, travel/issue dates, requested baggage kg)
and identifies missing mandatory slots to trigger targeted clarification
questions rather than guessing policy conditions.
"""

from __future__ import annotations

import re
from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from src.schema import AirlineCode, FareClass, RouteScope, ServiceDomain


class OTAWorkflowIntent(str, Enum):
    PNR_LOOKUP = "pnr_lookup"
    REFUND_REQUEST = "refund_request"
    CHANGE_REQUEST = "change_request"
    ADD_BAGGAGE = "add_baggage"
    RECOMMEND_FARE = "recommend_fare"
    POLICY_QA = "policy_qa"


class ToolCallRecord(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_summary: str = ""
    cited_page_ids: list[str] = Field(default_factory=list)
    success: bool = True


class GuardrailVerdict(BaseModel):
    allowed: bool
    status: str = "PASS"  # PASS | BLOCKED | WARNING
    reason: str = ""
    violated_rules: list[str] = Field(default_factory=list)
    verified_page_ids: list[str] = Field(default_factory=list)


class AgentTurnResponse(BaseModel):
    turn_index: int
    user_message: str
    workflow_intent: OTAWorkflowIntent
    needs_clarification: bool = False
    clarification_slot: Optional[str] = None
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    guardrail: Optional[GuardrailVerdict] = None
    cited_page_ids: list[str] = Field(default_factory=list)
    response_text: str = ""
    latency_ms: float = 0.0


class OTADialogueState(BaseModel):
    """Persistent multi-turn session state for an OTA advisory/operational conversation."""

    session_id: str = "ota-session-01"
    turn_count: int = 0
    pnr_code: Optional[str] = None
    passenger_name: Optional[str] = None
    airline: Optional[AirlineCode] = None
    fare_class: Optional[FareClass] = None
    route_scope: Optional[str] = None
    service_domain: Optional[ServiceDomain] = None
    workflow_intent: Optional[OTAWorkflowIntent] = None
    ref_date: date = date(2026, 12, 15)
    hours_before_departure: Optional[float] = None
    extra_baggage_kg: Optional[int] = None
    flight_delayed_hours: Optional[float] = None
    needs_checked_baggage: Optional[bool] = None
    needs_refundable: Optional[bool] = None
    needs_free_change: Optional[bool] = None
    pending_slot: Optional[str] = None
    clarification_turns: int = 0
    history: list[dict[str, str]] = Field(default_factory=list)

    def missing_slots_for_intent(self, intent: OTAWorkflowIntent) -> list[str]:
        """Return ordered missing required slots before an operational tool can safely execute."""
        if intent == OTAWorkflowIntent.PNR_LOOKUP:
            return [] if self.pnr_code else ["pnr_code"]
        if intent in {OTAWorkflowIntent.REFUND_REQUEST, OTAWorkflowIntent.CHANGE_REQUEST}:
            missing: list[str] = []
            if self.airline is None:
                missing.append("airline")
            if self.fare_class is None or self.fare_class == FareClass.GENERAL:
                missing.append("fare_class")
            return missing
        if intent == OTAWorkflowIntent.ADD_BAGGAGE:
            missing = []
            if self.airline is None:
                missing.append("airline")
            if self.route_scope is None:
                missing.append("route_scope")
            return missing
        if intent == OTAWorkflowIntent.RECOMMEND_FARE:
            return []
        return []

    def build_clarification_question(self, missing_slots: list[str], intent: OTAWorkflowIntent) -> tuple[str, str]:
        """Generate a concise, targeted Vietnamese clarification prompt for the missing slot(s)."""
        primary_slot = missing_slots[0]
        if primary_slot == "pnr_code":
            return (
                "Để tra cứu thông tin đặt chỗ, bạn vui lòng cung cấp **mã đặt chỗ (PNR)** gồm 6 ký tự (ví dụ: `VJ123A` hoặc `SPA888`).",
                "pnr_code",
            )
        if "airline" in missing_slots and "fare_class" in missing_slots:
            action = "hoàn vé" if intent == OTAWorkflowIntent.REFUND_REQUEST else "đổi vé"
            return (
                f"Để kiểm tra chính xác điều kiện và phí {action}, bạn vui lòng cho biết **mã đặt chỗ (PNR)**, "
                f"hoặc cung cấp **hãng bay** (Vietjet Air / Sun PhuQuoc Airways) và **hạng vé** bạn đã mua (ví dụ: Eco, Deluxe, SkyBoss, Economy Lite, Economy Flex...)?",
                "airline+fare_class",
            )
        if primary_slot == "airline":
            return (
                "Bạn đang đặt vé của hãng **Vietjet Air** hay **Sun PhuQuoc Airways** (hoặc gửi mã PNR để mình kiểm tra tự động)?",
                "airline",
            )
        if primary_slot == "fare_class":
            carrier_hint = (
                "Eco, Deluxe, SkyBoss, hay SkyBoss Business"
                if self.airline == AirlineCode.VIETJET_AIR
                else "Economy Lite, Economy Classic, Economy Flex, Economy Plus, Premium Economy, hay Business"
            )
            return (
                f"Vé của bạn thuộc **hạng vé** nào ({carrier_hint}) để mình đối chiếu chính xác điều kiện trong chính sách hãng?",
                "fare_class",
            )
        if primary_slot == "route_scope":
            return (
                "Chuyến bay của bạn là chặng **nội địa** hay **quốc tế** (nếu quốc tế thuộc khu vực nào) để mình báo đúng mức phí mua thêm hành lý?",
                "route_scope",
            )
        return ("Bạn vui lòng cung cấp thêm thông tin chuyến bay để mình kiểm tra chính xác.", primary_slot)


# Regex helpers for operational slot extraction
_PNR_RE = re.compile(r"\b((?:VJ|SPA)[A-Z0-9]{3,4})\b", flags=re.IGNORECASE)
_KG_RE = re.compile(r"\b(15|20|23|25|30|32|40)\s?kg\b", flags=re.IGNORECASE)
_DELAY_RE = re.compile(r"(?:chậm|delay|trễ)\s*(?:hơn|trên|từ|khoảng)?\s*(\d+(?:\.\d+)?)\s*(?:giờ|tiếng|h)\b", flags=re.IGNORECASE)
_BEFORE_DEP_RE = re.compile(r"(?:còn|trước\s+giờ\s+bay|sát\s+giờ\s+bay)\s*(\d+(?:\.\d+)?)\s*(?:giờ|tiếng|phút)\b", flags=re.IGNORECASE)


def extract_operational_signals(message: str) -> dict[str, Any]:
    """Extract PNR codes, requested baggage weight, delay hours, and time-to-departure."""
    signals: dict[str, Any] = {}
    m_pnr = _PNR_RE.search(message)
    if m_pnr:
        signals["pnr_code"] = m_pnr.group(1).upper()

    m_kg = _KG_RE.search(message)
    if m_kg:
        signals["extra_baggage_kg"] = int(m_kg.group(1))

    m_delay = _DELAY_RE.search(message)
    if m_delay:
        signals["flight_delayed_hours"] = float(m_delay.group(1))

    m_dep = _BEFORE_DEP_RE.search(message)
    if m_dep:
        val = float(m_dep.group(1))
        if "phút" in m_dep.group(0).lower():
            val = val / 60.0
        signals["hours_before_departure"] = val

    low = message.lower()
    if any(k in low for k in ("cần ký gửi", "có ký gửi", "mang nhiều đồ", "20kg", "23kg")):
        signals["needs_checked_baggage"] = True
    if any(k in low for k in ("cần hoàn vé", "được hoàn vé", "linh hoạt hoàn")):
        signals["needs_refundable"] = True
    if any(k in low for k in ("đổi miễn phí", "miễn phí đổi", "linh hoạt đổi")):
        signals["needs_free_change"] = True
    return signals
