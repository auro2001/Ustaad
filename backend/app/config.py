"""All configuration comes from environment variables (see .env.example)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_DIR / ".env"), str(BACKEND_DIR / ".env")),
        extra="ignore",
    )

    # --- Google / Gemini -------------------------------------------------
    google_genai_use_vertexai: bool = Field(True, alias="GOOGLE_GENAI_USE_VERTEXAI")
    google_cloud_project: str = Field("", alias="GOOGLE_CLOUD_PROJECT")
    google_cloud_location: str = Field("us-central1", alias="GOOGLE_CLOUD_LOCATION")
    google_api_key: str = Field("", alias="GOOGLE_API_KEY")
    live_model: str = Field("gemini-3.8-live", alias="LIVE_MODEL")
    # "gemini" = real Live API; "mock" = offline rule-based stand-in (labelled MOCK in the UI).
    live_mode: str = Field("gemini", alias="LIVE_MODE")
    # How typed text reaches the Live session: "realtime" (send_realtime_input(text=)) or
    # "client_content" (send_client_content turns). See docs/UNVERIFIED.md.
    live_text_input_method: str = Field("realtime", alias="LIVE_TEXT_INPUT_METHOD")
    live_voice: str = Field("", alias="LIVE_VOICE")  # empty = model default voice
    extraction_model: str = Field("gemini-3.8-flash", alias="EXTRACTION_MODEL")
    compression_trigger_tokens: int = Field(100_000, alias="COMPRESSION_TRIGGER_TOKENS")
    compression_target_tokens: int = Field(60_000, alias="COMPRESSION_TARGET_TOKENS")
    max_reconnects: int = Field(5, alias="MAX_RECONNECTS")

    # --- Storage / server -----------------------------------------------
    db_path: str = Field(str(BACKEND_DIR / "data" / "ustaad.db"), alias="DB_PATH")
    data_dir: str = Field(str(BACKEND_DIR / "data"), alias="DATA_DIR")
    frontend_dist: str = Field(str(REPO_DIR / "frontend" / "dist"), alias="FRONTEND_DIST")
    allowed_origins: str = Field(
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
        alias="ALLOWED_ORIGINS",
    )
    demo_auth_token: str = Field("", alias="DEMO_AUTH_TOKEN")  # empty = auth disabled (local dev)
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    debug_transcripts: bool = Field(False, alias="DEBUG_TRANSCRIPTS")

    # --- Limits ----------------------------------------------------------
    max_frame_bytes: int = Field(32_000, alias="MAX_FRAME_BYTES")  # 100 ms @16 kHz = 3,200 B
    max_text_chars: int = Field(2_000, alias="MAX_TEXT_CHARS")
    max_session_seconds: int = Field(1_800, alias="MAX_SESSION_SECONDS")
    idle_timeout_seconds: int = Field(300, alias="IDLE_TIMEOUT_SECONDS")
    ws_connects_per_minute: int = Field(20, alias="WS_CONNECTS_PER_MINUTE")

    # --- Knowledge graph -------------------------------------------------
    symptom_match_threshold: float = Field(78.0, alias="SYMPTOM_MATCH_THRESHOLD")
    cause_match_threshold: float = Field(78.0, alias="CAUSE_MATCH_THRESHOLD")
    fix_dedup_threshold: float = Field(85.0, alias="FIX_DEDUP_THRESHOLD")
    ingest_dedup_threshold: float = Field(88.0, alias="INGEST_DEDUP_THRESHOLD")
    supersede_min_observations: int = Field(3, alias="SUPERSEDE_MIN_OBSERVATIONS")
    recency_half_life_days: float = Field(0.0, alias="RECENCY_HALF_LIFE_DAYS")  # 0 = off
    rank_w_confidence: float = Field(1.0, alias="RANK_W_CONFIDENCE")
    rank_w_machine: float = Field(0.6, alias="RANK_W_MACHINE")
    rank_w_client: float = Field(0.15, alias="RANK_W_CLIENT")
    rank_w_recency: float = Field(0.1, alias="RANK_W_RECENCY")
    min_text_match: float = Field(0.34, alias="MIN_TEXT_MATCH")

    # --- Pricing placeholders (USD per 1M tokens). Fill from the Google pricing page. ---
    price_input_text: float = Field(0.0, alias="PRICE_INPUT_TEXT_PER_M")
    price_input_audio: float = Field(0.0, alias="PRICE_INPUT_AUDIO_PER_M")
    price_output_text: float = Field(0.0, alias="PRICE_OUTPUT_TEXT_PER_M")
    price_output_audio: float = Field(0.0, alias="PRICE_OUTPUT_AUDIO_PER_M")

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
