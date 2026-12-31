"""ADK plugin that offloads session memory consolidation to non-blocking async tasks."""

from __future__ import annotations

import asyncio
from typing import Any

from eco_arch_agent.memory.async_memory import AsyncMemoryConsolidator
from eco_arch_agent.observability.logging import get_logger

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


logger = get_logger(__name__)


class AsyncMemoryPlugin(BasePlugin):
    """Schedules background memory consolidation after each run without blocking the user."""

    def __init__(
        self,
        consolidator: AsyncMemoryConsolidator,
        *,
        name: str = "async_memory_plugin",
    ) -> None:
        super().__init__(name=name)
        self.consolidator = consolidator

    async def after_run_callback(self, *, invocation_context: Any) -> None:
        """Fire-and-forget async memory consolidation after the user turn finishes."""
        session = getattr(invocation_context, "session", None)
        if session is None:
            return None

        memory_service = getattr(invocation_context, "memory_service", None)
        self.consolidator.schedule_session_consolidation(
            session=session,
            adk_memory_service=memory_service,
        )
        return None

    async def close(self) -> None:
        """Flush any in-flight background memory consolidation tasks on runner shutdown."""
        try:
            await asyncio.wait_for(self.consolidator.wait_for_pending(), timeout=4.0)
        except TimeoutError:
            logger.warning("async_memory_close_timeout")
