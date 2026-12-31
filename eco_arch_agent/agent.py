"""ADK application entry module exporting ``root_agent`` and ``app``.

Discovered automatically by ``adk web .``, ``adk run eco_arch_agent``, and
``adk eval eco_arch_agent ...``. Wires together:
- Secure secret loading (Secret Manager / local ``GEMINI_API_KEY``)
- Structured JSON logging & OpenTelemetry distributed tracing
- Multi-agent orchestration (Coordinator -> Sequential -> Parallel + Loop + Publisher)
- Strategic model routing (Gemini Flash vs. Gemini Pro)
- History compaction via ADK ``EventsCompactionConfig`` + ``LlmEventSummarizer``
- Resumability for Human-in-the-Loop ``FunctionTool(require_confirmation=True)``
- Global ADK plugins: PII redaction, policy guardrails, intent/outcome observability,
  non-blocking async memory consolidation, and built-in Reflect-and-Retry resilience.
"""

from __future__ import annotations

from typing import Any

from google.adk.apps import App, ResumabilityConfig
from google.adk.apps.app import EventsCompactionConfig
from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
from google.adk.plugins import ReflectAndRetryToolPlugin

from eco_arch_agent.agents.factory import create_coordinator_agent
from eco_arch_agent.config import AppSettings, ModelRouter, ModelTier, get_settings
from eco_arch_agent.memory.async_memory import AsyncMemoryConsolidator
from eco_arch_agent.observability.logging import configure_structured_logging, get_logger
from eco_arch_agent.observability.tracing import configure_tracing
from eco_arch_agent.plugins import (
    AsyncMemoryPlugin,
    ObservabilityPlugin,
    PIIRedactionPlugin,
    PolicyGuardrailPlugin,
)
from eco_arch_agent.security.pii_redactor import PIIRedactor
from eco_arch_agent.security.secrets import SecretConfigurationError, SecretProvider


def _build_compaction_config(
    settings: AppSettings,
    router: ModelRouter,
) -> EventsCompactionConfig:
    """Create an ADK EventsCompactionConfig compatible across ADK 1.x and 2.x schemas."""
    summarizer = LlmEventSummarizer(llm=router.build_adk_model(ModelTier.COMPACTION))
    supported_fields = set(getattr(EventsCompactionConfig, "model_fields", {}).keys())

    kwargs: dict[str, Any] = {
        "compaction_interval": settings.compaction_interval,
        "overlap_size": settings.compaction_overlap,
        "summarizer": summarizer,
    }
    if "token_threshold" in supported_fields and "event_retention_size" in supported_fields:
        kwargs["token_threshold"] = settings.compaction_token_threshold
        kwargs["event_retention_size"] = settings.compaction_retention_events

    return EventsCompactionConfig(**kwargs)


def create_adk_app(
    settings: AppSettings | None = None,
    *,
    require_api_key: bool = False,
) -> tuple[App, Any, AsyncMemoryConsolidator]:
    """Assemble and return the fully configured ADK ``App``, ``root_agent``, and consolidator."""
    cfg = settings or get_settings()
    cfg.ensure_local_directories()

    redactor = PIIRedactor(
        gcp_project_id=cfg.gcp_project_id,
        use_cloud_dlp=cfg.use_cloud_dlp,
    )
    configure_tracing(
        service_name="sustainable-community-arch-agent",
        enabled=cfg.otel_enabled,
        otlp_endpoint=cfg.otlp_endpoint,
        gcp_project_id=cfg.gcp_project_id,
        console_export=cfg.otel_console_export,
    )
    configure_structured_logging(log_level=cfg.log_level, redactor=redactor)
    logger = get_logger(__name__)

    secret_provider = SecretProvider(
        gcp_project_id=cfg.gcp_project_id,
        use_secret_manager=cfg.use_secret_manager,
    )
    try:
        secret_provider.ensure_gemini_api_key()
    except SecretConfigurationError as exc:
        if require_api_key:
            raise
        logger.warning(
            "gemini_api_key_not_configured_at_import",
            detail=str(exc),
        )

    router = ModelRouter(cfg)
    consolidator = AsyncMemoryConsolidator(
        db_path=cfg.memory_db_path,
        redactor=redactor,
    )
    built_root_agent = create_coordinator_agent(router)

    plugins = [
        PIIRedactionPlugin(redactor=redactor),
        PolicyGuardrailPlugin(),
        ObservabilityPlugin(redactor=redactor),
        AsyncMemoryPlugin(consolidator=consolidator),
        ReflectAndRetryToolPlugin(max_retries=2),
    ]

    built_app = App(
        name=cfg.app_name,
        root_agent=built_root_agent,
        plugins=plugins,
        events_compaction_config=_build_compaction_config(cfg, router),
        resumability_config=ResumabilityConfig(is_resumable=True),
    )

    logger.info(
        "adk_app_initialized",
        app_name=cfg.app_name,
        fast_model=router.resolve_model_name(ModelTier.FAST),
        reasoning_model=router.resolve_model_name(ModelTier.REASONING),
        compaction_model=router.resolve_model_name(ModelTier.COMPACTION),
        plugin_count=len(plugins),
    )
    return built_app, built_root_agent, consolidator


app, root_agent, memory_consolidator = create_adk_app(require_api_key=False)
