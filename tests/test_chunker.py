import pytest
from src.document_loader import DocumentLoader
from src.chunker import SensibleChunker, TextChunk, count_tokens
from src.config import settings


def test_sensible_chunker_sizes_and_sentence_integrity():
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()
    chunker = SensibleChunker(
        target_tokens=450,
        overlap_tokens=75,
        min_tokens=50,
    )

    chunks = chunker.chunk_documents(docs)
    assert len(chunks) >= 15, f"Expected at least 15 chunks, got {len(chunks)}"

    for c in chunks:
        assert isinstance(c, TextChunk)
        assert c.token_count > 0
        # Check that chunk is not one giant blob
        assert c.token_count <= 850, f"Chunk {c.chunk_id} exceeds 850 tokens: {c.token_count}"
        assert c.doc_id != ""
        assert c.source_file != ""
        assert len(c.text.strip()) > 0

        # Check sentence boundary integrity:
        # The chunk should not end mid-word or with an orphaned comma/semicolon
        stripped = c.text.strip()
        last_char = stripped[-1]
        valid_terminals = {".", "!", "?", "\"", "'", ")", "]", "`", "|", ":", "}"}
        assert last_char in valid_terminals or stripped.endswith("---"), (
            f"Chunk {c.chunk_id} appears cut off abruptly: ends with '{stripped[-20:]}'"
        )


def test_chunker_overlap_presence():
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()
    chunker = SensibleChunker(target_tokens=300, overlap_tokens=60)
    doc = docs[0]
    chunks = chunker.chunk_document(doc)

    if len(chunks) > 1:
        # Verify that consecutive chunks share content due to overlap
        # Check if words from the end of chunk 0 appear in chunk 1
        words_0 = set(chunks[0].text.split()[-25:])
        words_1 = set(chunks[1].text.split()[:40])
        common = words_0.intersection(words_1)
        assert len(common) > 0, "Expected overlap between consecutive chunks"


def test_count_tokens_reasonable():
    text = "The AeroPulse AP-1200 drone carries an Indium Antimonide cryogenic sensor."
    tokens = count_tokens(text)
    assert 10 <= tokens <= 25

