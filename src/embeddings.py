"""
Pluggable Embedding Providers for the RAG pipeline.
Supports Chroma's default local ONNX model (all-MiniLM-L6-v2), Google Gemini,
OpenAI, and a zero-dependency deterministic dense vectorizer.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
import math
import hashlib
import re
from src.config import settings


class BaseEmbedder(ABC):
    """Abstract base class for text embedding models."""

    @abstractmethod
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of document chunk texts."""
        pass

    @abstractmethod
    def embed_query(self, text: str) -> List[float]:
        """Embed a single query text."""
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Returns the dimensionality of the vector space."""
        pass


class ChromaDefaultEmbedder(BaseEmbedder):
    """
    Wraps ChromaDB's built-in ONNX all-MiniLM-L6-v2 embedding function.
    Runs locally, fast, and requires no API key.
    """

    def __init__(self):
        try:
            from chromadb.utils import embedding_functions
            self._fn = embedding_functions.DefaultEmbeddingFunction()
            self._dim = 384
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Chroma DefaultEmbeddingFunction: {e}")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        # chromadb DefaultEmbeddingFunction expects List[str]
        embeddings = self._fn(texts)
        return [list(map(float, vec)) for vec in embeddings]

    def embed_query(self, text: str) -> List[float]:
        result = self._fn([text])
        return [float(x) for x in result[0]]

    @property
    def dimension(self) -> int:
        return self._dim


class GeminiEmbedder(BaseEmbedder):
    """Google Gemini text-embedding-004 provider."""

    def __init__(self, api_key: Optional[str] = None, model: str = "text-embedding-004"):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model
        self._dim = 768

        if not self.api_key:
            raise ValueError("Gemini API key is required for GeminiEmbedder.")

        try:
            from google import genai
            self.client = genai.Client(api_key=self.api_key)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize google-genai client: {e}")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        embeddings: List[List[float]] = []
        for text in texts:
            response = self.client.models.embed_content(
                model=self.model,
                contents=text,
            )
            # Response contains embedding values
            embeddings.append(list(response.embedding.values))
        return embeddings

    def embed_query(self, text: str) -> List[float]:
        response = self.client.models.embed_content(
            model=self.model,
            contents=text,
        )
        return list(response.embedding.values)

    @property
    def dimension(self) -> int:
        return self._dim


class OpenAIEmbedder(BaseEmbedder):
    """OpenAI text-embedding-3-small provider."""

    def __init__(self, api_key: Optional[str] = None, model: str = "text-embedding-3-small"):
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = model
        self._dim = 1536

        if not self.api_key:
            raise ValueError("OpenAI API key is required for OpenAIEmbedder.")

        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize OpenAI client: {e}")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        response = self.client.embeddings.create(
            input=texts,
            model=self.model,
        )
        return [list(item.embedding) for item in response.data]

    def embed_query(self, text: str) -> List[float]:
        response = self.client.embeddings.create(
            input=[text],
            model=self.model,
        )
        return list(response.data[0].embedding)

    @property
    def dimension(self) -> int:
        return self._dim


class DeterministicDenseEmbedder(BaseEmbedder):
    """
    High-fidelity deterministic 384-dimensional dense vectorizer.
    Uses stop-word filtered unigrams, word bigrams, subword hashing, and L2 normalization.
    100% self-contained, zero-dependency, and deterministic.
    """

    STOP_WORDS = {
        "a", "about", "above", "after", "again", "against", "all", "am", "an",
        "and", "any", "are", "aren't", "as", "at", "be", "because", "been",
        "before", "being", "below", "between", "both", "but", "by", "can't",
        "cannot", "could", "couldn't", "did", "didn't", "do", "does", "doesn't",
        "doing", "don't", "down", "during", "each", "few", "for", "from",
        "further", "had", "hadn't", "has", "hasn't", "have", "haven't", "having",
        "he", "her", "here", "hers", "herself", "him", "himself", "his", "how",
        "i", "if", "in", "into", "is", "isn't", "it", "its", "itself", "let's",
        "me", "more", "most", "mustn't", "my", "myself", "no", "nor", "not",
        "of", "off", "on", "once", "only", "or", "other", "ought", "our", "ours",
        "ourselves", "out", "over", "own", "same", "shan't", "she", "should",
        "shouldn't", "so", "some", "such", "than", "that", "the", "their",
        "theirs", "them", "themselves", "then", "there", "these", "they",
        "this", "those", "through", "to", "too", "under", "until", "up", "very",
        "was", "wasn't", "we", "were", "weren't", "what", "when", "where",
        "which", "while", "who", "whom", "why", "with", "won't", "would",
        "wouldn't", "you", "your", "yours", "yourself", "yourselves"
    }

    def __init__(self, dimension: int = 384):
        self._dim = dimension

    def _hash_vector(self, text: str) -> List[float]:
        vec = [0.0] * self._dim
        clean = text.lower()
        raw_tokens = re.findall(r"\b[a-z0-9_\-\.]+\b", clean)
        
        # Filter content tokens
        content_tokens = [t for t in raw_tokens if t not in self.STOP_WORDS and len(t) > 1]
        if not content_tokens:
            content_tokens = raw_tokens or ["empty"]

        # Word unigrams (strong weight)
        for t in content_tokens:
            h = int(hashlib.md5(f"uni_{t}".encode("utf-8")).hexdigest(), 16)
            idx = h % self._dim
            sign = 1.0 if ((h >> 8) & 1) else -1.0
            vec[idx] += sign * 4.0

        # Word bigrams (highest contextual specificity)
        for i in range(len(content_tokens) - 1):
            bg = f"bi_{content_tokens[i]}_{content_tokens[i+1]}"
            h = int(hashlib.md5(bg.encode("utf-8")).hexdigest(), 16)
            idx = h % self._dim
            sign = 1.0 if ((h >> 8) & 1) else -1.0
            vec[idx] += sign * 6.0

        # Subword character 3-grams for typo & stem robustness (light weight)
        for t in content_tokens:
            if len(t) >= 4:
                for i in range(len(t) - 2):
                    tri = f"tri_{t[i:i+3]}"
                    h = int(hashlib.md5(tri.encode("utf-8")).hexdigest(), 16)
                    idx = h % self._dim
                    sign = 1.0 if ((h >> 8) & 1) else -1.0
                    vec[idx] += sign * 0.8

        # L2 Unit Normalization
        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 1e-9:
            vec = [x / norm for x in vec]
        else:
            vec[0] = 1.0
        return vec

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._hash_vector(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._hash_vector(text)

    @property
    def dimension(self) -> int:
        return self._dim


def get_embedder(provider: Optional[str] = None) -> BaseEmbedder:
    """Factory to retrieve configured embedding provider with automatic fallback."""
    p = (provider or settings.EMBEDDING_PROVIDER).lower()

    if p == "gemini" and settings.GEMINI_API_KEY:
        try:
            return GeminiEmbedder()
        except Exception as e:
            print(f"[!] GeminiEmbedder failed to initialize ({e}). Falling back to Chroma Default.")

    if p == "openai" and settings.OPENAI_API_KEY:
        try:
            return OpenAIEmbedder()
        except Exception as e:
            print(f"[!] OpenAIEmbedder failed to initialize ({e}). Falling back to Chroma Default.")

    if p in ("chroma_default", "local", "onnx"):
        try:
            return ChromaDefaultEmbedder()
        except Exception as e:
            print(f"[!] ChromaDefaultEmbedder failed to initialize ({e}). Falling back to DeterministicDenseEmbedder.")

    # Guaranteed zero-dependency fallback
    return DeterministicDenseEmbedder()

