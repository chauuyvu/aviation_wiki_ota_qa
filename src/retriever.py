"""
Stage B3 (Part 2): Six-Architecture Retrieval Suite (Fair Baselines + Ablations + Proposed).

All retrieval architectures share the EXACT SAME multilingual dense encoder
(intfloat/multilingual-e5-small) and BM25Okapi engine for unbiased Paper 2 comparisons:
  - B2: BM25 Flat RAG                (flat text, BM25 only)
  - B3: Dense Flat RAG               (flat text, multilingual dense only)
  - B4: Hybrid Flat RAG              (flat text, alpha*Dense + (1-alpha)*BM25)
  - A1: Wiki-Enriched Flat RAG (C2)  (contextual Wiki text + Infobox + Synonyms, no Tree/KG)
  - A2: Semantic Tree + Wiki (C1+C2) (Hybrid NLU + Tree Pruning Eq.1 + Constrained Hybrid Eq.2)
  - P : Proposed Semantic-Aware RAG  (Full C1+C2+C3: Tree + Wiki + Hybrid + 1-Hop KG Eq.3)
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date
from typing import Optional

import numpy as np

from src.embeddings import DEFAULT_EMBEDDING_MODEL, DenseEmbedder, HybridVectorStore
from src.kg_expander import BoundedKGExpander
from src.nlu import DEFAULT_REFERENCE_DATE, HybridNLU
from src.schema import (
    ExtractedQueryEntities,
    PolicyStatus,
    QueryIntent,
    RetrievedNode,
    RouteScope,
)
from src.wiki_store import AviationWikiStore


@dataclass
class RetrievalOutput:
    """Structured output returned by any of the 6 retrieval architectures."""

    system_name: str
    nodes: list[RetrievedNode]
    entities: Optional[ExtractedQueryEntities] = None
    pruned_candidate_count: int = 0
    fallback_level: int = 0
    latency_ms: float = 0.0


class AviationRetrievalSuite:
    """Unified fair benchmark runner for all 6 retrieval architectures (B2-B4, A1-A2, Proposed)."""

    SYSTEM_B2_BM25_FLAT = "BM25 Flat RAG (B2)"
    SYSTEM_B3_DENSE_FLAT = "Dense Flat RAG (B3)"
    SYSTEM_B4_HYBRID_FLAT = "Hybrid Flat RAG (B4)"
    SYSTEM_A1_WIKI_FLAT = "Wiki-Enriched Flat RAG (C2)"
    SYSTEM_A2_TREE_WIKI = "Semantic Tree + Wiki RAG (C1+C2)"
    SYSTEM_PROPOSED = "Proposed Semantic-Aware RAG (C1+C2+C3)"

    ALL_SYSTEMS = [
        SYSTEM_B2_BM25_FLAT,
        SYSTEM_B3_DENSE_FLAT,
        SYSTEM_B4_HYBRID_FLAT,
        SYSTEM_A1_WIKI_FLAT,
        SYSTEM_A2_TREE_WIKI,
        SYSTEM_PROPOSED,
    ]

    def __init__(
        self,
        store: AviationWikiStore,
        embedder: Optional[DenseEmbedder] = None,
        alpha: float = 0.80,
        tau_kg: float = 0.87,
        max_kg_expansions: int = 2,
        default_ref_date: date = DEFAULT_REFERENCE_DATE,
        use_cache: bool = True,
    ) -> None:
        self.store = store
        self.embedder = embedder or DenseEmbedder(model_name=DEFAULT_EMBEDDING_MODEL)
        self.alpha = alpha
        self.tau_kg = tau_kg
        self.max_kg_expansions = max_kg_expansions
        self.default_ref_date = default_ref_date

        self.page_ids = [p.page_id for p in store.pages]
        self.flat_index = HybridVectorStore(
            doc_ids=self.page_ids,
            texts=[p.to_flat_text() for p in store.pages],
            embedder=self.embedder,
            use_cache=use_cache,
        )
        self.wiki_index = HybridVectorStore(
            doc_ids=self.page_ids,
            texts=[p.to_contextual_text() for p in store.pages],
            embedder=self.embedder,
            use_cache=use_cache,
        )
        self.nlu = HybridNLU(store=store, default_ref_date=default_ref_date)
        self.kg_expander = BoundedKGExpander(
            store=store,
            wiki_index=self.wiki_index,
            tau_kg=tau_kg,
            max_expansions=max_kg_expansions,
        )

    # ------------------------------------------------------------------
    # Flat Baselines (B2, B3, B4) and Wiki-only Ablation (A1)
    # ------------------------------------------------------------------
    def _retrieve_unpruned(
        self,
        query: str,
        index: HybridVectorStore,
        alpha: float,
        source_label: str,
        system_name: str,
        top_k: int = 5,
        query_vec: Optional[np.ndarray] = None,
    ) -> RetrievalOutput:
        t0 = time.perf_counter()
        hits = index.search(query=query, top_k=top_k, alpha=alpha, query_vec=query_vec)
        nodes = [
            RetrievedNode(
                page_id=pid,
                score=round(h_score, 6),
                dense_score=round(d_score, 6),
                bm25_score=round(b_score, 6),
                source=source_label,  # type: ignore[arg-type]
            )
            for pid, h_score, d_score, b_score in hits
        ]
        return RetrievalOutput(
            system_name=system_name,
            nodes=nodes,
            pruned_candidate_count=len(self.page_ids),
            fallback_level=0,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )

    # ------------------------------------------------------------------
    # Semantic Tree + Wiki (A2) and Full Proposed Semantic-Aware RAG (P)
    # ------------------------------------------------------------------
    def _retrieve_semantic_aware(
        self,
        query: str,
        enable_kg: bool,
        top_k: int = 5,
        alpha: Optional[float] = None,
        tau_kg: Optional[float] = None,
        max_kg_expansions: Optional[int] = None,
        query_vec: Optional[np.ndarray] = None,
    ) -> RetrievalOutput:
        t0 = time.perf_counter()
        eff_alpha = self.alpha if alpha is None else alpha
        entities, ref_date = self.nlu.extract(query)

        # Determine temporal mode: active-only unless user explicitly asks about historical/superseded rules
        is_historical_or_diff = (
            entities.intent == QueryIntent.TEMPORAL_DIFF
            or entities.ref_year < self.default_ref_date.year
            or (ref_date is not None and ref_date < self.default_ref_date)
        )
        active_only = not is_historical_or_diff

        # Equation (1): Deterministic Semantic Tree Pruning P(T, E(q), t_ref)
        # Keep services soft-boosted rather than hard-pruned when multiple services appear,
        # while strictly enforcing carrier + temporal boundaries (and fare if explicitly matched).
        pruned = self.store.tree.prune(
            airlines=entities.target_airlines,
            services=[],
            fare_classes=entities.fare_classes,
            ref_year=entities.ref_year,
            include_caav=True,
            include_auxiliary=True,
            ref_date=ref_date if entities.intent != QueryIntent.TEMPORAL_DIFF else None,
            active_only=active_only,
        )
        cand_pages = pruned.pages
        cand_indices = [self.wiki_index.id_to_idx[p.page_id] for p in cand_pages]

        # Encode query once and reuse for both Eq. (2) and Eq. (3)
        q_vec = query_vec if query_vec is not None else self.embedder.encode_query(query)

        # Equation (2): Constrained Hybrid Dense + Normalized BM25 Scoring
        idx_arr, hybrid, dense_s, bm25_s = self.wiki_index.score_candidates(
            query=query,
            candidate_indices=cand_indices,
            alpha=eff_alpha,
            query_vec=q_vec,
        )

        # Mild taxonomic priors for matched service domain, route group, and target carrier vs CAAV
        resolved_svcs = set(entities.services)
        target_airlines = set(entities.target_airlines)
        priors = np.zeros(idx_arr.size, dtype=np.float32)
        for i, p in enumerate(cand_pages):
            if resolved_svcs and p.metadata.service in resolved_svcs:
                priors[i] += 0.04
            if entities.route_scope is not None:
                rg = p.metadata.route_group
                if rg == entities.route_scope:
                    priors[i] += 0.03
                elif rg != RouteScope.ALL and entities.route_scope != RouteScope.ALL:
                    priors[i] -= 0.02
            if target_airlines and p.metadata.airline in target_airlines:
                priors[i] += 0.02
            # If comparative query with 2 carriers, guarantee balanced representation across carriers
            if entities.intent == QueryIntent.TEMPORAL_DIFF and p.metadata.status == PolicyStatus.ACTIVE:
                priors[i] += 0.01

        final_scores = hybrid + priors

        # Balanced selection for side-by-side comparative queries (2 target airlines)
        if entities.intent == QueryIntent.COMPARATIVE and len(target_airlines) >= 2 and top_k >= 2:
            selected_pos: list[int] = []
            # Pick best candidate from each target airline first
            for airline in entities.target_airlines:
                airline_pos = [i for i, p in enumerate(cand_pages) if p.metadata.airline == airline]
                if airline_pos:
                    best_i = max(airline_pos, key=lambda idx: float(final_scores[idx]))
                    if best_i not in selected_pos:
                        selected_pos.append(best_i)
            # Fill remaining slots by global score
            for i in np.argsort(final_scores)[::-1]:
                ii = int(i)
                if ii not in selected_pos:
                    selected_pos.append(ii)
                if len(selected_pos) >= top_k:
                    break
            order = selected_pos[:top_k]
        else:
            order = [int(i) for i in np.argsort(final_scores)[::-1][:top_k]]

        primary_nodes = [
            RetrievedNode(
                page_id=cand_pages[i].page_id,
                score=round(float(final_scores[i]), 6),
                dense_score=round(float(dense_s[i]), 6),
                bm25_score=round(float(bm25_s[i]), 6),
                source="tree_hybrid",
            )
            for i in order
        ]

        # Equation (3): Bounded 1-Hop Lightweight KG Expansion (Proposed only)
        if enable_kg:
            kg_nodes = self.kg_expander.expand(
                query_vec=q_vec,
                primary_nodes=primary_nodes[: min(3, len(primary_nodes))],
                entities=entities,
                ref_date=ref_date,
                tau_kg=tau_kg,
                max_expansions=max_kg_expansions,
            )
            all_nodes = primary_nodes + kg_nodes
            sys_name = self.SYSTEM_PROPOSED
        else:
            all_nodes = primary_nodes
            sys_name = self.SYSTEM_A2_TREE_WIKI

        return RetrievalOutput(
            system_name=sys_name,
            nodes=all_nodes,
            entities=entities,
            pruned_candidate_count=len(cand_pages),
            fallback_level=pruned.fallback_level,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )

    # ------------------------------------------------------------------
    # Public unified dispatch
    # ------------------------------------------------------------------
    def retrieve(
        self,
        query: str,
        system_name: str = SYSTEM_PROPOSED,
        top_k: int = 5,
        alpha: Optional[float] = None,
        tau_kg: Optional[float] = None,
        max_kg_expansions: Optional[int] = None,
        query_vec: Optional[np.ndarray] = None,
    ) -> RetrievalOutput:
        eff_alpha = self.alpha if alpha is None else alpha
        if system_name == self.SYSTEM_B2_BM25_FLAT:
            return self._retrieve_unpruned(
                query, self.flat_index, alpha=0.0, source_label="flat_bm25", system_name=system_name, top_k=top_k
            )
        if system_name == self.SYSTEM_B3_DENSE_FLAT:
            return self._retrieve_unpruned(
                query, self.flat_index, alpha=1.0, source_label="flat_dense", system_name=system_name, top_k=top_k, query_vec=query_vec
            )
        if system_name == self.SYSTEM_B4_HYBRID_FLAT:
            return self._retrieve_unpruned(
                query, self.flat_index, alpha=eff_alpha, source_label="flat_hybrid", system_name=system_name, top_k=top_k, query_vec=query_vec
            )
        if system_name == self.SYSTEM_A1_WIKI_FLAT:
            return self._retrieve_unpruned(
                query, self.wiki_index, alpha=eff_alpha, source_label="wiki_flat", system_name=system_name, top_k=top_k, query_vec=query_vec
            )
        if system_name == self.SYSTEM_A2_TREE_WIKI:
            return self._retrieve_semantic_aware(
                query, enable_kg=False, top_k=top_k, alpha=eff_alpha, query_vec=query_vec
            )
        if system_name == self.SYSTEM_PROPOSED:
            return self._retrieve_semantic_aware(
                query,
                enable_kg=True,
                top_k=top_k,
                alpha=eff_alpha,
                tau_kg=tau_kg,
                max_kg_expansions=max_kg_expansions,
                query_vec=query_vec,
            )
        raise ValueError(f"Unknown retrieval system: {system_name}")
