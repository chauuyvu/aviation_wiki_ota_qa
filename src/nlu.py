"""
Stage B2: Hybrid NLU Module for Aviation OTA Question Answering.

Extracts structured query constraints E(q) = <A_q, S_q, F_q, r_q, t_ref, I(q)>:
  - Multi-carrier & comparative trap disambiguation:
      * "So với Vietjet, Sun PhuQuoc quy định..." -> target=[SPA], mentioned_other=[VJ]
      * "So sánh hành lý Vietjet và Sun PhuQuoc"  -> target=[VJ, SPA], intent=COMPARATIVE
  - Colloquial / implicit fare-class resolution ("vé rẻ nhất", "hạng cao nhất", etc.)
  - Date/year temporal parsing (DD/MM/YYYY, YYYY-MM-DD, "tháng 8/2025", "năm 2023", "quy định cũ")
  - Route-scope detection (domestic vs international)
  - KG expansion trigger detection (liquids, power bank, oversize, fees, no-show, delay, ID docs)
  - Optional LLM structured JSON refinement if an LLMClient is injected.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

from src.schema import (
    AirlineCode,
    ExtractedQueryEntities,
    FareClass,
    QueryIntent,
    RouteScope,
    ServiceDomain,
)
from src.wiki_store import AviationWikiStore

DEFAULT_REFERENCE_DATE = date(2026, 12, 15)

# Phrases introducing a background/competitor airline rather than the target carrier
_BACKGROUND_CARRIER_PATTERNS = [
    r"(?:so\s+với|khác\s+với|thay\s+vì|hồi\s+trước\s+đi|trước\s+đây\s+đi|bên\s+cạnh)\s+([^,.;?!]+)",
]

# Phrases asking for a direct side-by-side comparison of both mentioned airlines
_COMPARATIVE_KEYWORDS = (
    "so sánh",
    "khác nhau",
    "hãng nào",
    "bên nào",
    "giữa ",
    "đối chiếu",
    "compare",
)

# Phrases indicating historical / temporal comparison questions
_TEMPORAL_DIFF_KEYWORDS = (
    "còn giống",
    "thay đổi so với",
    "khác gì so với năm",
    "trước đây",
    "quy định cũ",
    "cũ năm",
    "hết hiệu lực",
    "giai đoạn cũ",
)

# Keywords indicating 1-hop KG auxiliary/exception/fee knowledge is likely needed
_KG_TRIGGER_KEYWORDS = (
    "chất lỏng",
    "nước hoa",
    "mỹ phẩm",
    "100ml",
    "pin",
    "sạc dự phòng",
    "power bank",
    "lithium",
    "vật phẩm cấm",
    "dao",
    "kéo",
    "quá cân",
    "quá khổ",
    "quá cước",
    "mua thêm",
    "kích thước",
    "no-show",
    "noshow",
    "bỏ chuyến",
    "trễ chuyến",
    "muộn giờ",
    "chênh lệch",
    "giấy tờ",
    "cccd",
    "vneid",
    "hộ chiếu",
    "visa",
    "thị thực",
    "chậm chuyến",
    "hủy chuyến",
    "delay",
    "bồi thường",
    "hoàn tiền bao lâu",
    "credit shell",
    "bảo lưu",
    "thú cưng",
    "mang thai",
    "trẻ em",
    "trẻ sơ sinh",
    "xe lăn",
    "gậy golf",
    "nhạc cụ",
    "đổi số hiệu",
)

_DOMESTIC_KEYWORDS = ("nội địa", "trong nước", "côn đảo", "hà nội", "tp.hcm", "sài gòn", "phú quốc", "đà nẵng", "domestic")
_INTERNATIONAL_KEYWORDS = (
    "quốc tế",
    "nhật bản",
    "hàn quốc",
    "trung quốc",
    "đài loan",
    "hồng kông",
    "hong kong",
    "ấn độ",
    "úc",
    "australia",
    "châu âu",
    "kazakhstan",
    "đông nam á",
    "maldives",
    "nối chuyến",
    "xuất nhập cảnh",
    "hộ chiếu",
    "thị thực",
    "visa",
    "international",
)

# Colloquial implicit fare expressions mapped per carrier
_CHEAPEST_FARE_KWS = ("vé rẻ nhất", "hạng rẻ nhất", "hạng thấp nhất", "vé tiết kiệm nhất", "giá rẻ nhất")
_HIGHEST_FARE_KWS = ("hạng cao nhất", "hạng sang nhất", "vé đắt nhất", "ghế thương gia cao nhất")


class HybridNLU:
    """Deterministic Wiki-redirect NLU with comparative/temporal disambiguation (+ optional LLM hook)."""

    def __init__(self, store: AviationWikiStore, default_ref_date: date = DEFAULT_REFERENCE_DATE) -> None:
        self.store = store
        self.default_ref_date = default_ref_date

    def _find_airlines_with_positions(self, q_low: str) -> list[tuple[int, AirlineCode]]:
        """Find all non-CAAV airlines mentioned in query along with their first character offset."""
        first_pos: dict[AirlineCode, int] = {}
        for term, code in self.store.airline_redirects:
            if code == AirlineCode.CAAV_GENERAL:
                continue
            m = re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", q_low)
            if m:
                pos = m.start()
                if code not in first_pos or pos < first_pos[code]:
                    first_pos[code] = pos
        return sorted(((pos, code) for code, pos in first_pos.items()), key=lambda x: x[0])

    def _extract_temporal(self, q_low: str) -> tuple[int, Optional[date], bool]:
        """
        Extract (ref_year, exact_ref_date_or_None, is_temporal_query).
        Defaults to active current date (2026-12-15) when no historical cue is present.
        """
        is_temp_diff = any(k in q_low for k in _TEMPORAL_DIFF_KEYWORDS)

        # 1) Explicit ISO date YYYY-MM-DD
        m_iso = re.search(r"\b(202[0-9])-(\d{1,2})-(\d{1,2})\b", q_low)
        if m_iso:
            try:
                d = date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
                return d.year, d, True
            except ValueError:
                pass

        # 2) Explicit Vietnamese date DD/MM/YYYY
        m_dmy = re.search(r"\b(\d{1,2})/(\d{1,2})/(202[0-9])\b", q_low)
        if m_dmy:
            try:
                d = date(int(m_dmy.group(3)), int(m_dmy.group(2)), int(m_dmy.group(1)))
                return d.year, d, True
            except ValueError:
                pass

        # 3) Month/Year ("tháng 8/2025", "tháng 09 năm 2026", "08/2025")
        m_my = re.search(r"(?:tháng\s+)?(\d{1,2})\s*(?:/|năm\s+)(202[0-9])\b", q_low)
        if m_my:
            month, year = int(m_my.group(1)), int(m_my.group(2))
            if 1 <= month <= 12:
                return year, date(year, month, 15), True

        # 4) Explicit years mentioned
        years = [int(y) for y in re.findall(r"\b(202[0-7])\b", q_low)]
        if years:
            # If user asks "Năm 2026 ... có còn giống năm 2023 không?", prioritize current/newest year
            if any(k in q_low for k in ("hiện nay", "hiện hành", "mới nhất", "chính sách mới", "bây giờ")):
                return self.default_ref_date.year, self.default_ref_date, True
            if len(set(years)) >= 2:
                return max(years), None, True
            y = years[0]
            if y == self.default_ref_date.year and not is_temp_diff:
                return y, self.default_ref_date, False
            return y, None, True

        # 5) Qualitative historical phrases without explicit year
        if any(k in q_low for k in ("quy định cũ", "trước đây", "giai đoạn cũ", "hết hiệu lực")):
            return 2025, None, True

        return self.default_ref_date.year, self.default_ref_date, is_temp_diff

    def _infer_colloquial_fares(
        self, q_low: str, target_airlines: list[AirlineCode], explicit_fares: list[FareClass]
    ) -> list[FareClass]:
        if explicit_fares:
            return explicit_fares
        inferred: list[FareClass] = []
        if any(k in q_low for k in _CHEAPEST_FARE_KWS):
            if AirlineCode.VIETJET_AIR in target_airlines or not target_airlines:
                inferred.append(FareClass.ECO)
            if AirlineCode.SUN_PHUQUOC_AIRWAYS in target_airlines or not target_airlines:
                inferred.append(FareClass.ECONOMY_LITE)
        elif any(k in q_low for k in _HIGHEST_FARE_KWS):
            if AirlineCode.VIETJET_AIR in target_airlines or not target_airlines:
                inferred.append(FareClass.SKYBOSS_BUSINESS)
            if AirlineCode.SUN_PHUQUOC_AIRWAYS in target_airlines or not target_airlines:
                inferred.append(FareClass.BUSINESS_ELITE)
        elif re.search(r"\bthương gia\b|\bbusiness\b", q_low):
            if AirlineCode.VIETJET_AIR in target_airlines:
                inferred.extend([FareClass.SKYBOSS_BUSINESS, FareClass.SKYBOSS])
            if AirlineCode.SUN_PHUQUOC_AIRWAYS in target_airlines:
                inferred.extend([FareClass.BUSINESS_PRIME, FareClass.BUSINESS_ELITE])
        return list(dict.fromkeys(inferred))

    def extract(self, query: str) -> tuple[ExtractedQueryEntities, Optional[date]]:
        """
        Parse raw user query into structured ExtractedQueryEntities E(q) and optional
        exact reference date for day-level temporal tree pruning.
        """
        q_low = query.lower().strip()
        resolved = self.store.resolve_redirects(query)

        # 1) Carrier disambiguation (handling comparative & cross-airline traps)
        positioned_airlines = self._find_airlines_with_positions(q_low)
        all_airlines = [code for _, code in positioned_airlines]

        target_airlines: list[AirlineCode] = []
        mentioned_other: list[AirlineCode] = []

        is_side_by_side = len(all_airlines) >= 2 and any(k in q_low for k in _COMPARATIVE_KEYWORDS)
        if len(all_airlines) >= 2 and not is_side_by_side:
            # Check if an earlier carrier appears inside a contrastive/background clause ("So với X, ... Y ...")
            bg_airlines: set[AirlineCode] = set()
            for pat in _BACKGROUND_CARRIER_PATTERNS:
                for m in re.finditer(pat, q_low):
                    clause = m.group(1)
                    for _, acode in self._find_airlines_with_positions(clause):
                        bg_airlines.add(acode)
            remaining = [a for a in all_airlines if a not in bg_airlines]
            if remaining and bg_airlines:
                target_airlines = remaining
                mentioned_other = [a for a in all_airlines if a in bg_airlines]
            else:
                # Default when 2 airlines appear without explicit "so sánh": keep both to avoid dropping either
                target_airlines = all_airlines
        else:
            target_airlines = all_airlines

        # 2) Services & Fare Classes (explicit + colloquial fallback)
        services: list[ServiceDomain] = resolved["services"]
        fare_classes = self._infer_colloquial_fares(q_low, target_airlines, resolved["fare_classes"])

        # 3) Route scope
        route_scope: Optional[RouteScope] = None
        has_dom = any(k in q_low for k in _DOMESTIC_KEYWORDS)
        has_int = any(k in q_low for k in _INTERNATIONAL_KEYWORDS)
        if has_dom and not has_int:
            route_scope = RouteScope.DOMESTIC
        elif has_int and not has_dom:
            route_scope = RouteScope.INTERNATIONAL
        elif has_dom and has_int:
            route_scope = RouteScope.ALL

        # 4) Temporal extraction
        ref_year, ref_date, is_temp_query = self._extract_temporal(q_low)

        # 5) KG expansion trigger & Intent classification
        needs_kg = any(k in q_low for k in _KG_TRIGGER_KEYWORDS)

        if is_side_by_side or (len(target_airlines) >= 2):
            intent = QueryIntent.COMPARATIVE
        elif is_temp_query and any(k in q_low for k in _TEMPORAL_DIFF_KEYWORDS):
            intent = QueryIntent.TEMPORAL_DIFF
        elif needs_kg:
            intent = QueryIntent.EXCEPTION_OR_FEE
        elif len(services) >= 2 or (len(fare_classes) >= 1 and route_scope is not None):
            intent = QueryIntent.MULTI_CONDITION
        else:
            intent = QueryIntent.SINGLE_POLICY

        # Build canonical normalized query expansion (helps dense + BM25 match formal policy text)
        norm_tokens = [query]
        for a in target_airlines:
            norm_tokens.append(a.value.replace("_", " "))
        for f in fare_classes:
            norm_tokens.append(f.value.replace("_", " "))
        normalized_query = " ".join(norm_tokens)

        entities = ExtractedQueryEntities(
            target_airlines=target_airlines,
            mentioned_other_airlines=mentioned_other,
            services=services,
            fare_classes=fare_classes,
            route_scope=route_scope,
            ref_year=ref_year,
            intent=intent,
            needs_kg_expansion=needs_kg,
            normalized_query=normalized_query,
            confidence=0.95 if target_airlines else 0.75,
        )
        return entities, ref_date
