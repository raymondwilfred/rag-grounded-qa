"""
Configuration settings for the RAG pipeline.
Supports environment variables loaded from .env file.
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Load .env file from project root
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass
class Settings:
    # Directory paths
    ROOT_DIR: Path = ROOT_DIR
    DOCS_DIR: Path = ROOT_DIR / "docs"
    CHROMA_PERSIST_DIR: Path = Path(os.getenv("CHROMA_PERSIST_DIR") or ("/tmp/aeropulse_chroma" if os.getenv("VERCEL") else str(ROOT_DIR / "chroma_db")))
    COLLECTION_NAME: str = "aeropulse_fleet_docs"

    # Chunking parameters (tokens: ~300-800 tokens per chunk)
    # Using roughly 4 characters per token estimate: 450 tokens ~ 1800 chars
    CHUNK_SIZE_TOKENS: int = 450
    CHUNK_OVERLAP_TOKENS: int = 75
    MIN_CHUNK_TOKENS: int = 50

    # Retrieval parameters
    TOP_K: int = 4
    SIMILARITY_THRESHOLD: float = 0.05

    # Embedding provider: 'deterministic' (fast, offline, 384-dim) | 'chroma_default' | 'gemini' | 'openai'
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "deterministic")

    # LLM Provider: 'gemini' | 'openai' | 'offline'
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").lower()

    # Google Gemini settings
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # OpenAI settings
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Web Server settings
    SERVER_HOST: str = os.getenv("SERVER_HOST", "127.0.0.1")
    SERVER_PORT: int = int(os.getenv("SERVER_PORT", "8000"))

    def has_valid_llm_key(self) -> bool:
        """Returns True if the active provider has a configured API key."""
        if self.LLM_PROVIDER == "gemini":
            return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY != "your_gemini_api_key_here")
        elif self.LLM_PROVIDER == "openai":
            return bool(self.OPENAI_API_KEY and self.OPENAI_API_KEY != "your_openai_api_key_here")
        return False


settings = Settings()

