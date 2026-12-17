"""
Stage B3 (Part 1): Bounded 1-Hop Lightweight Knowledge Graph Expander (Equation 3).

Expands top-k retrieved policy leaves along typed Wiki cross-links (v, r, u) in E_rel:
  V_exp = { u in V | exists v in V_top-k, (v, r, u) in E_rel,
                     Sim(e_q, e_u) >= tau_kg, t_start(u) <= t_ref <= t_end(u) }
Keeping at most max_expansions (default m = 2) highest-scoring neighbors so
multi-hop exceptions and fees are surfaced without diluting precision on Tier 1 queries.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

import numpy as np

from src.embeddings import HybridVectorStore
from src.schema import (
    AirlineCode,
    ExtractedQueryEntities,
    PolicyStatus,
    QueryIntent,
    RelationType,
    RetrievedNode,
)
from src.wiki_store import AviationWikiStore


class BoundedKGExpander:
    """Equation (3) bounded 1-hop KG neighbor expander with temporal & similarity gating."""

    def __init__(
        self,
        store: AviationWikiStore,
        wiki_index: HybridVectorStore,
        tau_kg: float = 0.87,
        max_expansions: int = 2,
    ) -> None:
        self.store = store
        self.wiki_index = wiki_index
        self.tau_kg = tau_kg
        self.max_expansions = max_expansions

    def expand(
        self,
        query_vec: np.ndarray,
        primary_nodes: list[RetrievedNode],
        entities: ExtractedQueryEntities,
        ref_date: Optional[date] = None,
        tau_kg: Optional[float] = None,
        max_expansions: Optional[int] = None,
    ) -> list[RetrievedNode]:
        """
        Traverse 1-hop outgoing typed KG edges from primary_nodes and return up to
        max_expansions temporally valid neighbors exceeding similarity threshold tau_kg.
        """
        if not primary_nodes:
            return []

        threshold = self.tau_kg if tau_kg is None else tau_kg
        limit = self.max_expansions if max_expansions is None else max_expansions
        if limit <= 0:
            return []

        # If the query explicitly asks about an exception/fee or temporal diff, slightly relax threshold
        effective_tau = threshold - 0.025 if (entities.needs_kg_expansion or entities.intent == QueryIntent.TEMPORAL_DIFF) else threshold

        include_superseded = entities.intent == QueryIntent.TEMPORAL_DIFF
        allowed_airlines = (
            set(entities.target_airlines) | {AirlineCode.CAAV_GENERAL}
            if entities.target_airlines
            else None
        )
        primary_ids = {n.page_id for n in primary_nodes}
        best_by_target: dict[str, RetrievedNode] = {}

        for p_node in primary_nodes:
            neighbors = self.store.get_1hop_neighbors(
                page_id=p_node.page_id,
                ref_year=entities.ref_year,
                exclude_superseded=not include_superseded,
            )
            for nbr_page, rel, _desc in neighbors:
                tid = nbr_page.page_id
                if tid in primary_ids:
                    continue
                # Carrier-scope consistency: never leak a competitor carrier via shared CAAV hubs
                if allowed_airlines is not None and nbr_page.metadata.airline not in allowed_airlines:
                    continue
                if not include_superseded and nbr_page.metadata.status == PolicyStatus.SUPERSEDED:
                    continue
                if ref_date is not None and not include_superseded and not nbr_page.metadata.temporal.contains_date(ref_date):
                    continue

                # Cosine similarity between query embedding e_q and neighbor embedding e_u
                u_vec = self.wiki_index.get_embedding(tid)
                sim = float(np.clip(np.dot(query_vec, u_vec), 0.0, 1.0))

                # Allow SUPERSEDES neighbor automatically when user explicitly asks for temporal comparison
                qualifies = sim >= effective_tau or (
                    include_superseded and rel == RelationType.SUPERSEDES
                )
                if not qualifies:
                    continue

                cand = RetrievedNode(
                    page_id=tid,
                    score=round(sim, 6),
                    dense_score=round(sim, 6),
                    bm25_score=0.0,
                    source="kg_1hop",
                    via_relation=rel,
                    from_page_id=p_node.page_id,
                )
                prev = best_by_target.get(tid)
                if prev is None or cand.score > prev.score:
                    best_by_target[tid] = cand

        ranked = sorted(best_by_target.values(), key=lambda x: x.score, reverse=True)
        return ranked[:limit]
