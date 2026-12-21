from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "Tenant RAG"
    environment: str = "development"
    frontend_origin: str = "http://localhost:5173"

    langsmith_tracing: bool = True
    langsmith_project: str = "tenant-rag"
    database_url: str
    supabase_url: str
    supabase_key: str




settings = Settings()