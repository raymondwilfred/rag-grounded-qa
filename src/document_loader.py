"""
Document loader module for the RAG pipeline.
Extracts and structures content from markdown, plain text, and documentation files.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional
import re


@dataclass
class Document:
    doc_id: str
    filename: str
    filepath: Path
    title: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def word_count(self) -> int:
        return len(self.content.split())

    @property
    def char_count(self) -> int:
        return len(self.content)

    @property
    def estimated_tokens(self) -> int:
        # Standard heuristic: ~4 characters per token in English prose
        return max(1, len(self.content) // 4)


class DocumentLoader:
    """Loads documents from a designated directory."""

    SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".rst"}

    def __init__(self, docs_dir: Path):
        self.docs_dir = Path(docs_dir)

    def load(self) -> List[Document]:
        """Loads all supported documents from docs_dir."""
        if not self.docs_dir.exists():
            raise FileNotFoundError(f"Documents directory not found: {self.docs_dir}")

        documents: List[Document] = []
        file_paths = sorted(
            [
                p for p in self.docs_dir.rglob("*")
                if p.is_file() and p.suffix.lower() in self.SUPPORTED_EXTENSIONS
            ]
        )

        for path in file_paths:
            doc = self._load_single_file(path)
            if doc:
                documents.append(doc)

        return documents

    def _load_single_file(self, path: Path) -> Optional[Document]:
        """Reads a single file and extracts metadata."""
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                content = path.read_text(encoding="latin-1")
            except Exception as e:
                print(f"[!] Warning: Failed to read {path}: {e}")
                return None

        clean_content = content.strip()
        if not clean_content:
            return None

        # Extract title from the first Markdown # Header or filename
        title = path.stem.replace("_", " ").title()
        header_match = re.search(r"^#\s+(.+)$", clean_content, re.MULTILINE)
        if header_match:
            title = header_match.group(1).strip()

        # Extract Document Identifier if present (e.g. AP-ENG-ARCH-v4.2)
        doc_id_match = re.search(r"\*?\*?Document Identifier:\*?\*?\s*([A-Za-z0-9\-_\.]+)", clean_content, re.IGNORECASE)
        doc_id = doc_id_match.group(1).strip() if doc_id_match else path.stem

        metadata = {
            "source": str(path.relative_to(self.docs_dir)),
            "absolute_path": str(path.resolve()),
            "extension": path.suffix.lower(),
            "title": title,
            "doc_id": doc_id,
        }

        return Document(
            doc_id=doc_id,
            filename=path.name,
            filepath=path,
            title=title,
            content=clean_content,
            metadata=metadata,
        )

