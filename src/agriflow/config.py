"""Central settings. All model IDs and limits come from here (see CLAUDE.md)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    model: str = "claude-haiku-5-5"
    orchestrator_model: str = "claude-haiku-5-5"
    mock_claude: bool = False
    max_output_tokens: int = 512
    database_url: str = "postgresql+psycopg://agriflow:agriflow@localhost:5432/agriflow"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
