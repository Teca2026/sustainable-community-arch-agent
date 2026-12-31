"""Factories for persistent ADK SessionService and MemoryService backends.

Defaults to local SQLite persistence via ADK ``DatabaseSessionService`` (using the
required ``sqlite+aiosqlite`` async driver) for local Gemini API Key development,
and automatically switches to Vertex AI managed sessions & Memory Bank when deployed
to Google Cloud with ``GCP_PROJECT_ID`` and ``ECO_ARCH_AGENT_ENGINE_ID``.
"""

from __future__ import annotations

from typing import Any

from eco_arch_agent.config import AppSettings, get_settings
from eco_arch_agent.observability.logging import get_logger

logger = get_logger(__name__)


def build_session_service(settings: AppSettings | None = None) -> Any:
    """Create a persistent ADK SessionService (Vertex AI in GCP or SQLite DatabaseSessionService locally)."""
    cfg = settings or get_settings()
    cfg.ensure_local_directories()

    if cfg.gcp_project_id and cfg.agent_engine_id:
        from google.adk.sessions import VertexAiSessionService

        logger.info(
            "session_service_initialized",
            backend="vertex_ai_session_service",
            project_id=cfg.gcp_project_id,
            location=cfg.gcp_location,
        )
        return VertexAiSessionService(
            project=cfg.gcp_project_id,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )

    from google.adk.sessions import DatabaseSessionService

    logger.info(
        "session_service_initialized",
        backend="database_session_service",
        db_url=cfg.session_db_url.split("://")[0] + "://[configured]",
    )
    return DatabaseSessionService(db_url=cfg.session_db_url)


def build_memory_service(settings: AppSettings | None = None) -> Any:
    """Create an ADK MemoryService (Vertex AI Memory Bank in GCP or local service)."""
    cfg = settings or get_settings()
    cfg.ensure_local_directories()

    if cfg.gcp_project_id and cfg.agent_engine_id:
        from google.adk.memory import VertexAiMemoryBankService

        logger.info(
            "memory_service_initialized",
            backend="vertex_ai_memory_bank",
            project_id=cfg.gcp_project_id,
        )
        return VertexAiMemoryBankService(
            project=cfg.gcp_project_id,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )

    from google.adk.memory import InMemoryMemoryService

    logger.info(
        "memory_service_initialized",
        backend="in_memory_with_sqlite_async_consolidator",
    )
    return InMemoryMemoryService()
