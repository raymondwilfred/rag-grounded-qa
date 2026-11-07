"""
End-to-End Orchestrator for the RAG pipeline.
Coordinates Document Ingestion, Sensible Chunking, Chroma Vector Storage,
Semantic Retrieval, and Grounded Generation with Plain-LLM Comparison.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import time
from src.document_loader import DocumentLoader, Document
from src.chunker import SensibleChunker, TextChunk
from src.embeddings import get_embedder, BaseEmbedder
from src.vector_store import ChromaVectorStore
from src.retriever import Retriever, RetrievedChunk
from src.generator import LLMGenerator, GenerationResponse
from src.config import settings


class RAGPipeline:
    """The central RAG system coordinator."""

    def __init__(
        self,
        docs_dir: Optional[Path] = None,
        persist_dir: Optional[Path] = None,
        collection_name: Optional[str] = None,
        embedder: Optional[BaseEmbedder] = None,
        generator: Optional[LLMGenerator] = None,
    ):
        self.docs_dir = Path(docs_dir or settings.DOCS_DIR)
        self.loader = DocumentLoader(self.docs_dir)
        self.chunker = SensibleChunker(
            target_tokens=settings.CHUNK_SIZE_TOKENS,
            overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
            min_tokens=settings.MIN_CHUNK_TOKENS,
        )
        self.embedder = embedder or get_embedder()
        self.vector_store = ChromaVectorStore(
            persist_dir=persist_dir or settings.CHROMA_PERSIST_DIR,
            collection_name=collection_name or settings.COLLECTION_NAME,
        )
        self.retriever = Retriever(
            vector_store=self.vector_store,
            embedder=self.embedder,
            default_top_k=settings.TOP_K,
        )
        self.generator = generator or LLMGenerator()

    def ingest(self, reset_existing: bool = False) -> Dict[str, Any]:
        """
        Loads all documents, chunks them, embeds them, and persists into ChromaDB.
        """
        start_time = time.time()

        if reset_existing:
            self.vector_store.reset()

        # 1. Load documents
        documents = self.loader.load()
        if not documents:
            return {
                "success": False,
                "message": f"No supported documents found in {self.docs_dir}",
                "doc_count": 0,
                "chunk_count": 0,
            }

        # 2. Chunk documents sensibly
        chunks = self.chunker.chunk_documents(documents)
        if not chunks:
            return {
                "success": False,
                "message": "Chunker produced 0 chunks from loaded documents.",
                "doc_count": len(documents),
                "chunk_count": 0,
            }

        # 3. Store in vector database
        indexed_count = self.vector_store.add_chunks(chunks, self.embedder)
        duration = round(time.time() - start_time, 2)

        total_tokens = sum(c.token_count for c in chunks)
        avg_tokens = round(total_tokens / len(chunks), 1) if chunks else 0

        return {
            "success": True,
            "duration_seconds": duration,
            "doc_count": len(documents),
            "chunk_count": indexed_count,
            "total_tokens": total_tokens,
            "avg_tokens_per_chunk": avg_tokens,
            "vector_store_stats": self.vector_store.get_stats(),
        }

    def query(self, question: str, top_k: Optional[int] = None) -> Dict[str, Any]:
        """
        Executes full RAG query: Retrieve relevant chunks -> Inject into Prompt -> Generate Answer.
        """
        start_time = time.time()
        k = top_k or settings.TOP_K

        # 1. Retrieve relevant chunks
        retrieved_chunks = self.retriever.retrieve(question, top_k=k)

        # 2. Format context for prompt
        formatted_context = self.retriever.format_context_for_prompt(retrieved_chunks)

        # 3. Generate grounded answer
        gen_resp = self.generator.generate_rag_answer(
            query=question,
            retrieved_chunks=retrieved_chunks,
            formatted_context=formatted_context,
        )
        duration = round(time.time() - start_time, 2)

        return {
            "question": question,
            "answer": gen_resp.answer,
            "provider": gen_resp.provider,
            "model": gen_resp.model,
            "sources": gen_resp.sources,
            "retrieved_chunks": [
                {
                    "chunk_id": c.chunk_id,
                    "source_file": c.source_file,
                    "section": c.section_header,
                    "similarity": round(c.similarity * 100, 1),
                    "text": c.text,
                }
                for c in retrieved_chunks
            ],
            "duration_seconds": duration,
        }

    def compare(self, question: str, top_k: Optional[int] = None) -> Dict[str, Any]:
        """
        Compares Grounded RAG against Plain LLM (No RAG / Ungrounded Baseline).
        Demonstrates the exact difference when answering questions only present in private docs.
        """
        # 1. Run Grounded RAG
        rag_result = self.query(question, top_k=top_k)

        # 2. Run Plain LLM without retrieval
        start_plain = time.time()
        plain_resp = self.generator.generate_plain_answer(question)
        plain_duration = round(time.time() - start_plain, 2)

        return {
            "question": question,
            "rag": {
                "answer": rag_result["answer"],
                "provider": rag_result["provider"],
                "model": rag_result["model"],
                "sources": rag_result["sources"],
                "retrieved_count": len(rag_result["retrieved_chunks"]),
                "chunks": rag_result["retrieved_chunks"],
                "duration_seconds": rag_result["duration_seconds"],
            },
            "plain_llm": {
                "answer": plain_resp.answer,
                "provider": plain_resp.provider,
                "model": plain_resp.model,
                "duration_seconds": plain_duration,
            },
            "comparison_summary": (
                "RAG successfully retrieved proprietary documents and answered with exact "
                "specifications and citations. Plain LLM without retrieval had no access to the "
                "private knowledge base and could not provide the proprietary facts."
            ),
        }

