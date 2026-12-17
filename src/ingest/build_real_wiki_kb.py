"""
Stage A2: Real Aviation Wiki Knowledge Base Builder (Vietjet Air + Sun PhuQuoc Airways + CAAV).

Ingests the verified real datasets collected in Stage 2A:
  - data/raw/policies/policies_vietjet.csv      (147 real Vietjet Air policy records)
  - data/raw/policies/policies_sunphuquoc.csv   (185 real Sun PhuQuoc Airways policy records)
  - data/raw/policies/caav_general.csv          (10 real CAAV general regulation records)
  - data/raw/faq/faq_vietjet.csv                (50 real verbatim Vietjet FAQs)
  - data/raw/faq/faq_sunphuquoc.csv             (50 real verbatim Sun PhuQuoc FAQs)

Outputs:
  - data/raw/policies/policies_332_plus_caav.csv  (merged 342-record CSV)
  - data/raw/faq/faq_100.csv                      (merged 100-FAQ CSV)
  - data/wiki_pages/aviation_wiki_kb_real.json    (validated 342-page Wiki KB JSON)
  - data/wiki_pages/aviation_wiki_kb.json         (canonical active KB pointer)
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Optional

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.schema import (
    AirlineCode,
    FareClass,
    InfoboxAttributes,
    PolicyStatus,
    RelationType,
    SemanticLink,
    ServiceDomain,
    TemporalWindow,
    TreeMetadata,
    WikiPolicyPage,
)
from src.taxonomy import AIRLINE_META, FARE_META, SERVICE_META


def _parse_date(val: Any) -> Optional[date]:
    if pd.isna(val) or not str(val).strip():
        return None
    return date.fromisoformat(str(val).strip()[:10])


def _parse_float(val: Any) -> Optional[float]:
    if pd.isna(val) or str(val).strip() == "":
        return None
    return float(val)


def _parse_int(val: Any) -> Optional[int]:
    if pd.isna(val) or str(val).strip() == "":
        return None
    return int(round(float(val)))


def _parse_bool(val: Any) -> Optional[bool]:
    if pd.isna(val) or str(val).strip() == "":
        return None
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in {"true", "1", "yes"}:
        return True
    if s in {"false", "0", "no"}:
        return False
    return None


def _clean_str(val: Any) -> str:
    if pd.isna(val):
        return ""
    return str(val).strip()


def _infer_relation_type(src_row: dict[str, Any], tgt_row: dict[str, Any]) -> RelationType:
    """Assign a typed KG relation label to an explicit related_topics link."""
    if tgt_row["airline"] == AirlineCode.CAAV_GENERAL.value:
        if tgt_row["service"] in {ServiceDomain.CHECKIN_POLICY.value, ServiceDomain.TICKET_CHANGE.value}:
            return RelationType.GOVERNED_BY
        return RelationType.HAS_EXCEPTION
    if pd.notna(tgt_row.get("fee_vnd")) and float(tgt_row["fee_vnd"]) > 0:
        return RelationType.RELATED_FEE
    tgt_title_low = str(tgt_row.get("title", "")).lower()
    if any(k in tgt_title_low for k in ("phí", "quá cước", "quá cân", "no-show", "noshow", "phụ thu")):
        return RelationType.RELATED_FEE
    if tgt_row["service"] == ServiceDomain.SPECIAL_RULES.value:
        return RelationType.HAS_EXCEPTION
    if tgt_row["service"] in {ServiceDomain.CHECKIN_POLICY.value, ServiceDomain.TICKET_CHANGE.value}:
        return RelationType.REQUIRES
    return RelationType.SEE_ALSO


def _caav_governance_targets(airline: AirlineCode, service: ServiceDomain, route_scope: str) -> list[tuple[str, RelationType, str]]:
    """Map carrier policy pages to the applicable real CAAV general regulation nodes."""
    if airline == AirlineCode.CAAV_GENERAL:
        return []
    rs = route_scope.lower()
    is_dom = rs.startswith("domestic") or rs in {"all", "all_lt7h"}
    is_int = rs.startswith("international") or rs in {"all", "all_lt7h"}

    links: list[tuple[str, RelationType, str]] = []
    if service == ServiceDomain.CARRY_ON_BAGGAGE:
        links.append(("CAAV_CARRYON_GEN_ALL_001", RelationType.HAS_EXCEPTION, "Quy định chung CAAV về pin lithium & sạc dự phòng"))
        links.append(("CAAV_SPECIAL_GEN_ALL_001", RelationType.GOVERNED_BY, "Danh mục vật phẩm nguy hiểm bị cấm (CAAV)"))
        if is_int:
            links.append(("CAAV_CARRYON_GEN_INT_001", RelationType.HAS_EXCEPTION, "Quy định chung CAAV về chất lỏng <=100ml quốc tế"))
    elif service == ServiceDomain.CHECKED_BAGGAGE:
        links.append(("CAAV_CARRYON_GEN_ALL_001", RelationType.HAS_EXCEPTION, "Cấm để pin sạc dự phòng trong hành lý ký gửi (CAAV)"))
        links.append(("CAAV_SPECIAL_GEN_ALL_001", RelationType.GOVERNED_BY, "Danh mục vật phẩm nguy hiểm bị cấm (CAAV)"))
    elif service == ServiceDomain.CHECKIN_POLICY:
        if is_dom:
            links.append(("CAAV_CHECKIN_GEN_DOM_001", RelationType.REQUIRES, "Giấy tờ tùy thân nội địa (TT 14/2026/TT-BCA)"))
        if is_int:
            links.append(("CAAV_CHECKIN_GEN_INT_001", RelationType.REQUIRES, "Hộ chiếu & thị thực chuyến bay quốc tế (CAAV)"))
    elif service == ServiceDomain.TICKET_REFUND:
        links.append(("CAAV_SPECIAL_GEN_ALL_003", RelationType.HAS_EXCEPTION, "Bồi thường ứng trước khi chậm kéo dài/hủy chuyến (TT 48/2026/TT-BXD)"))
        links.append(("CAAV_SPECIAL_GEN_ALL_002", RelationType.SEE_ALSO, "Dịch vụ tại sân bay khi chậm chuyến (TT 48/2026/TT-BXD)"))
    elif service == ServiceDomain.TICKET_CHANGE:
        links.append(("CAAV_CHANGE_GEN_ALL_001", RelationType.GOVERNED_BY, "Thay đổi số hiệu chuyến bay được xem là hủy chuyến (TT 48/2026/TT-BXD)"))
    return links


def merge_raw_datasets() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Merge per-airline policy & FAQ CSVs into canonical combined CSV files."""
    pol_dir = ROOT / "data" / "raw" / "policies"
    faq_dir = ROOT / "data" / "raw" / "faq"

    df_vj = pd.read_csv(pol_dir / "policies_vietjet.csv")
    df_spa = pd.read_csv(pol_dir / "policies_sunphuquoc.csv")
    df_caav = pd.read_csv(pol_dir / "caav_general.csv")
    df_policies = pd.concat([df_vj, df_spa, df_caav], ignore_index=True)
    df_policies.to_csv(pol_dir / "policies_332_plus_caav.csv", index=False, encoding="utf-8-sig")

    df_faq_vj = pd.read_csv(faq_dir / "faq_vietjet.csv")
    df_faq_spa = pd.read_csv(faq_dir / "faq_sunphuquoc.csv")
    df_faq = pd.concat([df_faq_vj, df_faq_spa], ignore_index=True)
    df_faq.to_csv(faq_dir / "faq_100.csv", index=False, encoding="utf-8-sig")

    return df_policies, df_faq


def build_real_wiki_pages(df_policies: pd.DataFrame) -> list[WikiPolicyPage]:
    """Convert all 342 real policy rows into schema-validated WikiPolicyPage instances."""
    rows_by_id: dict[str, dict[str, Any]] = {}
    for _, r in df_policies.iterrows():
        d = r.to_dict()
        rows_by_id[str(d["record_id"]).strip()] = d

    # Index active/superseded records by tree coordinate to link temporal SUPERSEDES chains
    coord_buckets: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for d in rows_by_id.values():
        key = (str(d["airline"]), str(d["service"]), str(d["fare_class"]), str(d["route_scope"]))
        coord_buckets[key].append(d)

    supersedes_map: dict[str, list[str]] = defaultdict(list)
    for key, bucket in coord_buckets.items():
        active_items = [x for x in bucket if str(x["status"]).strip() == "active"]
        sup_items = [x for x in bucket if str(x["status"]).strip() == "superseded"]
        if not active_items or not sup_items:
            continue
        for act in active_items:
            act_from = _parse_date(act.get("valid_from"))
            if act_from is None:
                continue
            for old in sup_items:
                old_to = _parse_date(old.get("valid_to"))
                if old_to is not None and old_to < act_from:
                    supersedes_map[str(act["record_id"]).strip()].append(str(old["record_id"]).strip())

    pages: list[WikiPolicyPage] = []
    for pid, d in rows_by_id.items():
        airline = AirlineCode(_clean_str(d["airline"]))
        service = ServiceDomain(_clean_str(d["service"]))
        fare = FareClass(_clean_str(d["fare_class"]))
        route_scope = _clean_str(d["route_scope"]) or "all"
        status = PolicyStatus(_clean_str(d["status"]) or "active")

        temporal = TemporalWindow(
            valid_from=_parse_date(d.get("valid_from")),
            valid_to=_parse_date(d.get("valid_to")),
        )

        # Structured Infobox attributes
        deadline_min = _parse_int(d.get("deadline_min"))
        change_hours = (
            deadline_min // 60
            if (deadline_min is not None and deadline_min >= 120 and service in {ServiceDomain.TICKET_CHANGE, ServiceDomain.TICKET_REFUND})
            else None
        )
        infobox = InfoboxAttributes(
            weight_limit_kg=_parse_float(d.get("weight_limit_kg")),
            dimensions_cm=_clean_str(d.get("dimensions_cm")) or None,
            fee_vnd=_parse_int(d.get("fee_vnd")),
            refundable=_parse_bool(d.get("refundable")),
            changeable=_parse_bool(d.get("changeable")),
            deadline_before_departure_min=deadline_min,
            change_deadline_hours=change_hours,
            extra={"route_scope": route_scope},
        )

        # Build deduplicated typed KG links
        links: list[SemanticLink] = []
        seen_links: set[tuple[str, str]] = set()

        def _add_link(target_id: str, rel: RelationType, desc: str) -> None:
            if target_id == pid or target_id not in rows_by_id:
                return
            key = (target_id, rel.value)
            if key not in seen_links:
                seen_links.add(key)
                links.append(SemanticLink(relation=rel, target_id=target_id, description=desc))

        # 1) Temporal SUPERSEDES chains (strictly earlier superseded policies)
        for old_id in supersedes_map.get(pid, []):
            old_t = _clean_str(rows_by_id[old_id].get("valid_to"))
            _add_link(old_id, RelationType.SUPERSEDES, f"Thay thế phiên bản hiệu lực đến {old_t}")

        # 2) Explicit related_topics from Huy's verified CSV
        rt_raw = _clean_str(d.get("related_topics"))
        if rt_raw:
            for tid in [x.strip() for x in rt_raw.split(";") if x.strip()]:
                if tid in rows_by_id:
                    rel = _infer_relation_type(d, rows_by_id[tid])
                    _add_link(tid, rel, _clean_str(rows_by_id[tid].get("title"))[:100])

        # 3) Domain governance links to the 10 real CAAV general regulations
        for caav_id, rel, desc in _caav_governance_targets(airline, service, route_scope):
            _add_link(caav_id, rel, desc)

        # Bilingual synonyms & redirects for Wiki representation (C2)
        aname = AIRLINE_META[airline]["name"]
        sname = SERVICE_META[service]["name"]
        fname = FARE_META[fare]["name"]
        syns = list(
            dict.fromkeys(
                AIRLINE_META[airline]["synonyms"][:4]
                + SERVICE_META[service]["synonyms"][:4]
                + (FARE_META[fare]["synonyms"][:3] if fare != FareClass.GENERAL else [])
            )
        )

        is_aux = airline == AirlineCode.CAAV_GENERAL or fare == FareClass.GENERAL
        categories = [aname, sname, fname, f"Route:{route_scope}", f"Status:{status.value}"]

        pages.append(
            WikiPolicyPage(
                page_id=pid,
                title=_clean_str(d["title"]),
                is_auxiliary=is_aux,
                categories=categories,
                metadata=TreeMetadata(
                    airline=airline,
                    service=service,
                    fare_class=fare,
                    route_scope=route_scope,
                    temporal=temporal,
                    status=status,
                ),
                tree_path=f"Aviation > {airline.value} > {service.value} > {fare.value}",
                infobox=infobox,
                synonyms=syns,
                semantic_links=links,
                summary=_clean_str(d["summary"]),
                body=_clean_str(d["body"]),
                source_ref=_clean_str(d.get("source_url")) or f"Official Policy ({aname})",
                captured_date=_clean_str(d.get("captured_date")) or None,
            )
        )

    return pages


def save_real_wiki_kb() -> tuple[list[WikiPolicyPage], pd.DataFrame]:
    df_policies, df_faq = merge_raw_datasets()
    pages = build_real_wiki_pages(df_policies)

    payload = {
        "schema_version": "2.0-real",
        "framework": "Aviation Wiki-Based Semantic Knowledge Framework (Real Data: Vietjet Air + Sun PhuQuoc Airways + CAAV)",
        "total_pages": len(pages),
        "airline_counts": {
            a: sum(1 for p in pages if p.metadata.airline.value == a)
            for a in sorted({p.metadata.airline.value for p in pages})
        },
        "active_pages": sum(1 for p in pages if p.metadata.status == PolicyStatus.ACTIVE),
        "superseded_pages": sum(1 for p in pages if p.metadata.status == PolicyStatus.SUPERSEDED),
        "fare_specific_pages": sum(1 for p in pages if not p.is_auxiliary),
        "general_and_caav_pages": sum(1 for p in pages if p.is_auxiliary),
        "pages": [p.model_dump(mode="json") for p in pages],
    }

    for out_name in ("aviation_wiki_kb_real.json", "aviation_wiki_kb.json"):
        out_path = ROOT / "data" / "wiki_pages" / out_name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return pages, df_faq


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    pages, df_faq = save_real_wiki_kb()
    print(f"Built REAL Aviation Wiki KB: {len(pages)} pages | Merged FAQ: {len(df_faq)} questions")
