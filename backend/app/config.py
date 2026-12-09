
from typing import Literal

from pydantic import SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Database configuration
    DATABASE_PASSWORD: SecretStr
    DATABASE_URL: str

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

    # CORS configuration
    allowed_origins: str = "http://localhost:8501,http://localhost:3000"
    sqlalchemy_database_url: str = "postgresql://postgres.ajxcdktspqnsdpoptzik:NoorUlSaba1@aws-0-ap-northeast-1.pooler.supabase.com:5432/postgres"
    

    @computed_field
    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
