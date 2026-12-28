from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
_ENV_FILE = ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE) if _ENV_FILE.exists() else None,
        extra="ignore",
    )

    app_name: str = "MediFlow"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://mediflow:change-me@localhost:5432/mediflow"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    kafka_bootstrap_servers: str = ""
    kafka_enabled: bool = False
    minio_endpoint: str = ""
    minio_access_key: str = ""
    minio_secret_key: str = ""
    minio_bucket: str = "mediflow-confirmations"
    minio_secure: bool = False
    llm_provider: str = "mock"
    llm_model: str = "mock-mediflow-v1"
    ollama_base_url: str = "http://localhost:11434"
    local_pdf_dir: str = "./data/pdfs"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
