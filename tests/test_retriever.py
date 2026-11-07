import pytest
from src.retriever import Retriever, RetrievedChunk
from src.vector_store import InMemoryVectorStore, ChromaVectorStore
from src.embeddings import DeterministicDenseEmbedder
from src.chunker import TextChunk


def test_retriever_ranking_and_context_formatting():
    # Set up vector store with test chunks
    embedder = DeterministicDenseEmbedder(dimension=128)
    store = ChromaVectorStore(persist_dir=None, collection_name="test_retriever")
    # Force in-memory fallback for isolated test
    store._collection = None
    store._fallback_store = InMemoryVectorStore()

    c1 = TextChunk(
        "dock_01", "dock", "03_docking.md", 0, 2,
        "The DockStation-TX900 requires Fluorocool-72 dielectric coolant fluid circulating at 3.2 L/min.",
        20, 95, "4. Coolant Specification"
    )
    c2 = TextChunk(
        "safe_01", "safe", "02_safety.md", 0, 2,
        "The AP-ParaSafe ballistic parachute pyrotechnic squib has an AP-DeployLock airspeed limit of 14.2 m/s.",
        20, 102, "4.1 Deployment Lock"
    )
    c3 = TextChunk(
        "maint_01", "maint", "07_maint.md", 0, 2,
        "Motor bearings within the AP-TorqMaster 4815 have a mandatory retirement lifespan of 450 flight hours.",
        20, 102, "4.1 Bearing Lifespan"
    )

    store.add_chunks([c1, c2, c3], embedder)

    retriever = Retriever(vector_store=store, embedder=embedder, default_top_k=2)

    # Query 1: Coolant question
    results = retriever.retrieve("What coolant does the docking station use?", top_k=1)
    assert len(results) == 1
    assert results[0].chunk_id == "dock_01"
    assert "Fluorocool-72" in results[0].text

    # Query 2: Parachute speed limit
    results_safe = retriever.retrieve("What is the deploy lock airspeed limit?", top_k=1)
    assert len(results_safe) == 1
    assert results_safe[0].chunk_id == "safe_01"
    assert "14.2 m/s" in results_safe[0].text

    # Format context test
    context_str = retriever.format_context_for_prompt(results)
    assert "03_docking.md" in context_str
    assert "Fluorocool-72" in context_str
    assert "Relevance Score:" in context_str

