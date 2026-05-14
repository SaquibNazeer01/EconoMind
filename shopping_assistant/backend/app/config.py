from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    serpapi_key: str | None = None
    groq_api_key: str | None = None
    stability_api_key: str | None = None
    serp_force_mock: bool = False
    groq_force_mock: bool = False

    backend_port: int = 9000

    serp_api_base: str = "https://serpapi.com/search.json"
    groq_api_base: str = "https://api.groq.com/openai/v1"
    stability_api_base: str = "https://api.stability.ai/v2beta"

    serp_market: str = "india"
    default_currency: str = "INR"
    image_model: str = "stable-image/generate/core"
    groq_model: str = "groq/compound-mini"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""

    return Settings()  # type: ignore[arg-type]
