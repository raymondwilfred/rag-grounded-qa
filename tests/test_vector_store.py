import pytest
from pathlib import Path
from src.vector_store import ChromaVectorStore, InMemoryVectorStore
from src.embeddings import DeterministicDenseEmbedder
from src.chunker import TextChunk


def test_in_memory_vector_store():
    store = InMemoryVectorStore()
    embedder = DeterministicDenseEmbedder(dimension=384)

    c1 = TextChunk("c1", "d1", "f1.md", 0, 2, "Fluorocool-72 coolant at 3.2 L/min", 10, 35, "Sec 1")
    c2 = TextChunk("c2", "d2", "f2.md", 0, 2, "AP-DeployLock velocity limit 14.2 m/s", 10, 37, "Sec 2")

    store.add(
        ids=[c1.chunk_id, c2.chunk_id],
        embeddings=embedder.embed_documents([c1.text, c2.text]),
        texts=[c1.text, c2.text],
        metadatas=[{"source": c1.source_file}, {"source": c2.source_file}],
    )

    assert store.count() == 2

    q_vec = embedder.embed_query("What coolant is required?")
    results = store.query(q_vec, top_k=2)

    assert len(results) == 2
    # c1 should be the top match
    assert results[0]["chunk_id"] == "c1"
    assert "Fluorocool-72" in results[0]["text"]
    assert results[0]["similarity"] > 0.0


def test_vector_store_reset(tmp_path):
    store = ChromaVectorStore(persist_dir=tmp_path / "test_chroma", collection_name="test_col")
    embedder = DeterministicDenseEmbedder(dimension=384)

    chunk = TextChunk("t1", "d1", "test.md", 0, 1, "Autonomous drone telemetry", 5, 26, "Sec")
    store.add_chunks([chunk], embedder)

    assert store.count() >= 1
    store.reset()
    assert store.count() == 0

