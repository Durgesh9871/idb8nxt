from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    app_name: str = "Tenant RAG"
    environment: Literal["development", "testing", "production"] = "development"
    frontend_origin: str = "http://localhost:5173"

    langsmith_tracing: bool = True
    langsmith_project: str = "tenant-rag"
    database_url: str

    guest_cookie_name: str = "guest_session"
    guest_session_days: int = 30
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"



settings = Settings()
