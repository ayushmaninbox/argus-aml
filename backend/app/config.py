from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration, loaded from environment / backend/.env.

    Every value has a sensible local default so a fresh clone runs with zero
    setup beyond `pip install` — only the OpenRouter key is required, and only
    once the agent endpoints exist.
    """

    # LLM (agent intent parsing + synthesis) — via OpenRouter
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-2.5-flash"

    # Audit store: SQLite by default (zero-setup); point at Postgres in prod,
    # e.g. postgresql+psycopg://user:pass@host/argus — no code change needed.
    database_url: str = f"sqlite:///{BACKEND_DIR / 'argus.db'}"

    # Dataset (gitignored; sourced from Kaggle — see README)
    data_path: Path = BACKEND_DIR / "data" / "HI-Small_Trans.csv"

    # CORS — the Next.js dev server
    cors_origins: list[str] = ["http://localhost:3000"]

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8"
    )


settings = Settings()
