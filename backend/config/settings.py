"""
Configuration centralisée.
Utilise variables d'environnement ou .env (python-dotenv).
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.config.paths import PROJECT_ROOT, RUNTIME_DIR, RUNTIME_RAW, RUNTIME_PROCESSED


class Settings(BaseSettings):
    """Settings for the AI Chief of Staff app."""

    # Paths
    project_root: Path = PROJECT_ROOT
    data_dir: Path = RUNTIME_DIR
    raw_data_dir: Path = RUNTIME_RAW
    processed_data_dir: Path = RUNTIME_PROCESSED

    # LLM: "ollama" = local, "none" = heuristics (default), "openai" = API
    llm_provider: str = "none"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_model_extraction: str = "gpt-4o-mini"
    ollama_model: str = "llama3.2"
    ollama_base_url: str = "http://localhost:11434"

    # Data source (Enron subset path or SNAP)
    enron_metadata_path: str = ""
    events_output_path: str = str(RUNTIME_PROCESSED / "events.json")

    # Graph
    graph_output_path: str = str(RUNTIME_PROCESSED / "graph.json")

    # Legacy: True = no API, use heuristics
    mock_llm: bool = False

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )


def get_settings() -> Settings:
    return Settings()
