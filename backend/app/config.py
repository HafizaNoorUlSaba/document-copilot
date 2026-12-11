from typing import Literal

from pydantic import SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict
from urllib.parse import quote_plus


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Database configuration
    DATABASE_PASSWORD: SecretStr
    DATABASE_URL: str  # Kept as a string for SQLAlchemy
    
    # Supabase configuration
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: SecretStr
    SUPABASE_SERVICE_ROLE_KEY: SecretStr

    # API keys
    GEMINI_API_KEY: SecretStr
    HF_TOKEN: SecretStr = SecretStr("")

    # LLM configuration
    llm_model: str = "gemini-3.5-flash-lite"
    llm_provider: Literal["gemini", "extractive"] = "extractive"

    # Embedding configuration
    embedding_provider: Literal["huggingface", "hash"] = "huggingface"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim_hash: int = 384
    embedding_dimensions: int = 384
    embedding_device: str = "cpu"
    embedding_max_seq_length: int = 256
    normalize_embeddings: bool = True

    # Groq chat models
    groq_api_key: str
    groq_chat_model: str = "openai/gpt-oss-120b"
    groq_grounding_model: str = "openai/gpt-oss-120b"

# Agent configuration
    groq_agent_request_limit: int = 20
    groq_agent_temperature: float = 0.0


    retrieval_candidate_k: int = 50
    retrieval_top_k: int = 10
    retrieval_rrf_k: int = 60
    retrieval_neighbor_radius: int = 1
    retrieval_fts_config: str = "english"
    retrieval_fts_keyword_model: str = "gemini-3.5-flash-lite"
    retrieval_fts_keyword_min: int = 3
    retrieval_fts_keyword_max: int = 5
    retrieval_fts_keyword_fast_path_tokens: int = 5


    # CORS configuration
    allowed_origins: str = "http://localhost:8501,http://localhost:3000"

    @computed_field
    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]
   
    @computed_field
    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalize Supabase URLs for SQLAlchemy + psycopg v3."""
        url = self.DATABASE_URL

        if url.startswith("postgresql://"):
            return url.replace(
                "postgresql://",
                "postgresql+psycopg://",
                1,
            )

        if url.startswith("postgres://"):
            return url.replace(
                "postgres://",
                "postgresql+psycopg://",
                1,
            )

        return url


settings = Settings()