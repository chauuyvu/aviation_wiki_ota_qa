"""
Formal Pydantic v2 data schemas for the Aviation Semantic Knowledge Framework.

Maps directly to the four research contributions:
  - C1: Aviation Semantic Tree Model (TreeMetadata, SemanticTreeNode, TemporalWindow)
  - C2: Wiki-Style Semantic Knowledge Representation (WikiPolicyPage, InfoboxAttributes, SemanticLink)
  - C3: Semantic-Aware Hybrid RAG (ExtractedQueryEntities, RetrievedNode, RAGResponse)
  - C4: Multi-Tier Experimental Evaluation (BenchmarkQuery, NLUMetrics, RetrievalMetrics, EndToEndQAMetrics)
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


# ==============================================================================
# CANONICAL DOMAIN TAXONOMY ENUMS (C1)
# ==============================================================================
class AirlineCode(str, Enum):
    VIETNAM_AIRLINES = "vietnam_airlines"
    VIETJET_AIR = "vietjet_air"
    SUN_PHUQUOC_AIRWAYS = "sun_phuquoc_airways"
    BAMBOO_AIRWAYS = "bamboo_airways"
    VIETRAVEL_AIRLINES = "vietravel_airlines"
    CAAV_GENERAL = "caav_general"


class ServiceDomain(str, Enum):
    CARRY_ON_BAGGAGE = "carry_on_baggage"
    CHECKED_BAGGAGE = "checked_baggage"
    TICKET_REFUND = "ticket_refund"
    TICKET_CHANGE = "ticket_change"
    CHECKIN_POLICY = "checkin_policy"
    SPECIAL_RULES = "special_rules"


class FareClass(str, Enum):
    # Vietjet Air real fare tiers
    ECO = "eco"
    DELUXE = "deluxe"
    SKYBOSS = "skyboss"
    SKYBOSS_BUSINESS = "skyboss_business"
    # Sun PhuQuoc Airways real fare tiers
    ECONOMY_LITE = "economy_lite"
    ECONOMY_CLASSIC = "economy_classic"
    ECONOMY_FLEX = "economy_flex"
    ECONOMY_PLUS = "economy_plus"
    PREMIUM_ECONOMY_FLEX = "premium_economy_flex"
    PREMIUM_ECONOMY_PLUS = "premium_economy_plus"
    BUSINESS_PRIME = "business_prime"
    BUSINESS_ELITE = "business_elite"
    # Generic / legacy / shared across fare tiers
    ECONOMY_SAVER = "economy_saver"
    BUSINESS = "business"
    GENERAL = "general"


class RouteScope(str, Enum):
    DOMESTIC = "domestic"
    INTERNATIONAL = "international"
    ALL = "all"


class PolicyStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"


class RelationType(str, Enum):
    """Typed Wiki cross-links inducing the Lightweight Knowledge Graph (C2/C3)."""

    REQUIRES = "requires"
    RELATED_FEE = "related_fee"
    HAS_EXCEPTION = "has_exception"
    SUPERSEDES = "supersedes"
    GOVERNED_BY = "governed_by"
    SEE_ALSO = "see_also"


class QueryIntent(str, Enum):
    SINGLE_POLICY = "single_policy"
    MULTI_CONDITION = "multi_condition"
    COMPARATIVE = "comparative"
    TEMPORAL_DIFF = "temporal_diff"
    EXCEPTION_OR_FEE = "exception_or_fee"


class QueryTier(str, Enum):
    TIER_1_SINGLE = "Tier 1 (Single-Condition)"
    TIER_2_COLLOQUIAL = "Tier 2 (Multi-Condition & Colloquial)"
    TIER_3_TEMPORAL_CROSS = "Tier 3 (Temporal & Cross-Airline Traps)"
    TIER_4_MULTIHOP_KG = "Tier 4 (Multi-Hop KG Exceptions & Fees)"


# ==============================================================================
# C1: AVIATION SEMANTIC TREE MODEL
# ==============================================================================
class TemporalWindow(BaseModel):
    """Policy effective validity window [valid_from, valid_to] (None = open-ended)."""

    valid_from: Optional[date] = None
    valid_to: Optional[date] = None

    @model_validator(mode="after")
    def _validate_order(self) -> "TemporalWindow":
        if self.valid_from is not None and self.valid_to is not None and self.valid_from > self.valid_to:
            raise ValueError(
                f"valid_from ({self.valid_from}) must be <= valid_to ({self.valid_to})"
            )
        return self

    def contains_year(self, year: int) -> bool:
        lo_ok = self.valid_from is None or self.valid_from.year <= year
        hi_ok = self.valid_to is None or year <= self.valid_to.year
        return lo_ok and hi_ok

    def contains_date(self, ref_date: date) -> bool:
        lo_ok = self.valid_from is None or self.valid_from <= ref_date
        hi_ok = self.valid_to is None or ref_date <= self.valid_to
        return lo_ok and hi_ok

    def format_period(self) -> str:
        if self.valid_from and self.valid_to:
            return f"{self.valid_from.isoformat()}..{self.valid_to.isoformat()}"
        if self.valid_from:
            return f"từ {self.valid_from.isoformat()}"
        if self.valid_to:
            return f"đến {self.valid_to.isoformat()}"
        return "hiện hành"


class TreeMetadata(BaseModel):
    """Metadata tuple M(v) attached to every leaf / policy node in T = (V, E_hier, M)."""

    airline: AirlineCode
    service: ServiceDomain
    fare_class: FareClass = FareClass.GENERAL
    route_scope: str = "all"
    temporal: TemporalWindow = Field(default_factory=TemporalWindow)
    status: PolicyStatus = PolicyStatus.ACTIVE

    @property
    def route_group(self) -> RouteScope:
        rs = self.route_scope.lower()
        if rs.startswith("domestic"):
            return RouteScope.DOMESTIC
        if rs.startswith("international"):
            return RouteScope.INTERNATIONAL
        return RouteScope.ALL


class SemanticTreeNode(BaseModel):
    """A node in the 5-level Aviation Semantic Tree."""

    node_id: str
    parent_id: Optional[str] = None
    level: int = Field(ge=0, le=4)
    label: str
    tree_path: str
    is_leaf: bool = False
    wiki_page_id: Optional[str] = None


# ==============================================================================
# C2: WIKI-STYLE SEMANTIC KNOWLEDGE REPRESENTATION
# ==============================================================================
class InfoboxAttributes(BaseModel):
    """Structured key-value policy facts for exact grounding and numeric verification."""

    weight_limit_kg: Optional[float] = None
    accessory_weight_kg: Optional[float] = None
    pieces: Optional[int] = None
    dimensions_cm: Optional[str] = None
    fee_vnd: Optional[int] = None
    refundable: Optional[bool] = None
    changeable: Optional[bool] = None
    deadline_before_departure_min: Optional[int] = None
    change_deadline_hours: Optional[int] = None
    credit_shell_days: Optional[int] = None
    extra: dict[str, Any] = Field(default_factory=dict)

    def to_compact_dict(self) -> dict[str, Any]:
        base = self.model_dump(exclude={"extra"}, exclude_none=True)
        if self.extra:
            base.update(self.extra)
        return base


class SemanticLink(BaseModel):
    """Directed, typed Wiki cross-link (v, r, u) in E_rel."""

    relation: RelationType
    target_id: str
    description: str = ""


class WikiPolicyPage(BaseModel):
    """
    Structured Wiki Page W(v) = <id, title, categories, infobox, synonyms, links, body>.
    Serves as the single source of truth for both Semantic Tree leaves and KG auxiliary concepts.
    """

    page_id: str
    title: str
    is_auxiliary: bool = False
    categories: list[str] = Field(default_factory=list)
    metadata: TreeMetadata
    tree_path: str
    infobox: InfoboxAttributes = Field(default_factory=InfoboxAttributes)
    synonyms: list[str] = Field(default_factory=list)
    semantic_links: list[SemanticLink] = Field(default_factory=list)
    summary: str
    body: str
    source_ref: str = "Official Carrier Policy Schedule"
    captured_date: Optional[str] = None

    def to_flat_text(self) -> str:
        """Plain document representation used by flat RAG baselines (B2, B3, B4)."""
        return f"{self.title}. {self.body} (Hiệu lực: {self.metadata.temporal.format_period()})."

    def to_contextual_text(self) -> str:
        """
        Contextualized node text c_v = Serialize(title, summary, body, Infobox, Path)
        leading with clean natural language for dense encoders while preserving
        structured Infobox attributes and taxonomic scope.
        """
        infobox_str = ", ".join(
            f"{k}: {v}" for k, v in self.infobox.to_compact_dict().items()
        )
        parts = [
            f"{self.title}.",
            self.summary,
            self.body,
            f"Hiệu lực: {self.metadata.temporal.format_period()} ({self.metadata.status.value}).",
            f"Phân loại: {self.tree_path}.",
        ]
        if infobox_str:
            parts.append(f"Thông số: {infobox_str}.")
        return " ".join(p for p in parts if p)

    def to_prompt_block(self, relation_note: Optional[str] = None) -> str:
        """Structured grounding block injected into the LLM context window."""
        header = f"[{self.page_id}] {self.title}"
        if relation_note:
            header += f" (Liên kết KG: {relation_note})"
        infobox_str = ", ".join(
            f"{k}={v}" for k, v in self.infobox.to_compact_dict().items()
        )
        lines = [
            header,
            f"- Đường dẫn cây: {self.tree_path} | Tuyến: {self.metadata.route_scope}",
            f"- Hiệu lực: {self.metadata.temporal.format_period()} ({self.metadata.status.value})",
        ]
        if infobox_str:
            lines.append(f"- Thông số chuẩn (Infobox): {infobox_str}")
        lines.append(f"- Quy định chi tiết: {self.body}")
        lines.append(f"- Nguồn: {self.source_ref}")
        return "\n".join(lines)


# ==============================================================================
# C3: SEMANTIC-AWARE HYBRID RAG PIPELINE SCHEMAS
# ==============================================================================
class ExtractedQueryEntities(BaseModel):
    """Structured output E(q) of the Hybrid NLU module."""

    target_airlines: list[AirlineCode] = Field(default_factory=list)
    mentioned_other_airlines: list[AirlineCode] = Field(default_factory=list)
    services: list[ServiceDomain] = Field(default_factory=list)
    fare_classes: list[FareClass] = Field(default_factory=list)
    route_scope: Optional[RouteScope] = None
    ref_year: int = 2026
    intent: QueryIntent = QueryIntent.SINGLE_POLICY
    needs_kg_expansion: bool = False
    normalized_query: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class RetrievedNode(BaseModel):
    """A single retrieved WikiPolicyPage with provenance and hybrid scores."""

    page_id: str
    score: float
    dense_score: float = 0.0
    bm25_score: float = 0.0
    source: Literal["tree_hybrid", "kg_1hop", "flat_bm25", "flat_dense", "flat_hybrid", "wiki_flat"]
    via_relation: Optional[RelationType] = None
    from_page_id: Optional[str] = None


class RAGResponse(BaseModel):
    """End-to-end output of a retrieval/QA pipeline run."""

    query_id: str
    system_name: str
    extracted_entities: Optional[ExtractedQueryEntities] = None
    pruned_candidate_count: int = 0
    fallback_level: int = 0
    retrieved_nodes: list[RetrievedNode] = Field(default_factory=list)
    answer: str = ""
    cited_ids: list[str] = Field(default_factory=list)
    abstained: bool = False
    retrieval_latency_ms: float = 0.0
    generation_latency_ms: float = 0.0
    total_latency_ms: float = 0.0


# ==============================================================================
# C4: MULTI-TIER EXPERIMENTAL EVALUATION SCHEMAS
# ==============================================================================
class BenchmarkQuery(BaseModel):
    """Independent, leakage-free evaluation query with multi-level ground truth."""

    qid: str
    tier: QueryTier
    query: str
    ref_year: int = 2026
    gt_primary_ids: list[str] = Field(min_length=1)
    gt_kg_ids: list[str] = Field(default_factory=list)
    gt_airlines: list[AirlineCode] = Field(min_length=1)
    gt_services: list[ServiceDomain] = Field(min_length=1)
    gt_fare_classes: list[FareClass] = Field(default_factory=list)
    gt_intent: QueryIntent
    gt_answer: str
    gt_key_facts: list[str] = Field(default_factory=list)
    notes: str = ""


class NLUMetrics(BaseModel):
    airline_f1: float
    service_f1: float
    fare_f1: float
    temporal_accuracy: float
    intent_accuracy: float


class RetrievalMetrics(BaseModel):
    precision_at_1: float
    recall_at_3: float
    recall_at_5: float
    mrr: float
    ndcg_at_5: float
    cross_airline_error_pct: float
    temporal_error_pct: float
    multihop_coverage_pct: float
    avg_retrieval_latency_ms: float


class EndToEndQAMetrics(BaseModel):
    context_precision: float
    context_recall: float
    faithfulness: float
    answer_relevancy: float
    key_fact_accuracy_pct: float
    hallucination_rate_pct: float
    avg_total_latency_s: float


class SystemEvalSummary(BaseModel):
    system_name: str
    num_queries: int
    nlu: Optional[NLUMetrics] = None
    retrieval: Optional[RetrievalMetrics] = None
    qa: Optional[EndToEndQAMetrics] = None
