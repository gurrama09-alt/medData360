from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MedData360 API"
    app_env: str = "development"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    max_upload_mb: int = 250

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "meddata360-files"

    huggingface_api_key: str = ""
    openai_api_key: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def temp_dir(self) -> Path:
        p = Path(__file__).resolve().parent.parent / "runtime_data"
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()

PLATFORM_DISCLAIMER = (
    "Demonstration Only: MedData360 is a technical demonstration platform and is NOT certified "
    "for clinical, diagnostic, or regulatory compliance use (HIPAA/GDPR/FDA)."
)
