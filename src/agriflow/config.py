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
    # Structured answers are JSON; a cut-off JSON reply cannot be parsed, so they get more room.
    max_structured_tokens: int = 1500
    # Document answers can list several fields, so they need more room than chat.
    max_document_tokens: int = 1500
    # Hard cap on tool-use rounds per question, to bound cost and runaway loops.
    max_tool_rounds: int = 5
    database_url: str = "postgresql+psycopg://agriflow:agriflow@127.0.0.1:5433/agriflow"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
