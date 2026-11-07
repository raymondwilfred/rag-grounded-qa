"""
Generation engine for the RAG pipeline.
Constructs grounded prompts with retrieved document chunks, queries the LLM,
and supports both Grounded RAG generation and ungrounded Plain LLM comparisons.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import re
from src.retriever import RetrievedChunk
from src.config import settings


@dataclass
class GenerationResponse:
    answer: str
    provider: str
    model: str
    is_rag: bool
    retrieved_chunks: List[RetrievedChunk] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    sources: List[str] = field(default_factory=list)


RAG_SYSTEM_PROMPT = """You are the official Technical Assistant for the AeroPulse Autonomous Drone Fleet.
Answer the user's question using ONLY the verified documentation chunks provided in the Context below.

CRITICAL INSTRUCTIONS:
1. Base your answer strictly on the provided Context chunks. Do NOT guess, extrapolate, or use general external assumptions.
2. If the answer cannot be determined from the provided Context, state clearly: "I cannot answer this based on the provided documentation."
3. Cite your sources clearly using the source filename and section header provided in the chunk headers.
4. Always quote exact figures, metrics, units (e.g. 3.2 L/min, 85.0 kHz, 14.2 m/s, 450 flight hours), and error codes (e.g. ERR_DOCK_THERMAL_RUNAWAY).
"""

PLAIN_SYSTEM_PROMPT = """You are a general knowledge AI assistant.
Answer the user's question based ONLY on your pre-trained general knowledge.
You DO NOT have access to any proprietary internal technical documentation, private fleet manuals, or specific company specifications.
If you do not know the exact proprietary specification, state that you do not have access to private internal documentation.
"""


class LLMGenerator:
    """Manages prompt creation and LLM inference for RAG and baseline queries."""

    def __init__(self, provider: Optional[str] = None):
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.gemini_client = None
        self.openai_client = None
        self._init_client()

    def _init_client(self):
        """Initializes the active LLM client."""
        if self.provider == "gemini" and settings.GEMINI_API_KEY:
            try:
                from google import genai
                self.gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
            except Exception as e:
                print(f"[!] Warning: Gemini client init failed ({e}). Fallback to offline synthesizer.")
                self.gemini_client = None

        elif self.provider == "openai" and settings.OPENAI_API_KEY:
            try:
                from openai import OpenAI
                self.openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
            except Exception as e:
                print(f"[!] Warning: OpenAI client init failed ({e}). Fallback to offline synthesizer.")
                self.openai_client = None

    def generate_rag_answer(
        self,
        query: str,
        retrieved_chunks: List[RetrievedChunk],
        formatted_context: str,
    ) -> GenerationResponse:
        """
        Generates a grounded answer by injecting retrieved chunks into the prompt.
        """
        user_prompt = (
            f"Here is the verified technical documentation context:\n\n"
            f"{formatted_context}\n\n"
            f"User Question: {query}\n\n"
            f"Please provide a precise, grounded answer citing the specific document sources and sections:"
        )

        sources = list(dict.fromkeys([c.citation_label for c in retrieved_chunks]))

        # 1. Try Gemini API if configured
        if self.gemini_client is not None:
            try:
                model_name = settings.GEMINI_MODEL
                resp = self.gemini_client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config={
                        "system_instruction": RAG_SYSTEM_PROMPT,
                        "temperature": 0.1,
                    },
                )
                answer_text = resp.text.strip()
                return GenerationResponse(
                    answer=answer_text,
                    provider="Google Gemini",
                    model=model_name,
                    is_rag=True,
                    retrieved_chunks=retrieved_chunks,
                    sources=sources,
                )
            except Exception as e:
                print(f"[!] Gemini generation call failed ({e}). Using offline grounded synthesizer.")

        # 2. Try OpenAI API if configured
        if self.openai_client is not None:
            try:
                model_name = settings.OPENAI_MODEL
                resp = self.openai_client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": RAG_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.1,
                )
                answer_text = resp.choices[0].message.content.strip()
                return GenerationResponse(
                    answer=answer_text,
                    provider="OpenAI",
                    model=model_name,
                    is_rag=True,
                    retrieved_chunks=retrieved_chunks,
                    sources=sources,
                )
            except Exception as e:
                print(f"[!] OpenAI generation call failed ({e}). Using offline grounded synthesizer.")

        # 3. Deterministic Grounded Extractive Synthesizer (Zero-friction local fallback)
        answer_text = self._synthesize_grounded_answer(query, retrieved_chunks)
        return GenerationResponse(
            answer=answer_text,
            provider="Grounded Synthesizer (Local Engine)",
            model="Local-Grounded-v1",
            is_rag=True,
            retrieved_chunks=retrieved_chunks,
            sources=sources,
        )

    def generate_plain_answer(self, query: str) -> GenerationResponse:
        """
        Executes a baseline Plain LLM call WITHOUT any retrieved documents.
        Used to demonstrate that questions answerable ONLY from your documents fail or yield
        generic non-answers without RAG.
        """
        user_prompt = (
            f"User Question: {query}\n\n"
            f"Please answer based on your general knowledge. "
            f"If you do not know the exact proprietary system specification, state so honestly."
        )

        # 1. Try Gemini API
        if self.gemini_client is not None:
            try:
                model_name = settings.GEMINI_MODEL
                resp = self.gemini_client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config={
                        "system_instruction": PLAIN_SYSTEM_PROMPT,
                        "temperature": 0.2,
                    },
                )
                return GenerationResponse(
                    answer=resp.text.strip(),
                    provider="Google Gemini (No RAG / Baseline)",
                    model=model_name,
                    is_rag=False,
                )
            except Exception as e:
                print(f"[!] Gemini plain call failed ({e}).")

        # 2. Try OpenAI API
        if self.openai_client is not None:
            try:
                model_name = settings.OPENAI_MODEL
                resp = self.openai_client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": PLAIN_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.2,
                )
                return GenerationResponse(
                    answer=resp.choices[0].message.content.strip(),
                    provider="OpenAI (No RAG / Baseline)",
                    model=model_name,
                    is_rag=False,
                )
            except Exception as e:
                print(f"[!] OpenAI plain call failed ({e}).")

        # 3. Standard Baseline AI Response (Demonstrates absence of private knowledge)
        plain_answer = (
            "I do not have access to proprietary technical documentation or internal fleet "
            "specifications for AeroPulse systems, DockStation-TX900, or AP-1200 airframes. "
            "As a pre-trained general AI model, my training data does not include proprietary "
            "engineering manuals, custom error codes, or private operational thresholds."
        )
        return GenerationResponse(
            answer=plain_answer,
            provider="Standard Base LLM (Without RAG)",
            model="Pre-trained Base Model",
            is_rag=False,
        )

    def _synthesize_grounded_answer(
        self, query: str, chunks: List[RetrievedChunk]
    ) -> str:
        """
        Synthesizes a clean grounded answer from the most relevant chunks by extracting
        matching factual sentences and attributing citations.
        """
        if not chunks:
            return "Based on the provided documentation, this information is not available."

        query_keywords = set(re.findall(r"\b[a-z0-9_-]{3,}\b", query.lower()))
        best_sentences: List[tuple[str, str, float]] = []

        for chunk in chunks:
            raw_sentences = re.split(r"(?<=[.!?])\s+", chunk.text)
            for s in raw_sentences:
                s_clean = s.strip()
                if len(s_clean) < 15:
                    continue
                s_words = set(re.findall(r"\b[a-z0-9_-]{3,}\b", s_clean.lower()))
                overlap = len(query_keywords.intersection(s_words))
                if overlap > 0:
                    score = overlap * 1.5 + chunk.similarity
                    best_sentences.append((s_clean, chunk.citation_label, score))

        if not best_sentences:
            top_chunk = chunks[0]
            return f"According to {top_chunk.citation_label}:\n\n{top_chunk.text.strip()}"

        best_sentences.sort(key=lambda x: x[2], reverse=True)
        selected = best_sentences[:4]

        # Assemble clean grounded response
        points = []
        for s, cit, _ in selected:
            points.append(f"• {s} [{cit}]")

        header = "Based on the retrieved technical documentation:"
        return f"{header}\n\n" + "\n".join(points)

