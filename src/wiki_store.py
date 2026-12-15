"""
C2: Wiki-Style Semantic Knowledge Store, Lightweight Knowledge Graph & Validator.

Manages the curated Aviation Wiki KB, constructs the Wiki-induced Lightweight
Knowledge Graph G = (V, E_hier U E_rel) using NetworkX, provides bilingual
redirect/synonym lookup, performs 1-hop temporal-safe KG traversal, and runs
automated schema/referential/temporal consistency validation for OTA maintenance.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Optional

import networkx as nx

from src.build_kb import AIRLINE_META, FARE_META, SERVICE_META
from src.schema import (
    AirlineCode,
    FareClass,
    PolicyStatus,
    RelationType,
    ServiceDomain,
    WikiPolicyPage,
)
from src.semantic_tree import AviationSemanticTree


class AviationWikiStore:
    """Unified manager for Aviation Wiki pages (C2), Semantic Tree (C1), and Lightweight KG."""

    def __init__(self, pages: list[WikiPolicyPage]) -> None:
        self.pages: list[WikiPolicyPage] = list(pages)
        self.pages_by_id: dict[str, WikiPolicyPage] = {p.page_id: p for p in self.pages}

        # C1: Five-level Aviation Semantic Tree T = (V, E_hier, M)
        self.tree: AviationSemanticTree = AviationSemanticTree.from_pages(self.pages)

        # C2: Wiki-induced Lightweight Knowledge Graph (semantic cross-links E_rel)
        self.kg: nx.MultiDiGraph = nx.MultiDiGraph()
        self._build_kg()

        # Unified Graph G = (V, E_hier U E_rel)
        self.unified_graph: nx.MultiDiGraph = self._build_unified_graph()

        # Bilingual Redirect / Synonym Indices (sorted by term length descending)
        self.airline_redirects: list[tuple[str, AirlineCode]] = self._build_enum_redirects(AIRLINE_META)
        self.service_redirects: list[tuple[str, ServiceDomain]] = self._build_enum_redirects(SERVICE_META)
        self.fare_redirects: list[tuple[str, FareClass]] = self._build_enum_redirects(FARE_META)
        self.concept_redirects: list[tuple[str, str]] = self._build_concept_redirects()

    @classmethod
    def from_json(cls, path: Path | str = Path("data/wiki_pages/aviation_wiki_kb.json")) -> "AviationWikiStore":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        pages = [WikiPolicyPage.model_validate(item) for item in raw["pages"]]
        return cls(pages)

    def _build_kg(self) -> None:
        for page in self.pages:
            self.kg.add_node(
                page.page_id,
                title=page.title,
                airline=page.metadata.airline.value,
                service=page.metadata.service.value,
                fare_class=page.metadata.fare_class.value,
                is_auxiliary=page.is_auxiliary,
                status=page.metadata.status.value,
                valid_from=page.metadata.temporal.valid_from.isoformat(),
                valid_to=page.metadata.temporal.valid_to.isoformat(),
            )
        for page in self.pages:
            for link in page.semantic_links:
                self.kg.add_edge(
                    page.page_id,
                    link.target_id,
                    relation=link.relation.value,
                    description=link.description,
                    edge_kind="semantic",
                )

    def _build_unified_graph(self) -> nx.MultiDiGraph:
        g = nx.MultiDiGraph()
        for nid, attrs in self.tree.graph.nodes(data=True):
            g.add_node(nid, **attrs)
        for u, v, attrs in self.tree.graph.edges(data=True):
            g.add_edge(u, v, **attrs)
        for u, v, attrs in self.kg.edges(data=True):
            u_node = self.tree.leaf_node_by_page_id.get(u, f"L4:{u}")
            v_node = self.tree.leaf_node_by_page_id.get(v, f"L4:{v}")
            g.add_edge(u_node, v_node, **attrs)
        return g

    @staticmethod
    def _build_enum_redirects(meta_map: dict[Any, dict[str, Any]]) -> list[tuple[str, Any]]:
        pairs: list[tuple[str, Any]] = []
        for code, info in meta_map.items():
            terms = {code.value, code.value.replace("_", " "), info["name"]} | set(info.get("synonyms", []))
            for t in terms:
                cleaned = t.strip().lower()
                if cleaned:
                    pairs.append((cleaned, code))
        return sorted(pairs, key=lambda x: len(x[0]), reverse=True)

    def _build_concept_redirects(self) -> list[tuple[str, str]]:
        pairs: list[tuple[str, str]] = []
        for page in self.pages:
            if page.is_auxiliary:
                for syn in page.synonyms:
                    cleaned = syn.strip().lower()
                    if cleaned:
                        pairs.append((cleaned, page.page_id))
        return sorted(pairs, key=lambda x: len(x[0]), reverse=True)

    # ------------------------------------------------------------------
    # Redirect / Synonym matching & 1-hop KG traversal
    # ------------------------------------------------------------------
    def resolve_redirects(self, text: str) -> dict[str, Any]:
        """Longest-match bilingual redirect resolution over Wiki synonym tables."""
        q_low = text.lower()
        found_airlines: list[AirlineCode] = []
        for term, code in self.airline_redirects:
            if code == AirlineCode.CAAV_GENERAL:
                continue
            if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", q_low):
                if code not in found_airlines:
                    found_airlines.append(code)

        found_services: list[ServiceDomain] = []
        for term, code in self.service_redirects:
            if code == ServiceDomain.SPECIAL_RULES:
                continue
            if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", q_low):
                if code not in found_services:
                    found_services.append(code)

        found_fares: list[FareClass] = []
        for term, code in self.fare_redirects:
            if code == FareClass.GENERAL:
                continue
            if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", q_low):
                if code not in found_fares:
                    found_fares.append(code)

        found_aux_ids: list[str] = []
        for term, pid in self.concept_redirects:
            if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", q_low):
                if pid not in found_aux_ids:
                    found_aux_ids.append(pid)

        return {
            "airlines": found_airlines,
            "services": found_services,
            "fare_classes": found_fares,
            "auxiliary_concepts": found_aux_ids,
        }

    def get_1hop_neighbors(
        self,
        page_id: str,
        ref_year: int = 2026,
        relation_types: Optional[set[RelationType]] = None,
        exclude_superseded: bool = True,
    ) -> list[tuple[WikiPolicyPage, RelationType, str]]:
        """
        Traverse outgoing typed Wiki cross-links (v, r, u) in E_rel with temporal safety.
        """
        if page_id not in self.kg:
            return []
        neighbors: list[tuple[WikiPolicyPage, RelationType, str]] = []
        seen: set[tuple[str, str]] = set()
        for _, target_id, data in self.kg.out_edges(page_id, data=True):
            rel = RelationType(data["relation"])
            if relation_types is not None and rel not in relation_types:
                continue
            if exclude_superseded and rel == RelationType.SUPERSEDES:
                continue
            target_page = self.pages_by_id.get(target_id)
            if target_page is None:
                continue
            if not target_page.metadata.temporal.contains_year(ref_year):
                continue
            key = (target_id, rel.value)
            if key not in seen:
                seen.add(key)
                neighbors.append((target_page, rel, data.get("description", "")))
        return neighbors

    # ------------------------------------------------------------------
    # Paper 1 Core: Automated KB Integrity & Consistency Validator
    # ------------------------------------------------------------------
    def validate_kb(self) -> dict[str, Any]:
        """
        Audit schema integrity, referential integrity, temporal non-overlap,
        supersession chains, and service-specific Infobox completeness.
        """
        errors: list[str] = []
        warnings: list[str] = []

        # 1) Unique IDs
        id_counts = Counter(p.page_id for p in self.pages)
        duplicate_ids = [pid for pid, cnt in id_counts.items() if cnt > 1]
        if duplicate_ids:
            errors.append(f"Duplicate page_ids: {duplicate_ids}")

        # 2) Referential integrity & no self-loops
        broken_links = 0
        self_loops = 0
        for p in self.pages:
            for link in p.semantic_links:
                if link.target_id not in self.pages_by_id:
                    broken_links += 1
                    errors.append(f"Broken link: {p.page_id} -> {link.target_id}")
                if link.target_id == p.page_id:
                    self_loops += 1
                    errors.append(f"Self-loop detected on {p.page_id}")

        # 3) Temporal non-overlap for identical core policy coordinates
        coord_groups: dict[tuple[str, str, str, str], list[WikiPolicyPage]] = defaultdict(list)
        for p in self.pages:
            if not p.is_auxiliary:
                key = (
                    p.metadata.airline.value,
                    p.metadata.service.value,
                    p.metadata.fare_class.value,
                    p.metadata.route_scope.value,
                )
                coord_groups[key].append(p)

        temporal_overlaps = 0
        for key, group in coord_groups.items():
            sorted_g = sorted(group, key=lambda x: x.metadata.temporal.valid_from)
            for i in range(len(sorted_g) - 1):
                cur_t = sorted_g[i].metadata.temporal
                nxt_t = sorted_g[i + 1].metadata.temporal
                if cur_t.valid_to >= nxt_t.valid_from:
                    temporal_overlaps += 1
                    errors.append(
                        f"Temporal overlap on {key}: {sorted_g[i].page_id} ({cur_t.format_period()}) "
                        f"vs {sorted_g[i+1].page_id} ({nxt_t.format_period()})"
                    )

        # 4) Supersession chain integrity (active 2025+ core policies must link to earlier superseded version)
        supersession_checked = 0
        supersession_valid = 0
        for p in self.pages:
            if not p.is_auxiliary and p.metadata.status == PolicyStatus.ACTIVE:
                supersession_checked += 1
                sup_links = [l for l in p.semantic_links if l.relation == RelationType.SUPERSEDES]
                if not sup_links:
                    errors.append(f"Missing SUPERSEDES link on active policy {p.page_id}")
                    continue
                target = self.pages_by_id.get(sup_links[0].target_id)
                if (
                    target is not None
                    and target.metadata.status == PolicyStatus.SUPERSEDED
                    and target.metadata.temporal.valid_to < p.metadata.temporal.valid_from
                ):
                    supersession_valid += 1
                else:
                    errors.append(f"Invalid SUPERSEDES chain: {p.page_id} -> {sup_links[0].target_id}")

        # 5) Service-domain Infobox completeness for core leaves
        required_field_by_service = {
            ServiceDomain.CARRY_ON_BAGGAGE: "weight_limit_kg",
            ServiceDomain.CHECKED_BAGGAGE: "weight_limit_kg",
            ServiceDomain.TICKET_REFUND: "refundable",
            ServiceDomain.TICKET_CHANGE: "changeable",
            ServiceDomain.CHECKIN_POLICY: "deadline_before_departure_min",
        }
        core_total = 0
        infobox_complete = 0
        for p in self.pages:
            if not p.is_auxiliary:
                core_total += 1
                req_field = required_field_by_service.get(p.metadata.service)
                if req_field and getattr(p.infobox, req_field, None) is not None:
                    infobox_complete += 1
                else:
                    warnings.append(f"Missing required infobox field '{req_field}' on {p.page_id}")

        tree_stats = self.tree.summary_stats()
        if not tree_stats["is_valid_tree"]:
            errors.append("Semantic Tree failed DAG/Tree topology validation")

        return {
            "passed": len(errors) == 0,
            "total_pages_validated": len(self.pages),
            "duplicate_ids": len(duplicate_ids),
            "broken_links": broken_links,
            "self_loops": self_loops,
            "temporal_overlaps": temporal_overlaps,
            "supersession_integrity_pct": round(
                100.0 * supersession_valid / max(supersession_checked, 1), 2
            ),
            "infobox_completeness_pct": round(100.0 * infobox_complete / max(core_total, 1), 2),
            "is_valid_semantic_tree": tree_stats["is_valid_tree"],
            "errors": errors,
            "warnings": warnings,
        }

    # ------------------------------------------------------------------
    # KG statistics & OTA Maintenance Locality Analysis (Paper 1)
    # ------------------------------------------------------------------
    def kg_stats(self) -> dict[str, Any]:
        rel_counts = Counter(data["relation"] for _, _, data in self.kg.edges(data=True))
        n_nodes = self.kg.number_of_nodes()
        n_edges = self.kg.number_of_edges()
        out_degs = [d for _, d in self.kg.out_degree()]
        in_degs = [d for _, d in self.kg.in_degree()]

        # Top auxiliary hubs by incoming references
        hub_pages = sorted(
            [
                (pid, self.kg.in_degree(pid), self.pages_by_id[pid].title)
                for pid in self.kg.nodes()
                if self.pages_by_id[pid].is_auxiliary
            ],
            key=lambda x: x[1],
            reverse=True,
        )

        # Unique (u, v) pairs for simple directed graph density
        simple_dg = nx.DiGraph(self.kg)
        return {
            "kg_nodes": n_nodes,
            "kg_semantic_edges": n_edges,
            "unified_graph_nodes": self.unified_graph.number_of_nodes(),
            "unified_graph_total_edges": self.unified_graph.number_of_edges(),
            "edges_by_relation": dict(sorted(rel_counts.items())),
            "avg_out_degree": round(sum(out_degs) / max(n_nodes, 1), 3),
            "avg_in_degree": round(sum(in_degs) / max(n_nodes, 1), 3),
            "simple_graph_density": round(nx.density(simple_dg), 4),
            "weakly_connected_components": nx.number_weakly_connected_components(self.kg),
            "top_auxiliary_hubs": [
                {"page_id": pid, "dependent_policies": deg, "title": title}
                for pid, deg, title in hub_pages[:10]
            ],
        }

    def maintenance_impact_analysis(self) -> dict[str, Any]:
        """
        Compare OTA policy update effort:
          - Wiki-based Model (C1+C2): 1 atomic edit on an auxiliary rule page propagates
            automatically to all dependent policy leaves via typed KG links.
          - Flat Document Store: requires editing every duplicated policy document that
            embeds that rule inline.
        """
        caav_fanout = [
            self.kg.in_degree(p.page_id)
            for p in self.pages
            if p.metadata.airline == AirlineCode.CAAV_GENERAL
        ]
        carrier_aux_fanout = [
            self.kg.in_degree(p.page_id)
            for p in self.pages
            if p.is_auxiliary and p.metadata.airline != AirlineCode.CAAV_GENERAL
        ]
        total_aux_fanout = caav_fanout + carrier_aux_fanout
        avg_flat_edits_caav = sum(caav_fanout) / max(len(caav_fanout), 1)
        avg_flat_edits_carrier = sum(carrier_aux_fanout) / max(len(carrier_aux_fanout), 1)
        avg_flat_edits_all = sum(total_aux_fanout) / max(len(total_aux_fanout), 1)

        return {
            "wiki_atomic_edits_per_rule_change": 1,
            "avg_flat_docs_impacted_caav_rule": round(avg_flat_edits_caav, 2),
            "avg_flat_docs_impacted_carrier_aux_rule": round(avg_flat_edits_carrier, 2),
            "avg_flat_docs_impacted_all_aux_rules": round(avg_flat_edits_all, 2),
            "edit_reduction_factor_caav": f"{avg_flat_edits_caav:.1f}x",
            "edit_reduction_factor_all_aux": f"{avg_flat_edits_all:.1f}x",
            "max_fanout_single_rule": max(total_aux_fanout, default=0),
        }
