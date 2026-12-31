"""Application configuration and strategic Gemini model routing.

Centralizes runtime configuration for local Gemini API Key development and
optional Google Cloud / Vertex AI deployment, plus deterministic model routing
between fast (Flash) and deep-reasoning (Pro) model tiers.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - python-dotenv optional in minimal test envs
    pass


class ModelTier(str, Enum):
    """Logical routing tiers for workload-appropriate Gemini model selection."""

    FAST = "fast"  # Climate lookups, spatial math, RAG formatting, brief publishing
    REASONING = "reasoning"  # Coordinator triage, closed-loop trade-offs, critic self-eval
    COMPACTION = "compaction"  # Low-cost sliding-window / token-threshold event summarization


@dataclass(frozen=True)
class AppSettings:
    """Strongly typed runtime settings loaded exclusively from environment variables."""

    app_name: str = "eco_arch_agent"
    fast_model: str = field(
        default_factory=lambda: os.getenv("ECO_ARCH_FAST_MODEL", "gemini-3.5-flash-lite")
    )
    reasoning_model: str = field(
        default_factory=lambda: os.getenv("ECO_ARCH_REASONING_MODEL", "gemini-3.8-flash")
    )
    compaction_model: str = field(
        default_factory=lambda: os.getenv(
            "ECO_ARCH_COMPACTION_MODEL",
            os.getenv("ECO_ARCH_FAST_MODEL", "gemini-3.5-flash-lite"),
        )
    )

    # Persistent storage
    session_db_url: str = field(
        default_factory=lambda: os.getenv(
            "ECO_ARCH_SESSION_DB_URL",
            f"sqlite+aiosqlite:///{(Path('./data/sessions.db').resolve())}",
        )
    )
    memory_db_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("ECO_ARCH_MEMORY_DB_PATH", "./data/memory_and_vectors.db")
        )
    )
    export_dir: Path = field(
        default_factory=lambda: Path(os.getenv("ECO_ARCH_EXPORT_DIR", "./exports"))
    )

    # Context compaction thresholds
    compaction_token_threshold: int = field(
        default_factory=lambda: int(os.getenv("ECO_ARCH_COMPACTION_TOKEN_THRESHOLD", "24000"))
    )
    compaction_retention_events: int = field(
        default_factory=lambda: int(os.getenv("ECO_ARCH_COMPACTION_RETENTION_EVENTS", "6"))
    )
    compaction_interval: int = field(
        default_factory=lambda: int(os.getenv("ECO_ARCH_COMPACTION_INTERVAL", "6"))
    )
    compaction_overlap: int = field(
        default_factory=lambda: int(os.getenv("ECO_ARCH_COMPACTION_OVERLAP", "2"))
    )

    # Observability
    log_level: str = field(default_factory=lambda: os.getenv("ECO_ARCH_LOG_LEVEL", "INFO"))
    otel_enabled: bool = field(
        default_factory=lambda: os.getenv("ECO_ARCH_OTEL_ENABLED", "true").lower() == "true"
    )
    otel_console_export: bool = field(
        default_factory=lambda: os.getenv("ECO_ARCH_OTEL_CONSOLE_EXPORT", "false").lower()
        == "true"
    )
    otlp_endpoint: str | None = field(
        default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or None
    )

    # Optional Google Cloud integrations
    gcp_project_id: str | None = field(default_factory=lambda: os.getenv("GCP_PROJECT_ID") or None)
    gcp_location: str = field(default_factory=lambda: os.getenv("GCP_LOCATION", "us-central1"))
    use_secret_manager: bool = field(
        default_factory=lambda: os.getenv("ECO_ARCH_USE_SECRET_MANAGER", "false").lower() == "true"
    )
    use_cloud_dlp: bool = field(
        default_factory=lambda: os.getenv("ECO_ARCH_USE_CLOUD_DLP", "false").lower() == "true"
    )
    vertex_search_datastore_id: str | None = field(
        default_factory=lambda: os.getenv("ECO_ARCH_VERTEX_SEARCH_DATASTORE_ID") or None
    )
    agent_engine_id: str | None = field(
        default_factory=lambda: os.getenv("ECO_ARCH_AGENT_ENGINE_ID") or None
    )

    def ensure_local_directories(self) -> None:
        """Create local runtime directories for SQLite databases and brief exports."""
        self.memory_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        Path("./data").mkdir(parents=True, exist_ok=True)


class ModelRouter:
    """Routes each sub-agent or system task to the optimal Gemini model tier.

    Fast/high-throughput tasks (data lookups, spatial calculations, formatting,
    history summarization) route to Flash, while complex multi-constraint
    engineering trade-offs, self-evaluation critiques, and orchestration route to Pro.
    """

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_model_name(self, tier: ModelTier) -> str:
        """Return the configured Gemini model identifier for the given tier."""
        routing_table = {
            ModelTier.FAST: self.settings.fast_model,
            ModelTier.REASONING: self.settings.reasoning_model,
            ModelTier.COMPACTION: self.settings.compaction_model,
        }
        return routing_table[tier]

    def build_adk_model(self, tier: ModelTier):
        """Instantiate an ADK Gemini model wrapper with bounded retry options."""
        from google.adk.models import Gemini
        from google.genai import types

        model_name = self.resolve_model_name(tier)
        retry_options = types.HttpRetryOptions(
            attempts=3,
            initial_delay=1.0,
            max_delay=8.0,
            exp_base=2.0,
            http_status_codes=[429, 500, 503, 504],
        )
        return Gemini(model=model_name, retry_options=retry_options)

    def route_for_task_complexity(
        self,
        *,
        requires_multi_constraint_tradeoffs: bool,
        requires_self_evaluation: bool = False,
    ) -> ModelTier:
        """Select a routing tier dynamically from task complexity attributes."""
        if requires_multi_constraint_tradeoffs or requires_self_evaluation:
            return ModelTier.REASONING
        return ModelTier.FAST


_SETTINGS_SINGLETON: AppSettings | None = None


def get_settings() -> AppSettings:
    """Return cached application settings."""
    global _SETTINGS_SINGLETON
    if _SETTINGS_SINGLETON is None:
        _SETTINGS_SINGLETON = AppSettings()
    return _SETTINGS_SINGLETON


def reset_settings_cache() -> None:
    """Clear cached settings (used in tests when mutating environment variables)."""
    global _SETTINGS_SINGLETON
    _SETTINGS_SINGLETON = None
