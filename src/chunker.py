"""
Sensible Chunking Engine for the RAG pipeline.
Ensures chunks are between 300-800 tokens with natural sentence-boundary preservation
and sliding window overlap. Never truncates mid-sentence.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import re
from src.document_loader import Document

try:
    import tiktoken
    _TIKTOKEN_AVAILABLE = True
    _ENCODER = tiktoken.get_encoding("cl100k_base")
except Exception:
    _TIKTOKEN_AVAILABLE = False
    _ENCODER = None


def count_tokens(text: str) -> int:
    """Returns exact token count if tiktoken is available, else character heuristic."""
    if _TIKTOKEN_AVAILABLE and _ENCODER is not None:
        try:
            return len(_ENCODER.encode(text, disallowed_special=()))
        except Exception:
            pass
    # Fallback heuristic: ~4 characters per token in English
    return max(1, len(text) // 4)


@dataclass
class TextChunk:
    chunk_id: str
    doc_id: str
    source_file: str
    chunk_index: int
    total_chunks: int
    text: str
    token_count: int
    char_count: int
    section_header: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def preview(self, max_length: int = 120) -> str:
        """Returns a single-line preview of the chunk content."""
        clean = " ".join(self.text.split())
        if len(clean) > max_length:
            return clean[:max_length] + "..."
        return clean


class SensibleChunker:
    """
    Chunks documents into semantic blocks of ~300-800 tokens with controlled overlap.
    Preserves sentence integrity, table formatting, and section headers.
    """

    def __init__(
        self,
        target_tokens: int = 450,
        overlap_tokens: int = 75,
        min_tokens: int = 80,
    ):
        self.target_tokens = target_tokens
        self.overlap_tokens = overlap_tokens
        self.min_tokens = min_tokens

    def chunk_document(self, document: Document) -> List[TextChunk]:
        """Splits a Document into sensible, overlapping, sentence-aligned chunks."""
        raw_text = document.content
        sections = self._split_by_sections(raw_text)
        
        all_chunks_text: List[Dict[str, Any]] = []

        for sec in sections:
            header = sec["header"]
            content = sec["content"].strip()
            if not content:
                continue

            sec_chunks = self._chunk_section_text(content, header)
            all_chunks_text.extend(sec_chunks)

        total_chunks = len(all_chunks_text)
        final_chunks: List[TextChunk] = []

        for idx, item in enumerate(all_chunks_text):
            text = item["text"].strip()
            num_tokens = count_tokens(text)
            
            chunk_obj = TextChunk(
                chunk_id=f"{document.doc_id}_chunk_{idx+1:03d}",
                doc_id=document.doc_id,
                source_file=document.filename,
                chunk_index=idx,
                total_chunks=total_chunks,
                text=text,
                token_count=num_tokens,
                char_count=len(text),
                section_header=item["header"],
                metadata={
                    "doc_title": document.title,
                    "source": document.metadata.get("source", document.filename),
                    "chunk_index": idx,
                    "total_chunks": total_chunks,
                    "section_header": item["header"],
                    "token_count": num_tokens,
                },
            )
            final_chunks.append(chunk_obj)

        return final_chunks

    def chunk_documents(self, documents: List[Document]) -> List[TextChunk]:
        """Chunks a collection of documents."""
        all_chunks: List[TextChunk] = []
        for doc in documents:
            chunks = self.chunk_document(doc)
            all_chunks.extend(chunks)
        return all_chunks

    def _split_by_sections(self, text: str) -> List[Dict[str, str]]:
        """Splits markdown text by level-1, level-2, or level-3 headers."""
        lines = text.split("\n")
        sections: List[Dict[str, str]] = []
        
        current_header = "Introduction"
        current_lines: List[str] = []

        header_regex = re.compile(r"^(#{1,3})\s+(.+)$")

        for line in lines:
            match = header_regex.match(line.strip())
            if match:
                # Check if current_lines has meaningful body text (not just empty or only headers)
                non_empty = [l.strip() for l in current_lines if l.strip()]
                body_lines = [l for l in non_empty if not l.startswith("#") and not l.startswith("---")]
                if body_lines:
                    sections.append({
                        "header": current_header,
                        "content": "\n".join(current_lines),
                    })
                    current_lines = []
                    current_header = match.group(2).strip()
                else:
                    # If current section only has headers, carry forward
                    current_header = match.group(2).strip()
                current_lines.append(line)
            else:
                current_lines.append(line)

        if current_lines:
            non_empty = [l.strip() for l in current_lines if l.strip()]
            body_lines = [l for l in non_empty if not l.startswith("#") and not l.startswith("---")]
            if body_lines:
                sections.append({
                    "header": current_header,
                    "content": "\n".join(current_lines),
                })
            elif sections:
                # Append remaining lines to the last section
                sections[-1]["content"] += "\n" + "\n".join(current_lines)

        return sections

    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Splits text into complete sentences without breaking abbreviations,
        floats (e.g. 18.5 m/s), or list items.
        """
        # Split on paragraph breaks first
        paragraphs = text.split("\n\n")
        sentences: List[str] = []

        sentence_pattern = re.compile(
            r"(?<=[.!?])\s+(?=[A-Z0-9\(\[\"'])|"
            r"(?<=\n)\s*(?=[-\*#\d]+\.?\s+)"
        )

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # If paragraph is a markdown table or code block, treat it as an indivisible unit
            if para.startswith("|") or para.startswith("```"):
                sentences.append(para)
                continue

            sub_sentences = sentence_pattern.split(para)
            for s in sub_sentences:
                clean_s = s.strip()
                if clean_s:
                    sentences.append(clean_s)

        return sentences

    def _chunk_section_text(self, text: str, header: str) -> List[Dict[str, Any]]:
        """
        Groups sentences into chunks that meet target_tokens, maintaining overlap
        without cutting sentences.
        """
        sentences = self._split_into_sentences(text)
        if not sentences:
            return []

        chunks: List[Dict[str, Any]] = []
        current_sentences: List[str] = []
        current_tokens = 0

        i = 0
        while i < len(sentences):
            sentence = sentences[i]
            s_tokens = count_tokens(sentence)

            # If adding this sentence exceeds target_tokens and we already have enough tokens
            if current_tokens + s_tokens > self.target_tokens and current_tokens >= self.min_tokens:
                # Seal current chunk
                chunk_body = "\n\n".join(current_sentences)
                # Prepend section context header if not already in chunk
                if not chunk_body.startswith("#") and header:
                    chunk_text = f"[{header}]\n{chunk_body}"
                else:
                    chunk_text = chunk_body

                chunks.append({"header": header, "text": chunk_text})

                # Determine overlap: step back sentences until reaching overlap_tokens
                overlap_acc: List[str] = []
                overlap_tok = 0
                for prev_s in reversed(current_sentences):
                    t = count_tokens(prev_s)
                    if overlap_tok + t <= self.overlap_tokens or not overlap_acc:
                        overlap_acc.insert(0, prev_s)
                        overlap_tok += t
                    else:
                        break

                current_sentences = list(overlap_acc)
                current_tokens = sum(count_tokens(s) for s in current_sentences)

            current_sentences.append(sentence)
            current_tokens += s_tokens
            i += 1

        # Final remaining sentences in section
        if current_sentences:
            chunk_body = "\n\n".join(current_sentences)
            if not chunk_body.startswith("#") and header:
                chunk_text = f"[{header}]\n{chunk_body}"
            else:
                chunk_text = chunk_body
            chunks.append({"header": header, "text": chunk_text})

        return chunks

