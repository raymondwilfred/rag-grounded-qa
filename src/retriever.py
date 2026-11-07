"""
Retrieval engine for the RAG pipeline.
Embeds user queries, searches Chroma vector store, scores relevance,
and formats grounded context for prompt injection.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from src.vector_store import ChromaVectorStore
from src.embeddings import BaseEmbedder
from src.config import settings


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    doc_id: str
    source_file: str
    section_header: str
    chunk_index: int
    similarity: float
    distance: float
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def citation_label(self) -> str:
        return f"{self.source_file} (Section: {self.section_header})"

    def preview(self, max_chars: int = 150) -> str:
        clean = " ".join(self.text.split())
        return clean[:max_chars] + "..." if len(clean) > max_chars else clean


class Retriever:
    """Handles query vectorization and semantic search against the vector database."""

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        embedder: BaseEmbedder,
        default_top_k: int = 4,
    ):
        self.vector_store = vector_store
        self.embedder = embedder
        self.default_top_k = default_top_k

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievedChunk]:
        """
        Retrieves top_k most relevant chunks for a user query.
        Returns empty list if query is empty or no matches exceed threshold.
        """
        clean_query = query.strip()
        if not clean_query:
            return []

        k = top_k or self.default_top_k
        min_sim = threshold if threshold is not None else settings.SIMILARITY_THRESHOLD

        # 1. Embed query into dense vector space
        query_vec = self.embedder.embed_query(clean_query)

        # 2. Query nearest neighbors from vector store
        raw_results = self.vector_store.query_similar(
            query_embedding=query_vec,
            top_k=k,
            where_filter=where_filter,
        )

        # 3. Transform and filter by similarity threshold
        chunks: List[RetrievedChunk] = []
        for res in raw_results:
            sim = res.get("similarity", 0.0)
            if min_sim > 0 and sim < min_sim and chunks:
                # Keep at least top 1 result
                continue

            meta = res.get("metadata", {})
            chunk = RetrievedChunk(
                chunk_id=res["chunk_id"],
                text=res["text"],
                doc_id=meta.get("doc_id", "unknown"),
                source_file=meta.get("source_file", meta.get("source", "unknown")),
                section_header=meta.get("section_header", "General"),
                chunk_index=meta.get("chunk_index", 0),
                similarity=sim,
                distance=res.get("distance", 1.0 - sim),
                metadata=meta,
            )
            chunks.append(chunk)

        # Sort descending by similarity
        chunks.sort(key=lambda c: c.similarity, reverse=True)
        return chunks

    def format_context_for_prompt(self, retrieved_chunks: List[RetrievedChunk]) -> str:
        """
        Formats retrieved chunks into a clean, numbered context block with citation labels
        ready for injection into the LLM prompt.
        """
        if not retrieved_chunks:
            return "No relevant context found in the indexed documents."

        context_blocks: List[str] = []
        for i, chunk in enumerate(retrieved_chunks, 1):
            block = (
                f"--- [DOCUMENT CHUNK #{i}] ---\n"
                f"Source: {chunk.source_file}\n"
                f"Section: {chunk.section_header}\n"
                f"Relevance Score: {chunk.similarity * 100:.1f}%\n"
                f"Content:\n{chunk.text.strip()}\n"
            )
            context_blocks.append(block)

        return "\n".join(context_blocks)

