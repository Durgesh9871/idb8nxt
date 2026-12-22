from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Tenant RAG"
    environment: Literal["development", "testing", "production"] = "development"
    frontend_origin: str = "http://localhost:5173"
    gemini_api_key: SecretStr
    groq_api_key: SecretStr
    database_url: str

    guest_cookie_name: str = "guest_session"
    guest_session_days: int = 30
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    embedding_model: str = "gemini/gemini-embedding-001"
    embedding_dimension: int = 3072
    embedding_batch_size: int = 32
    pinecone_api_key: SecretStr
    pinecone_index_name: str = "groundcheck"
    pinecone_namespace: str = "policy-documents"

    llm_primary_model: str = "groq/openai/gpt-oss-20b"
    llm_fallback_model: str = "gemini/gemini-3.5-flash-lite"
    llm_timeout_seconds: float = 30.0
    llm_max_retries_per_provider: int = 1
    llm_max_output_tokens: int = 2048

    reranker_enabled: bool = True
    reranker_model: str = "ms-marco-TinyBERT-L-2-v2"
    reranker_top_k: int = 5
    reranker_fail_open: bool = True
    max_query_characters: int = 4000
    max_answer_characters: int = 20000
    max_evidence_characters: int = 16000
    max_verification_claims: int = 25
    verification_concurrency: int = 3
    verification_candidate_top_k: int = 20
    verification_evidence_top_k: int = 5
    retrieval_source_rescue_k: int = 3
    retrieval_negation_rescue_k: int = 2

    supabase_url: str
    supabase_service_role_key: SecretStr
    supabase_storage_bucket: str = "reference-documents"
    document_max_upload_bytes: int = 10 * 1024 * 1024
    document_upload_chunk_bytes: int = 1024 * 1024


settings = Settings()
