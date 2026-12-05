"""Central settings. All model IDs and limits come from here (see CLAUDE.md).

Each setting accepts two names in .env: the AGRIFLOW_ name we document in .env.example,
and the plain field name. Without the AGRIFLOW_ names, values in .env are silently ignored.
"""

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _names(env_name: str, field_name: str) -> AliasChoices:
    return AliasChoices(env_name, field_name)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = Field(default="", validation_alias=_names("ANTHROPIC_API_KEY", "anthropic_api_key"))
    model: str = Field(default="claude-haiku-5-5", validation_alias=_names("AGRIFLOW_MODEL", "model"))
    orchestrator_model: str = Field(
        default="claude-haiku-5-5",
        validation_alias=_names("AGRIFLOW_ORCHESTRATOR_MODEL", "orchestrator_model"),
    )
    mock_claude: bool = Field(default=False, validation_alias=_names("AGRIFLOW_MOCK_CLAUDE", "mock_claude"))
    max_output_tokens: int = Field(
        default=512, validation_alias=_names("AGRIFLOW_MAX_OUTPUT_TOKENS", "max_output_tokens")
    )
    # Structured answers are JSON; a cut-off JSON reply cannot be parsed, so they get more room.
    max_structured_tokens: int = Field(
        default=1500, validation_alias=_names("AGRIFLOW_MAX_STRUCTURED_TOKENS", "max_structured_tokens")
    )
    # The farm assistant writes tool calls and a final answer; it needs more room than chat.
    max_agent_tokens: int = Field(
        default=1500, validation_alias=_names("AGRIFLOW_MAX_AGENT_TOKENS", "max_agent_tokens")
    )
    # Document answers can list several fields, so they need more room than chat.
    max_document_tokens: int = Field(
        default=1500, validation_alias=_names("AGRIFLOW_MAX_DOCUMENT_TOKENS", "max_document_tokens")
    )
    # Hard cap on tool-use rounds per question, to bound cost and runaway loops.
    max_tool_rounds: int = Field(default=5, validation_alias=_names("AGRIFLOW_MAX_TOOL_ROUNDS", "max_tool_rounds"))
    # Phase 10: let the assistant run short Python for statistics (Anthropic's code execution
    # server tool). On by default: the statistics cases in the eval set passed with it on.
    code_execution_enabled: bool = Field(
        default=True, validation_alias=_names("AGRIFLOW_CODE_EXECUTION", "code_execution_enabled")
    )
    database_url: str = Field(
        default="postgresql+psycopg://agriflow:agriflow@127.0.0.1:5433/agriflow",
        validation_alias=_names("DATABASE_URL", "database_url"),
    )

    # Phase 8: embeddings from Voyage AI (a separate service from Claude).
    voyage_api_key: str = Field(default="", validation_alias=_names("VOYAGE_API_KEY", "voyage_api_key"))
    embedding_model: str = Field(
        default="voyage-4", validation_alias=_names("AGRIFLOW_EMBEDDING_MODEL", "embedding_model")
    )
    # Must match the model's output size. voyage-4 returns 1024 numbers per passage.
    embedding_dimensions: int = 1024
    # Minimum seconds between Voyage requests. Without a payment method Voyage allows 3 requests a minute,
    # so 21 seconds keeps us under that limit.
    voyage_min_interval_seconds: float = Field(
        default=21.0, validation_alias=_names("AGRIFLOW_VOYAGE_MIN_INTERVAL_SECONDS", "voyage_min_interval_seconds")
    )
    # Passages are cut to about this many characters, with a small overlap between neighbours.
    chunk_chars: int = Field(default=900, validation_alias=_names("AGRIFLOW_CHUNK_CHARS", "chunk_chars"))
    # Passages scoring below this similarity are treated as not relevant. Tune with evals (Phase 9).
    min_similarity: float = Field(
        default=0.35, validation_alias=_names("AGRIFLOW_MIN_SIMILARITY", "min_similarity")
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
