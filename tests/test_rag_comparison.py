import pytest
from src.pipeline import RAGPipeline


def test_comparison_proof_proprietary_questions():
    """
    Demonstrates that proprietary questions answerable ONLY from the AeroPulse documents
    succeed with RAG and fail with plain LLM baseline.
    """
    pipeline = RAGPipeline()
    # Ingest documents cleanly
    pipeline.ingest(reset_existing=True)

    test_cases = [
        {
            "question": "What coolant fluid and required flow rate is specified for the DockStation-TX900?",
            "expected_keywords": ["Fluorocool-72", "3.2"],
            "expected_source": "03_docking_and_inductive_recharge.md",
        },
        {
            "question": "What is the maximum permitted deployment airspeed for the AP-DeployLock parachute gate?",
            "expected_keywords": ["14.2 m/s", "14.2"],
            "expected_source": "02_flight_safety_and_failsafe_matrix.md",
        },
        {
            "question": "What is the mandatory operational retirement lifespan for motor bearings on the AP-1200?",
            "expected_keywords": ["450 flight hours", "450"],
            "expected_source": "07_scheduled_maintenance_and_inspection.md",
        },
        {
            "question": "What underlying trigger causes error ERR_ROTOR_ESC_DESYNC and what is the recovery action?",
            "expected_keywords": ["ERR_ROTOR_ESC_DESYNC", "back-EMF"],
            "expected_source": "05_fleet_os_telemetry_and_api.md",
        },
    ]

    for tc in test_cases:
        res = pipeline.compare(tc["question"], top_k=3)

        # 1. RAG system MUST get it right
        rag_ans = res["rag"]["answer"]
        has_keywords = any(kw.lower() in rag_ans.lower() for kw in tc["expected_keywords"])
        assert has_keywords, f"RAG answer missed expected keywords for query '{tc['question']}': {rag_ans}"

        # RAG must have retrieved relevant chunks
        assert res["rag"]["retrieved_count"] > 0
        sources_str = " ".join(res["rag"]["sources"])
        assert tc["expected_source"] in sources_str or any(tc["expected_source"] in c["source_file"] for c in res["rag"]["chunks"])

        # 2. Plain LLM (Without RAG) MUST NOT have the private facts
        plain_ans = res["plain_llm"]["answer"]
        # Plain LLM does not have the proprietary document
        assert not all(kw.lower() in plain_ans.lower() for kw in tc["expected_keywords"]), (
            f"Plain LLM shouldn't know private facts for: {tc['question']}"
        )

