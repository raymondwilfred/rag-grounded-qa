import pytest
from pathlib import Path
from src.document_loader import DocumentLoader, Document
from src.config import settings


def test_document_loader_loads_corpus():
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()

    assert len(docs) >= 7, f"Expected at least 7 documents, found {len(docs)}"
    for doc in docs:
        assert isinstance(doc, Document)
        assert len(doc.title) > 0
        assert doc.word_count > 200, f"Document {doc.filename} is too short ({doc.word_count} words)"
        assert doc.char_count > 1000
        assert doc.estimated_tokens > 250
        assert doc.doc_id != ""


def test_document_metadata_extraction():
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()
    doc_map = {d.filename: d for d in docs}

    assert "03_docking_and_inductive_recharge.md" in doc_map
    dock_doc = doc_map["03_docking_and_inductive_recharge.md"]
    assert "AP-ENG-DOCK-v4.2" in dock_doc.doc_id
    assert "Fluorocool-72" in dock_doc.content
    assert "3.2" in dock_doc.content


def test_nonexistent_directory_raises():
    loader = DocumentLoader(Path("/invalid/path/that/does/not/exist"))
    with pytest.raises(FileNotFoundError):
        loader.load()

