import pytest
from src.generator import LLMGenerator
from src.retriever import RetrievedChunk


def test_generator_rag_grounding():
    generator = LLMGenerator(provider="offline")

    chunk = RetrievedChunk(
        chunk_id="dock_chunk_01",
        text="The DockStation-TX900 requires Fluorocool-72 dielectric coolant fluid circulating at 3.2 L/min.",
        doc_id="AP-ENG-DOCK-v4.2",
        source_file="03_docking_and_inductive_recharge.md",
        section_header="4. Coolant Specification",
        chunk_index=0,
        similarity=0.92,
        distance=0.08,
    )

    formatted_context = (
        "--- [DOCUMENT CHUNK #1] ---\n"
        "Source: 03_docking_and_inductive_recharge.md\n"
        "Section: 4. Coolant Specification\n"
        f"Content:\n{chunk.text}\n"
    )

    query = "What coolant and flow rate is needed for the DockStation-TX900?"
    resp = generator.generate_rag_answer(
        query=query,
        retrieved_chunks=[chunk],
        formatted_context=formatted_context,
    )

    assert resp.is_rag is True
    assert "Fluorocool-72" in resp.answer
    assert "3.2 L/min" in resp.answer or "3.2" in resp.answer
    assert len(resp.sources) > 0


def test_generator_plain_baseline():
    generator = LLMGenerator(provider="offline")
    resp = generator.generate_plain_answer("What is the exact AP-DeployLock airspeed limit?")
    assert resp.is_rag is False
    # Baseline LLM cannot possess proprietary facts
    assert "14.2 m/s" not in resp.answer
    assert "proprietary" in resp.answer.lower() or "not have access" in resp.answer.lower()

