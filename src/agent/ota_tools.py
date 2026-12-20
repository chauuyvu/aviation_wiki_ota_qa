"""
Stage E1 (Part 2): Operational OTA Tools Grounded in the Real 342-Page Aviation Wiki KB.

Provides five domain-grounded operational tools for the OTA AI Agent:
  1. lookup_pnr                : Retrieve simulated OTA booking record (PNR)
  2. check_refund_eligibility  : Resolve exact active refund policy & Infobox via Tree (C1)
  3. calculate_change_fee      : Resolve exact change policy, fee & deadline via Tree (C1)
  4. quote_extra_baggage       : Resolve included allowance + prepaid extra baggage fee
  5. recommend_fare_tier       : Compare active fare tiers via Wiki Infoboxes & recommend best fit
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from src.schema import AirlineCode, FareClass, PolicyStatus, ServiceDomain, WikiPolicyPage
from src.taxonomy import AIRLINE_META, FARE_META
from src.wiki_store import AviationWikiStore

# Realistic OTA booking fixtures covering Vietjet Air & Sun PhuQuoc Airways fare tiers
MOCK_PNR_DB: dict[str, dict[str, Any]] = {
    "VJ123A": {
        "pnr_code": "VJ123A",
        "passenger_name": "Nguyễn Minh Anh",
        "airline": AirlineCode.VIETJET_AIR,
        "flight_no": "VJ126",
        "route": "SGN → HAN (Nội địa)",
        "route_scope": "domestic",
        "fare_class": FareClass.ECO,
        "departure_date": "2026-12-22",
        "issue_date": "2026-12-10",
        "hours_before_departure": 48.0,
        "ticket_price_vnd": 1450000,
    },
    "VJ456D": {
        "pnr_code": "VJ456D",
        "passenger_name": "Trần Quốc Bảo",
        "airline": AirlineCode.VIETJET_AIR,
        "flight_no": "VJ138",
        "route": "SGN → DAD (Nội địa)",
        "route_scope": "domestic",
        "fare_class": FareClass.DELUXE,
        "departure_date": "2026-12-25",
        "issue_date": "2026-12-12",
        "hours_before_departure": 72.0,
        "ticket_price_vnd": 2350000,
    },
    "VJ999B": {
        "pnr_code": "VJ999B",
        "passenger_name": "Lê Hoàng Nam",
        "airline": AirlineCode.VIETJET_AIR,
        "flight_no": "VJ822",
        "route": "SGN → NRT (Quốc tế Nhật Bản)",
        "route_scope": "international_jp",
        "fare_class": FareClass.SKYBOSS_BUSINESS,
        "departure_date": "2026-12-28",
        "issue_date": "2026-12-01",
        "hours_before_departure": 120.0,
        "ticket_price_vnd": 14500000,
    },
    "VJ700L": {
        "pnr_code": "VJ700L",
        "passenger_name": "Phạm Thu Hà",
        "airline": AirlineCode.VIETJET_AIR,
        "flight_no": "VJ152",
        "route": "HAN → SGN (Nội địa)",
        "route_scope": "domestic",
        "fare_class": FareClass.ECO,
        "departure_date": "2026-12-19",
        "issue_date": "2026-12-05",
        "hours_before_departure": 1.5,  # Inside 3-hour change cutoff -> triggers deadline guardrail!
        "ticket_price_vnd": 1680000,
    },
    "SPA888": {
        "pnr_code": "SPA888",
        "passenger_name": "Võ Thanh Tùng",
        "airline": AirlineCode.SUN_PHUQUOC_AIRWAYS,
        "flight_no": "9G201",
        "route": "SGN → PQC (Nội địa Phú Quốc)",
        "route_scope": "domestic",
        "fare_class": FareClass.ECONOMY_LITE,
        "departure_date": "2026-12-24",
        "issue_date": "2026-12-11",
        "hours_before_departure": 96.0,
        "ticket_price_vnd": 1890000,
    },
    "SPA555": {
        "pnr_code": "SPA555",
        "passenger_name": "Đặng Ngọc Linh",
        "airline": AirlineCode.SUN_PHUQUOC_AIRWAYS,
        "flight_no": "9G305",
        "route": "HAN → PQC (Nội địa Phú Quốc)",
        "route_scope": "domestic",
        "fare_class": FareClass.ECONOMY_FLEX,
        "departure_date": "2026-12-26",
        "issue_date": "2026-12-14",
        "hours_before_departure": 110.0,
        "ticket_price_vnd": 3150000,
    },
    "SPA777": {
        "pnr_code": "SPA777",
        "passenger_name": "Hoàng Gia Khánh",
        "airline": AirlineCode.SUN_PHUQUOC_AIRWAYS,
        "flight_no": "9G812",
        "route": "PQC → ICN (Quốc tế Hàn Quốc)",
        "route_scope": "international_kr",
        "fare_class": FareClass.BUSINESS_ELITE,
        "departure_date": "2026-12-30",
        "issue_date": "2026-12-15",
        "hours_before_departure": 168.0,
        "ticket_price_vnd": 16800000,
    },
    "SPA321": {
        "pnr_code": "SPA321",
        "passenger_name": "Bùi Lan Phương",
        "airline": AirlineCode.SUN_PHUQUOC_AIRWAYS,
        "flight_no": "9G215",
        "route": "SGN → PQC (Nội địa Phú Quốc)",
        "route_scope": "domestic",
        "fare_class": FareClass.ECONOMY_CLASSIC,
        "departure_date": "2026-12-23",
        "issue_date": "2026-12-12",
        "hours_before_departure": 60.0,
        "ticket_price_vnd": 2250000,
    },
}


class OTAToolRegistry:
    """Domain-knowledge-backed operational tools for the OTA AI Agent."""

    def __init__(self, store: AviationWikiStore) -> None:
        self.store = store

    # ------------------------------------------------------------------
    # Internal Semantic-Tree leaf resolver (strict carrier + temporal + route match)
    # ------------------------------------------------------------------
    def _resolve_best_policy(
        self,
        airline: AirlineCode,
        service: ServiceDomain,
        fare_class: Optional[FareClass] = None,
        route_scope: str = "domestic",
        ref_date: date = date(2026, 12, 15),
    ) -> Optional[WikiPolicyPage]:
        fares = [fare_class] if fare_class else []
        pruned = self.store.tree.prune(
            airlines=[airline],
            services=[service],
            fare_classes=fares,
            ref_date=ref_date,
            include_caav=False,
            include_auxiliary=True,
            active_only=True,
        )
        cands = [p for p in pruned.pages if p.metadata.airline == airline and p.metadata.service == service]
        if not cands:
            return None

        rs_low = (route_scope or "domestic").lower()

        def _score(p: WikiPolicyPage) -> tuple[int, int, int]:
            # Prefer exact fare match > general; exact route match > domestic/int group > all
            fare_match = 2 if (fare_class and p.metadata.fare_class == fare_class) else (1 if p.metadata.fare_class == FareClass.GENERAL else 0)
            p_rs = p.metadata.route_scope.lower()
            if p_rs == rs_low:
                route_match = 3
            elif rs_low.startswith("domestic") and (p_rs.startswith("domestic") or p_rs in {"all", "all_lt7h"}):
                route_match = 2 if p_rs.startswith("domestic") else 1
            elif rs_low.startswith("international") and (p_rs.startswith("international") or p_rs in {"all", "all_lt7h"}):
                route_match = 2 if p_rs.startswith("international") else 1
            elif p_rs in {"all", "all_lt7h"}:
                route_match = 1
            else:
                route_match = 0
            # Prefer pages with richer numeric Infobox attributes
            info_rich = len(p.infobox.to_compact_dict())
            return (fare_match, route_match, info_rich)

        return max(cands, key=_score)

    # ------------------------------------------------------------------
    # Tool 1: PNR Booking Lookup
    # ------------------------------------------------------------------
    def lookup_pnr(self, pnr_code: str) -> dict[str, Any]:
        code = pnr_code.strip().upper()
        rec = MOCK_PNR_DB.get(code)
        if not rec:
            return {
                "found": False,
                "pnr_code": code,
                "error": f"Không tìm thấy mã đặt chỗ {code} trong hệ thống OTA.",
                "cited_page_ids": [],
            }
        # Attach active carry-on and checked baggage summaries directly from Wiki KB
        carryon = self._resolve_best_policy(rec["airline"], ServiceDomain.CARRY_ON_BAGGAGE, rec["fare_class"], rec["route_scope"])
        checked = self._resolve_best_policy(rec["airline"], ServiceDomain.CHECKED_BAGGAGE, rec["fare_class"], rec["route_scope"])
        cited = [p.page_id for p in (carryon, checked) if p is not None]
        return {
            "found": True,
            **rec,
            "airline_name": AIRLINE_META[rec["airline"]]["name"],
            "fare_name": FARE_META[rec["fare_class"]]["name"],
            "carry_on_summary": carryon.summary if carryon else "Theo quy định hạng vé",
            "checked_summary": checked.summary if checked else "Theo quy định hạng vé",
            "cited_page_ids": cited,
        }

    # ------------------------------------------------------------------
    # Tool 2: Refund Eligibility & Fee Check
    # ------------------------------------------------------------------
    def check_refund_eligibility(
        self,
        airline: AirlineCode,
        fare_class: FareClass,
        route_scope: str = "domestic",
        ref_date: date = date(2026, 12, 15),
    ) -> dict[str, Any]:
        page = self._resolve_best_policy(airline, ServiceDomain.TICKET_REFUND, fare_class, route_scope, ref_date)
        if page is None:
            return {"found": False, "error": "Không tìm thấy chính sách hoàn vé phù hợp.", "cited_page_ids": []}
        # Also pull CAAV delay/cancellation exception page via 1-hop KG
        caav_ex = self.store.pages_by_id.get("CAAV_SPECIAL_GEN_ALL_003")
        cited = [page.page_id] + ([caav_ex.page_id] if caav_ex else [])
        return {
            "found": True,
            "page_id": page.page_id,
            "title": page.title,
            "airline": airline.value,
            "fare_class": fare_class.value,
            "route_scope": page.metadata.route_scope,
            "status": page.metadata.status.value,
            "refundable": page.infobox.refundable,
            "fee_vnd": page.infobox.fee_vnd,
            "deadline_min": page.infobox.deadline_before_departure_min,
            "summary": page.summary,
            "body": page.body,
            "caav_exception_id": caav_ex.page_id if caav_ex else None,
            "cited_page_ids": cited,
        }

    # ------------------------------------------------------------------
    # Tool 3: Ticket Change Eligibility & Fee Calculation
    # ------------------------------------------------------------------
    def calculate_change_fee(
        self,
        airline: AirlineCode,
        fare_class: FareClass,
        route_scope: str = "domestic",
        ref_date: date = date(2026, 12, 15),
        fare_diff_vnd: int = 0,
    ) -> dict[str, Any]:
        page = self._resolve_best_policy(airline, ServiceDomain.TICKET_CHANGE, fare_class, route_scope, ref_date)
        if page is None:
            return {"found": False, "error": "Không tìm thấy chính sách đổi vé phù hợp.", "cited_page_ids": []}
        # If fare-specific page omits domestic fee_vnd, check linked 1-hop carrier general change fee page
        fee_vnd = page.infobox.fee_vnd
        cited = [page.page_id]
        fee_source_summary = None
        if fee_vnd is None:
            for nbr, _rel, _desc in self.store.get_1hop_neighbors(page.page_id, ref_year=ref_date.year):
                if nbr.metadata.airline == airline and nbr.metadata.service == ServiceDomain.TICKET_CHANGE and nbr.infobox.fee_vnd is not None:
                    fee_vnd = nbr.infobox.fee_vnd
                    fee_source_summary = nbr.summary
                    cited.append(nbr.page_id)
                    break

        total_vnd = (fee_vnd or 0) + max(0, fare_diff_vnd)
        return {
            "found": True,
            "page_id": page.page_id,
            "title": page.title,
            "airline": airline.value,
            "fare_class": fare_class.value,
            "route_scope": page.metadata.route_scope,
            "status": page.metadata.status.value,
            "changeable": page.infobox.changeable,
            "fee_vnd": fee_vnd,
            "fare_diff_vnd": fare_diff_vnd,
            "total_estimated_vnd": total_vnd if fee_vnd is not None else None,
            "deadline_min": page.infobox.deadline_before_departure_min or 180,
            "summary": page.summary,
            "fee_source_summary": fee_source_summary,
            "body": page.body,
            "cited_page_ids": list(dict.fromkeys(cited)),
        }

    # ------------------------------------------------------------------
    # Tool 4: Extra Checked Baggage Quote
    # ------------------------------------------------------------------
    def quote_extra_baggage(
        self,
        airline: AirlineCode,
        fare_class: Optional[FareClass] = None,
        route_scope: str = "domestic",
        extra_kg: int = 20,
        ref_date: date = date(2026, 12, 15),
    ) -> dict[str, Any]:
        included_page = (
            self._resolve_best_policy(airline, ServiceDomain.CHECKED_BAGGAGE, fare_class, route_scope, ref_date)
            if fare_class
            else None
        )
        fee_page = self._resolve_best_policy(airline, ServiceDomain.CHECKED_BAGGAGE, FareClass.GENERAL, route_scope, ref_date)
        cited = [p.page_id for p in (included_page, fee_page) if p is not None]
        return {
            "found": fee_page is not None or included_page is not None,
            "airline": airline.value,
            "fare_class": fare_class.value if fare_class else "general",
            "route_scope": route_scope,
            "requested_extra_kg": extra_kg,
            "included_summary": included_page.summary if included_page else None,
            "included_kg": included_page.infobox.weight_limit_kg if included_page else None,
            "extra_fee_page_id": fee_page.page_id if fee_page else None,
            "extra_fee_vnd": fee_page.infobox.fee_vnd if fee_page else None,
            "extra_fee_summary": fee_page.summary if fee_page else "Theo biểu phí mua thêm hành lý của hãng",
            "cited_page_ids": list(dict.fromkeys(cited)),
        }

    # ------------------------------------------------------------------
    # Tool 5: Fare Tier Advisor (Wiki Infobox Comparison)
    # ------------------------------------------------------------------
    def recommend_fare_tier(
        self,
        airline: Optional[AirlineCode] = None,
        needs_checked_baggage: bool = False,
        needs_refundable: bool = False,
        needs_free_change: bool = False,
        route_scope: str = "domestic",
        ref_date: date = date(2026, 12, 15),
    ) -> dict[str, Any]:
        airlines = [airline] if airline else [AirlineCode.VIETJET_AIR, AirlineCode.SUN_PHUQUOC_AIRWAYS]
        tier_order = {
            AirlineCode.VIETJET_AIR: [
                FareClass.ECO,
                FareClass.DELUXE,
                FareClass.SKYBOSS,
                FareClass.SKYBOSS_BUSINESS,
            ],
            AirlineCode.SUN_PHUQUOC_AIRWAYS: [
                FareClass.ECONOMY_LITE,
                FareClass.ECONOMY_CLASSIC,
                FareClass.ECONOMY_FLEX,
                FareClass.ECONOMY_PLUS,
                FareClass.BUSINESS_PRIME,
                FareClass.BUSINESS_ELITE,
            ],
        }

        recommendations: list[dict[str, Any]] = []
        cited: list[str] = []
        for air in airlines:
            best_tier = None
            best_score = -1
            best_details: dict[str, Any] = {}
            for fc in tier_order.get(air, []):
                chk = self._resolve_best_policy(air, ServiceDomain.CHECKED_BAGGAGE, fc, route_scope, ref_date)
                ref = self._resolve_best_policy(air, ServiceDomain.TICKET_REFUND, fc, route_scope, ref_date)
                chg = self._resolve_best_policy(air, ServiceDomain.TICKET_CHANGE, fc, route_scope, ref_date)

                has_bag = bool(chk and ((chk.infobox.weight_limit_kg or 0) > 0 or "23kg" in chk.summary.lower() or "20kg" in chk.summary.lower()))
                is_ref = bool(ref and ref.infobox.refundable is True)
                is_free_chg = bool(chg and chg.infobox.changeable is True and (chg.infobox.fee_vnd == 0 or "miễn phí" in chg.summary.lower()))

                score = 0
                if needs_checked_baggage and has_bag:
                    score += 3
                if needs_refundable and is_ref:
                    score += 3
                if needs_free_change and is_free_chg:
                    score += 3
                # Tie-break toward lowest-cost tier satisfying all requested criteria
                if score > best_score:
                    best_score = score
                    best_tier = fc
                    best_details = {
                        "airline": AIRLINE_META[air]["name"],
                        "airline_code": air.value,
                        "recommended_fare": FARE_META[fc]["name"],
                        "fare_code": fc.value,
                        "checked_baggage": chk.summary if chk else "N/A",
                        "refund_rule": ref.summary if ref else "N/A",
                        "change_rule": chg.summary if chg else "N/A",
                        "page_ids": [p.page_id for p in (chk, ref, chg) if p is not None],
                    }
            if best_tier is not None:
                recommendations.append(best_details)
                cited.extend(best_details["page_ids"])

        return {
            "found": len(recommendations) > 0,
            "recommendations": recommendations,
            "cited_page_ids": list(dict.fromkeys(cited)),
        }
