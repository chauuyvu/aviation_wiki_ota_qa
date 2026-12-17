"""
Stage B4 (Part 1): Grounded LLM Generator with Structured Citations & Abstention.

Supports three pluggable LLM backends configured via .env (no hardcoded keys):
  1. Gemini API         (GEMINI_API_KEY + GEMINI_MODEL, default 'gemini-2.5-flash')
  2. OpenAI / Ollama    (OPENAI_API_KEY / OLLAMA_BASE_URL + LLM_MODEL, e.g. 'qwen2.5:7b')
  3. Grounded Extractive Fallback (deterministic offline synthesizer using exact
     Wiki Infoboxes + summaries + [page_id] citations when no LLM API is active).
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from src.schema import RetrievedNode, WikiPolicyPage
from src.wiki_store import AviationWikiStore

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)

GROUNDED_SYSTEM_PROMPT = """Bạn là trợ lý tư vấn chính sách hàng không của hệ thống Đại lý Du lịch Trực tuyến (OTA).
QUY TẮC BẮT BUỘC:
1. CHỈ sử dụng thông tin có trong phần NGỮ CẢNH ĐƯỢC TRUY XUẤT bên dưới. Tuyệt đối KHÔNG suy diễn hay bịa thêm số liệu ngoài ngữ cảnh.
2. Mọi khẳng định về số kg, kích thước, mức phí (VNĐ/USD), thời hạn (phút/giờ/ngày) phải đối chiếu chính xác với Thông số chuẩn (Infobox) và Quy định chi tiết.
3. Gắn trích dẫn mã nguồn dạng [PAGE_ID] ngay sau mỗi thông tin quan trọng và nêu rõ hãng bay, hạng vé, tuyến áp dụng và thời gian hiệu lực (nếu có).
4. Nếu ngữ cảnh không chứa đủ căn cứ để trả lời câu hỏi, hãy trả lời rõ ràng: "Không đủ căn cứ trong kho tri thức hiện hành để trả lời chính xác câu hỏi này." (Abstention).
5. Trả lời bằng tiếng Việt súc tích, rõ ràng, chuyên nghiệp."""

ZERO_SHOT_SYSTEM_PROMPT = """Bạn là trợ lý tư vấn hàng không cho hệ thống Đại lý Du lịch Trực tuyến (OTA).
Hãy trả lời câu hỏi của hành khách về chính sách của Vietjet Air hoặc Sun PhuQuoc Airways bằng tiếng Việt rõ ràng, súc tích."""

_CITATION_RE = re.compile(r"\[([A-Z]{2,5}_[A-Z0-9_]+)\]")


class LLMClient:
    """Unified interface for Gemini API, OpenAI/Ollama HTTP API, and Offline Grounded Fallback."""

    def __init__(
        self,
        backend: str = "auto",
        model: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> None:
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "").strip()

        if backend == "auto":
            if self.gemini_api_key:
                self.backend = "gemini"
            elif self.ollama_base_url:
                self.backend = "ollama"
            elif self.openai_api_key:
                self.backend = "openai"
            else:
                self.backend = "extractive_fallback"
        else:
            self.backend = backend

        if model:
            self.model = model
        elif self.backend == "gemini":
            self.model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        elif self.backend == "ollama":
            self.model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        elif self.backend == "openai":
            self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        else:
            self.model = "extractive-grounded-v1"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if self.backend == "gemini":
            return self._call_gemini(system_prompt, user_prompt)
        if self.backend in {"ollama", "openai"}:
            return self._call_openai_compat(system_prompt, user_prompt)
        raise RuntimeError(
            "LLMClient is in 'extractive_fallback' mode; use GroundedGenerator.generate_answer() directly."
        )

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.gemini_api_key}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_tokens,
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        candidates = data.get("candidates", [])
        if not candidates:
            return "Không nhận được phản hồi từ mô hình ngôn ngữ."
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts).strip()

    def _call_openai_compat(self, system_prompt: str, user_prompt: str) -> str:
        base_url = (
            self.ollama_base_url.rstrip("/")
            if self.backend == "ollama"
            else os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        )
        url = f"{base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.backend == "openai" and self.openai_api_key:
            headers["Authorization"] = f"Bearer {self.openai_api_key}"
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()


class GroundedGenerator:
    """Formats structured Wiki/KG context, enforces abstention, and extracts [page_id] citations."""

    def __init__(
        self,
        store: AviationWikiStore,
        llm_client: Optional[LLMClient] = None,
        abstention_score_threshold: float = 0.25,
    ) -> None:
        self.store = store
        self.llm = llm_client or LLMClient(backend="auto")
        self.abstention_score_threshold = abstention_score_threshold

    def build_context_blocks(self, retrieved_nodes: list[RetrievedNode]) -> str:
        blocks: list[str] = []
        for node in retrieved_nodes:
            page: Optional[WikiPolicyPage] = self.store.pages_by_id.get(node.page_id)
            if page is None:
                continue
            rel_note = (
                f"{node.via_relation.value} từ {node.from_page_id}"
                if node.source == "kg_1hop" and node.via_relation
                else None
            )
            blocks.append(page.to_prompt_block(relation_note=rel_note))
        return "\n\n".join(blocks)

    def _extractive_grounded_answer(
        self, query: str, retrieved_nodes: list[RetrievedNode]
    ) -> tuple[str, list[str], bool]:
        if not retrieved_nodes or retrieved_nodes[0].score < self.abstention_score_threshold:
            return (
                "Không đủ căn cứ trong kho tri thức hiện hành để trả lời chính xác câu hỏi này.",
                [],
                True,
            )

        primary = [n for n in retrieved_nodes if n.source != "kg_1hop"][:2]
        kg_extra = [n for n in retrieved_nodes if n.source == "kg_1hop"][:2]

        lines: list[str] = []
        cited: list[str] = []

        for n in primary:
            p = self.store.pages_by_id.get(n.page_id)
            if p is None:
                continue
            cited.append(p.page_id)
            period = p.metadata.temporal.format_period()
            lines.append(f"- **{p.title}** (Hiệu lực: {period}): {p.summary} [{p.page_id}]")

        if kg_extra:
            lines.append("\n**Quy định liên đới / ngoại lệ liên quan (1-hop KG):**")
            for n in kg_extra:
                p = self.store.pages_by_id.get(n.page_id)
                if p is None:
                    continue
                cited.append(p.page_id)
                rel = n.via_relation.value if n.via_relation else "related"
                lines.append(f"- ({rel}) **{p.title}**: {p.summary} [{p.page_id}]")

        return "\n".join(lines), cited, False

    def generate_answer(
        self,
        query: str,
        retrieved_nodes: list[RetrievedNode],
        zero_shot: bool = False,
    ) -> tuple[str, list[str], bool, float]:
        """Return (answer_text, cited_page_ids, abstained, generation_latency_ms)."""
        t0 = time.perf_counter()

        if zero_shot:
            if self.llm.backend == "extractive_fallback":
                return (
                    "[Zero-Shot LLM chưa được kích hoạt — cần cấu hình GEMINI_API_KEY hoặc OLLAMA_BASE_URL trong .env]",
                    [],
                    True,
                    (time.perf_counter() - t0) * 1000.0,
                )
            ans = self.llm.generate(ZERO_SHOT_SYSTEM_PROMPT, query)
            return ans, [], False, (time.perf_counter() - t0) * 1000.0

        # Strict abstention guard when no evidence meets minimum relevance
        if not retrieved_nodes or retrieved_nodes[0].score < self.abstention_score_threshold:
            return (
                "Không đủ căn cứ trong kho tri thức hiện hành để trả lời chính xác câu hỏi này.",
                [],
                True,
                (time.perf_counter() - t0) * 1000.0,
            )

        if self.llm.backend == "extractive_fallback":
            ans, cited, abstained = self._extractive_grounded_answer(query, retrieved_nodes)
            return ans, cited, abstained, (time.perf_counter() - t0) * 1000.0

        context_str = self.build_context_blocks(retrieved_nodes)
        user_prompt = (
            f"CÂU HỎI CỦA HÀNH KHÁCH:\n{query}\n\n"
            f"NGỮ CẢNH ĐƯỢC TRUY XUẤT:\n{context_str}\n\n"
            f"Hãy trả lời ngắn gọn, chính xác, đối chiếu đúng số liệu Infobox và trích dẫn [PAGE_ID]."
        )
        ans = self.llm.generate(GROUNDED_SYSTEM_PROMPT, user_prompt)
        valid_ids = {n.page_id for n in retrieved_nodes}
        cited = [cid for cid in dict.fromkeys(_CITATION_RE.findall(ans)) if cid in valid_ids]
        abstained = "không đủ căn cứ" in ans.lower()
        return ans, cited, abstained, (time.perf_counter() - t0) * 1000.0
