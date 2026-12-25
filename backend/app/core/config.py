
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    eval_enabled: bool = False

    supabase_url: str
    supabase_anon_key: SecretStr
    supabase_service_role_key: SecretStr

    api_base_url: str = "http://127.0.0.1:8000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
