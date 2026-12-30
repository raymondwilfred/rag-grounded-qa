"""
ChromaDB Vector Store integration for the RAG pipeline.
Handles persistent storage, collection initialization, indexing, and vector similarity querying.
Includes an in-memory fallback store for offline isolated environments.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import math
from src.chunker import TextChunk
from src.embeddings import BaseEmbedder
from src.config import settings


class ChromaVectorStore:
    """Manages persistent embeddings and similarity search using ChromaDB."""

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        collection_name: Optional[str] = None,
    ):
        self.persist_dir = Path(persist_dir or settings.CHROMA_PERSIST_DIR)
        self.collection_name = collection_name or settings.COLLECTION_NAME
        self._client = None
        self._collection = None
        self._init_chroma()

    def _init_chroma(self):
        """Initializes ChromaDB persistent client and collection."""
        try:
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            self._client = chromadb.PersistentClient(
                path=str(self.persist_dir),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as e:
            print(f"[!] Warning: ChromaDB native init failed ({e}). Using in-memory fallback vector store.")
            self._client = None
            self._collection = None
            self._fallback_store = InMemoryVectorStore()

    def is_native_chroma(self) -> bool:
        return self._collection is not None

    def add_chunks(self, chunks: List[TextChunk], embedder: BaseEmbedder) -> int:
        """Embeds and indexes a list of TextChunks into the vector database."""
        if not chunks:
            return 0

        texts = [chunk.text for chunk in chunks]
        embeddings = embedder.embed_documents(texts)

        ids = [chunk.chunk_id for chunk in chunks]
        metadatas = [
            {
                "doc_id": chunk.doc_id,
                "source_file": chunk.source_file,
                "chunk_index": chunk.chunk_index,
                "total_chunks": chunk.total_chunks,
                "section_header": chunk.section_header,
                "token_count": chunk.token_count,
            }
            for chunk in chunks
        ]

        if self.is_native_chroma():
            # Batch upsert into Chroma
            batch_size = 64
            for i in range(0, len(chunks), batch_size):
                end_i = i + batch_size
                self._collection.upsert(
                    ids=ids[i:end_i],
                    embeddings=embeddings[i:end_i],
                    documents=texts[i:end_i],
                    metadatas=metadatas[i:end_i],
                )
            return len(chunks)
        else:
            return self._fallback_store.add(ids, embeddings, texts, metadatas)

    def query_similar(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Queries the vector database for nearest neighbors using cosine similarity."""
        if self.is_native_chroma():
            kwargs: Dict[str, Any] = {
                "query_embeddings": [query_embedding],
                "n_results": min(top_k, max(1, self._collection.count())),
            }
            if where_filter:
                kwargs["where"] = where_filter

            try:
                results = self._collection.query(**kwargs)
            except Exception as e:
                print(f"[!] Chroma query failed: {e}")
                return []

            matched: List[Dict[str, Any]] = []
            if results and results.get("ids") and results["ids"][0]:
                ids = results["ids"][0]
                docs = results["documents"][0]
                metas = results["metadatas"][0]
                dists = results["distances"][0] if results.get("distances") else [0.0] * len(ids)

                for cid, doc, meta, dist in zip(ids, docs, metas, dists):
                    # Cosine distance in Chroma ranges [0, 2]; similarity = 1 - distance
                    sim = max(0.0, min(1.0, 1.0 - float(dist)))
                    matched.append({
                        "chunk_id": cid,
                        "text": doc,
                        "metadata": meta,
                        "distance": float(dist),
                        "similarity": sim,
                    })
            return matched
        else:
            return self._fallback_store.query(query_embedding, top_k, where_filter)

    def count(self) -> int:
        if self.is_native_chroma():
            return self._collection.count()
        return self._fallback_store.count()

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistics about the vector store."""
        total_count = self.count()
        return {
            "backend": "ChromaDB Persistent" if self.is_native_chroma() else "InMemoryFallback",
            "persist_directory": str(self.persist_dir),
            "collection_name": self.collection_name,
            "total_chunks": total_count,
        }

    def reset(self) -> None:
        """Clears all records in the collection."""
        if self.is_native_chroma():
            try:
                self._client.delete_collection(name=self.collection_name)
                self._collection = self._client.create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception:
                pass
        else:
            self._fallback_store.reset()


class InMemoryVectorStore:
    """Pure Python Cosine-Distance Vector Store for zero-dependency test scenarios."""

    def __init__(self):
        self.records: List[Dict[str, Any]] = []

    def add(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        texts: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> int:
        for cid, emb, txt, meta in zip(ids, embeddings, texts, metadatas):
            # Remove existing if updating
            self.records = [r for r in self.records if r["chunk_id"] != cid]
            self.records.append({
                "chunk_id": cid,
                "embedding": emb,
                "text": txt,
                "metadata": meta,
            })
        return len(ids)

    def query(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        scored: List[Dict[str, Any]] = []

        q_norm = math.sqrt(sum(x * x for x in query_embedding))
        if q_norm == 0.0:
            q_norm = 1.0

        for r in self.records:
            if where_filter:
                match = all(r["metadata"].get(k) == v for k, v in where_filter.items())
                if not match:
                    continue

            emb = r["embedding"]
            e_norm = math.sqrt(sum(x * x for x in emb)) or 1.0
            dot = sum(a * b for a, b in zip(query_embedding, emb))
            cosine_sim = dot / (q_norm * e_norm)
            cosine_dist = max(0.0, 1.0 - cosine_sim)

            scored.append({
                "chunk_id": r["chunk_id"],
                "text": r["text"],
                "metadata": r["metadata"],
                "distance": cosine_dist,
                "similarity": max(0.0, min(1.0, cosine_sim)),
            })

        scored.sort(key=lambda x: x["distance"])
        return scored[:top_k]

    def count(self) -> int:
        return len(self.records)

    def reset(self) -> None:
        self.records = []

