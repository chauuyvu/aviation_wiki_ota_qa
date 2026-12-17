"""
Stage B4 (Part 2): Unified End-to-End Semantic-Aware Hybrid RAG Pipeline (C1+C2+C3).

Provides a single high-level entry point supporting all 7 Paper 2 evaluation systems:
  - B1: Zero-Shot LLM
  - B2: BM25 Flat RAG
  - B3: Dense Flat RAG
  - B4: Hybrid Flat RAG
  - A1: Wiki-Enriched Flat RAG (C2)
  - A2: Semantic Tree + Wiki RAG (C1+C2)
  - P : Proposed Semantic-Aware RAG (C1+C2+C3)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

from src.embeddings import DEFAULT_EMBEDDING_MODEL, DenseEmbedder
from src.generator import GroundedGenerator, LLMClient
from src.nlu import DEFAULT_REFERENCE_DATE
from src.retriever import AviationRetrievalSuite
from src.schema import RAGResponse
from src.wiki_store import AviationWikiStore

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KB_PATH = ROOT / "data" / "wiki_pages" / "aviation_wiki_kb_real.json"


class SemanticAwareRAGPipeline:
    """End-to-end OTA Aviation QA pipeline combining C1, C2, and C3."""

    SYSTEM_B1_ZERO_SHOT = "Zero-Shot LLM (B1)"

    def __init__(
        self,
        kb_path: Path | str = DEFAULT_KB_PATH,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        llm_backend: str = "auto",
        llm_model: Optional[str] = None,
        alpha: float = 0.80,
        tau_kg: float = 0.87,
        max_kg_expansions: int = 2,
        default_ref_date: date = DEFAULT_REFERENCE_DATE,
    ) -> None:
        self.store = AviationWikiStore.from_json(kb_path)
        self.embedder = DenseEmbedder(model_name=embedding_model)
        self.retriever = AviationRetrievalSuite(
            store=self.store,
            embedder=self.embedder,
            alpha=alpha,
            tau_kg=tau_kg,
            max_kg_expansions=max_kg_expansions,
            default_ref_date=default_ref_date,
        )
        self.llm = LLMClient(backend=llm_backend, model=llm_model, temperature=0.0)
        self.generator = GroundedGenerator(store=self.store, llm_client=self.llm)

    def answer(
        self,
        query: str,
        query_id: str = "Q_LIVE",
        system_name: str = AviationRetrievalSuite.SYSTEM_PROPOSED,
        top_k: int = 3,
        generate: bool = True,
    ) -> RAGResponse:
        if system_name == self.SYSTEM_B1_ZERO_SHOT:
            ans, cited, abstained, gen_ms = self.generator.generate_answer(
                query=query, retrieved_nodes=[], zero_shot=True
            )
            return RAGResponse(
                query_id=query_id,
                system_name=system_name,
                retrieved_nodes=[],
                answer=ans,
                cited_ids=cited,
                abstained=abstained,
                retrieval_latency_ms=0.0,
                generation_latency_ms=round(gen_ms, 3),
                total_latency_ms=round(gen_ms, 3),
            )

        ret = self.retriever.retrieve(query=query, system_name=system_name, top_k=top_k)
        if generate:
            ans, cited, abstained, gen_ms = self.generator.generate_answer(
                query=query, retrieved_nodes=ret.nodes, zero_shot=False
            )
        else:
            ans, cited, abstained, gen_ms = "", [], False, 0.0

        return RAGResponse(
            query_id=query_id,
            system_name=system_name,
            extracted_entities=ret.entities,
            pruned_candidate_count=ret.pruned_candidate_count,
            fallback_level=ret.fallback_level,
            retrieved_nodes=ret.nodes,
            answer=ans,
            cited_ids=cited,
            abstained=abstained,
            retrieval_latency_ms=round(ret.latency_ms, 3),
            generation_latency_ms=round(gen_ms, 3),
            total_latency_ms=round(ret.latency_ms + gen_ms, 3),
        )
