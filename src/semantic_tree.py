"""
C1: Aviation Semantic Tree Model T = (V, E_hier, M).

Implements a five-level directed rooted taxonomy over WikiPolicyPage instances:
  Level 0: Root (aviation)
  Level 1: Carrier / Authority (vietnam_airlines, vietjet_air, ..., caav_general)
  Level 2: Service Domain (carry_on_baggage, checked_baggage, ...)
  Level 3: Fare Class / Condition (economy_saver, economy_flex, business, general)
  Level 4: Time-Versioned Policy Leaf (page_id)

Supports taxonomic traversal, parent-to-child policy inheritance, and deterministic
branch pruning P(T, E(q), t_ref) with Controlled Hierarchical Relaxation (Eq. 1).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Optional

import networkx as nx

from src.schema import (
    AirlineCode,
    FareClass,
    PolicyStatus,
    SemanticTreeNode,
    ServiceDomain,
    WikiPolicyPage,
)


@dataclass
class PruneResult:
    """Output of Semantic Tree pruning P(T, E(q), t_ref)."""

    pages: list[WikiPolicyPage]
    fallback_level: int = 0
    applied_constraints: dict[str, list[str] | int] = field(default_factory=dict)


class AviationSemanticTree:
    """Five-level hierarchical Aviation Semantic Tree backed by NetworkX DiGraph."""

    ROOT_ID = "L0:aviation"

    def __init__(self) -> None:
        self.graph: nx.DiGraph = nx.DiGraph()
        self.nodes: dict[str, SemanticTreeNode] = {}
        self.pages_by_id: dict[str, WikiPolicyPage] = {}
        self.leaf_node_by_page_id: dict[str, str] = {}
        self._init_root()

    def _init_root(self) -> None:
        root = SemanticTreeNode(
            node_id=self.ROOT_ID,
            parent_id=None,
            level=0,
            label="Aviation",
            tree_path="Aviation",
            is_leaf=False,
        )
        self._add_node(root)

    def _add_node(self, node: SemanticTreeNode) -> None:
        if node.node_id not in self.nodes:
            self.nodes[node.node_id] = node
            self.graph.add_node(
                node.node_id,
                level=node.level,
                label=node.label,
                is_leaf=node.is_leaf,
                wiki_page_id=node.wiki_page_id,
            )
            if node.parent_id is not None:
                self.graph.add_edge(node.parent_id, node.node_id, edge_kind="hierarchical")

    def add_page(self, page: WikiPolicyPage) -> str:
        """Insert a WikiPolicyPage into the 5-level tree, creating intermediate nodes as needed."""
        airline = page.metadata.airline.value
        service = page.metadata.service.value
        fare = page.metadata.fare_class.value

        l1_id = f"L1:{airline}"
        l2_id = f"L2:{airline}:{service}"
        l3_id = f"L3:{airline}:{service}:{fare}"
        l4_id = f"L4:{page.page_id}"

        self._add_node(
            SemanticTreeNode(
                node_id=l1_id,
                parent_id=self.ROOT_ID,
                level=1,
                label=airline,
                tree_path=f"Aviation > {airline}",
            )
        )
        self._add_node(
            SemanticTreeNode(
                node_id=l2_id,
                parent_id=l1_id,
                level=2,
                label=service,
                tree_path=f"Aviation > {airline} > {service}",
            )
        )
        self._add_node(
            SemanticTreeNode(
                node_id=l3_id,
                parent_id=l2_id,
                level=3,
                label=fare,
                tree_path=f"Aviation > {airline} > {service} > {fare}",
            )
        )
        self._add_node(
            SemanticTreeNode(
                node_id=l4_id,
                parent_id=l3_id,
                level=4,
                label=page.page_id,
                tree_path=f"Aviation > {airline} > {service} > {fare} > {page.page_id}",
                is_leaf=True,
                wiki_page_id=page.page_id,
            )
        )

        self.pages_by_id[page.page_id] = page
        self.leaf_node_by_page_id[page.page_id] = l4_id
        return l4_id

    @classmethod
    def from_pages(cls, pages: Iterable[WikiPolicyPage]) -> "AviationSemanticTree":
        tree = cls()
        for page in pages:
            tree.add_page(page)
        return tree

    # ------------------------------------------------------------------
    # Tree traversal & taxonomic inheritance
    # ------------------------------------------------------------------
    def get_ancestors(self, node_id: str) -> list[SemanticTreeNode]:
        """Return ancestor chain from Root (Level 0) down to node_id."""
        if node_id not in self.nodes:
            raise KeyError(f"Unknown tree node: {node_id}")
        chain: list[SemanticTreeNode] = []
        cur: Optional[str] = node_id
        while cur is not None:
            node = self.nodes[cur]
            chain.append(node)
            cur = node.parent_id
        return list(reversed(chain))

    def get_subtree_leaves(self, node_id: str) -> list[WikiPolicyPage]:
        """Return all WikiPolicyPages residing in the subtree rooted at node_id."""
        if node_id not in self.graph:
            return []
        desc = nx.descendants(self.graph, node_id) | {node_id}
        leaves = [
            self.pages_by_id[self.nodes[n].wiki_page_id]
            for n in sorted(desc)
            if self.nodes[n].is_leaf and self.nodes[n].wiki_page_id in self.pages_by_id
        ]
        return leaves

    def get_inherited_policies(self, page_id: str, ref_year: int = 2026) -> list[WikiPolicyPage]:
        """
        Taxonomic inheritance: return general carrier rules (same airline, fare=general)
        and CAAV general rules (airline=caav_general) valid at ref_year for the same service.
        """
        page = self.pages_by_id[page_id]
        inherited: list[WikiPolicyPage] = []
        airline = page.metadata.airline.value
        service = page.metadata.service.value

        # 1) Same-carrier general policies under the same service branch
        carrier_gen_branch = f"L3:{airline}:{service}:{FareClass.GENERAL.value}"
        for cand in self.get_subtree_leaves(carrier_gen_branch):
            if cand.page_id != page_id and cand.metadata.temporal.contains_year(ref_year):
                inherited.append(cand)

        # 2) CAAV general rules matching the service (or special rules)
        caav_service_branch = f"L2:{AirlineCode.CAAV_GENERAL.value}:{service}"
        for cand in self.get_subtree_leaves(caav_service_branch):
            if cand.metadata.temporal.contains_year(ref_year):
                inherited.append(cand)

        return inherited

    # ------------------------------------------------------------------
    # Equation (1): Deterministic Tree Pruning with Controlled Relaxation
    # ------------------------------------------------------------------
    def _filter_leaves(
        self,
        airlines: list[AirlineCode],
        services: list[ServiceDomain],
        fare_classes: list[FareClass],
        ref_year: int,
        include_caav: bool,
        include_auxiliary: bool,
        ref_date: Optional[date] = None,
        active_only: bool = False,
    ) -> list[WikiPolicyPage]:
        allowed_airlines = set(airlines)
        if include_caav and allowed_airlines:
            allowed_airlines.add(AirlineCode.CAAV_GENERAL)

        allowed_fares = set(fare_classes)
        if include_auxiliary and allowed_fares:
            allowed_fares.add(FareClass.GENERAL)

        # Traverse only the matching L1 carrier subtrees instead of scanning unrelated branches
        if allowed_airlines:
            candidate_pool: list[WikiPolicyPage] = []
            for a in sorted(allowed_airlines, key=lambda x: x.value):
                candidate_pool.extend(self.get_subtree_leaves(f"L1:{a.value}"))
        else:
            candidate_pool = self.get_subtree_leaves(self.ROOT_ID)

        matched: list[WikiPolicyPage] = []
        for page in candidate_pool:
            m = page.metadata
            if not include_auxiliary and page.is_auxiliary:
                continue
            if active_only and m.status != PolicyStatus.ACTIVE:
                continue
            if ref_date is not None:
                if not m.temporal.contains_date(ref_date):
                    continue
            else:
                if not m.temporal.contains_year(ref_year):
                    continue
            if services and m.service not in services:
                continue
            if allowed_fares and m.fare_class not in allowed_fares:
                continue
            matched.append(page)
        return matched

    def prune(
        self,
        airlines: Optional[list[AirlineCode]] = None,
        services: Optional[list[ServiceDomain]] = None,
        fare_classes: Optional[list[FareClass]] = None,
        ref_year: int = 2026,
        include_caav: bool = False,
        include_auxiliary: bool = True,
        ref_date: Optional[date] = None,
        active_only: bool = False,
    ) -> PruneResult:
        """
        Execute deterministic Semantic Tree pruning P(T, E(q), t_ref) (Eq. 1).

        Controlled Hierarchical Relaxation order if empty:
          Level 0: Exact (airline, service, fare_class, temporal)
          Level 1: Relax fare_class  (keep airline, service, temporal)
          Level 2: Relax service     (keep airline, temporal)
          Level 3: Temporal-only     (keep temporal)
        """
        a_list = list(airlines or [])
        s_list = list(services or [])
        f_list = list(fare_classes or [])
        t_label = ref_date.isoformat() if ref_date else ref_year

        # Level 0: Exact tree constraints
        cands = self._filter_leaves(
            a_list, s_list, f_list, ref_year, include_caav, include_auxiliary, ref_date, active_only
        )
        if cands:
            return PruneResult(
                pages=cands,
                fallback_level=0,
                applied_constraints={
                    "airlines": [a.value for a in a_list],
                    "services": [s.value for s in s_list],
                    "fare_classes": [f.value for f in f_list],
                    "ref_time": t_label,
                },
            )

        # Level 1: Relax fare_class while strictly preserving airline, service, temporal
        if f_list:
            cands = self._filter_leaves(
                a_list, s_list, [], ref_year, include_caav, include_auxiliary, ref_date, active_only
            )
            if cands:
                return PruneResult(
                    pages=cands,
                    fallback_level=1,
                    applied_constraints={
                        "airlines": [a.value for a in a_list],
                        "services": [s.value for s in s_list],
                        "fare_classes": [],
                        "ref_time": t_label,
                    },
                )

        # Level 2: Relax service while strictly preserving airline & temporal
        if s_list and a_list:
            cands = self._filter_leaves(
                a_list, [], [], ref_year, include_caav, include_auxiliary, ref_date, active_only
            )
            if cands:
                return PruneResult(
                    pages=cands,
                    fallback_level=2,
                    applied_constraints={
                        "airlines": [a.value for a in a_list],
                        "services": [],
                        "fare_classes": [],
                        "ref_time": t_label,
                    },
                )

        # Level 3: Temporal-only fallback (never violates temporal boundary)
        cands = self._filter_leaves(
            [], [], [], ref_year, include_caav=True, include_auxiliary=include_auxiliary,
            ref_date=ref_date, active_only=active_only
        )
        return PruneResult(
            pages=cands,
            fallback_level=3,
            applied_constraints={"airlines": [], "services": [], "fare_classes": [], "ref_time": t_label},
        )

    # ------------------------------------------------------------------
    # Structural statistics for Paper 1 evaluation
    # ------------------------------------------------------------------
    def summary_stats(self) -> dict[str, object]:
        level_counts = Counter(n.level for n in self.nodes.values())
        internal_nodes = [n.node_id for n in self.nodes.values() if not n.is_leaf]
        out_degrees = [self.graph.out_degree(nid) for nid in internal_nodes]
        avg_branching = sum(out_degrees) / len(out_degrees) if out_degrees else 0.0

        return {
            "total_tree_nodes": len(self.nodes),
            "hierarchical_edges": self.graph.number_of_edges(),
            "depth": max(level_counts.keys(), default=0),
            "nodes_by_level": {f"L{lvl}": level_counts.get(lvl, 0) for lvl in range(5)},
            "avg_branching_factor": round(avg_branching, 3),
            "total_leaves": len(self.pages_by_id),
            "core_leaves": sum(1 for p in self.pages_by_id.values() if not p.is_auxiliary),
            "auxiliary_leaves": sum(1 for p in self.pages_by_id.values() if p.is_auxiliary),
            "is_valid_tree": nx.is_tree(self.graph.to_undirected()) and nx.is_directed_acyclic_graph(self.graph),
        }
