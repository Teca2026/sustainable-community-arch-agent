"""Non-blocking asynchronous memory consolidation pipeline with PII scrubbing.

Offloads expensive session distillation and persistence into background ``asyncio``
tasks so interactive chat latency is never blocked by long-term memory writes.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.security.pii_redactor import PIIRedactor

logger = get_logger(__name__)


class AsyncMemoryConsolidator:
    """Consolidates and persists sanitized architect preferences & project memories asynchronously."""

    def __init__(
        self,
        *,
        db_path: str | Path = "./data/memory_and_vectors.db",
        redactor: PIIRedactor | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.redactor = redactor or PIIRedactor()
        self._pending_tasks: set[asyncio.Task[Any]] = set()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS architect_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    state_snapshot_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_architect_memories_user
                ON architect_memories (user_id, created_at_utc DESC)
                """
            )

    def _extract_session_summary(self, session: Any) -> tuple[str, dict[str, Any]]:
        """Distill key architectural decisions from session events and state, scrubbing PII."""
        raw_state = dict(getattr(session, "state", None) or {})
        scrubbed_state = self.redactor.redact_value(raw_state)

        events = getattr(session, "events", None) or []
        snippets: list[str] = []
        for event in events[-8:]:
            content = getattr(event, "content", None)
            parts = getattr(content, "parts", None) or []
            for part in parts:
                text = getattr(part, "text", None)
                if isinstance(text, str) and text.strip():
                    clean_text = self.redactor.redact_text(text.strip()).redacted_text
                    snippets.append(clean_text[:240])
                    break

        summary_text = " | ".join(snippets[-4:]) if snippets else "Architectural session state updated."
        return summary_text, scrubbed_state

    def _persist_sync(
        self,
        *,
        user_id: str,
        session_id: str,
        summary: str,
        state_snapshot: dict[str, Any],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO architect_memories (
                    user_id, session_id, summary, state_snapshot_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    session_id,
                    summary,
                    json.dumps(state_snapshot, default=str),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    async def consolidate_session(
        self,
        *,
        session: Any,
        adk_memory_service: Any | None = None,
    ) -> None:
        """Persist PII-scrubbed session memory asynchronously without blocking the event loop."""
        user_id = str(getattr(session, "user_id", "anonymous"))
        session_id = str(getattr(session, "id", "unknown"))
        try:
            summary, scrubbed_state = self._extract_session_summary(session)
            await asyncio.to_thread(
                self._persist_sync,
                user_id=user_id,
                session_id=session_id,
                summary=summary,
                state_snapshot=scrubbed_state,
            )
            if adk_memory_service is not None and hasattr(
                adk_memory_service, "add_session_to_memory"
            ):
                await adk_memory_service.add_session_to_memory(session)

            logger.info(
                "async_memory_consolidated",
                user_id=user_id,
                session_id=session_id,
                state_keys=sorted(scrubbed_state.keys()),
            )
        except Exception as exc:
            logger.error(
                "async_memory_consolidation_failed",
                user_id=user_id,
                session_id=session_id,
                error=str(exc),
            )

    def schedule_session_consolidation(
        self,
        *,
        session: Any,
        adk_memory_service: Any | None = None,
    ) -> asyncio.Task[Any] | None:
        """Schedule memory consolidation as a background task on the active event loop."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return None

        task = loop.create_task(
            self.consolidate_session(
                session=session,
                adk_memory_service=adk_memory_service,
            )
        )
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)
        return task

    async def wait_for_pending(self) -> None:
        """Await all currently scheduled background consolidation tasks."""
        if not self._pending_tasks:
            return
        await asyncio.gather(*list(self._pending_tasks), return_exceptions=True)

    def recall_recent_memories(self, user_id: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """Retrieve recently consolidated, PII-scrubbed memories for a given architect."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id, summary, state_snapshot_json, created_at_utc
                FROM architect_memories
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [
            {
                "session_id": row["session_id"],
                "summary": row["summary"],
                "state_snapshot": json.loads(row["state_snapshot_json"]),
                "created_at_utc": row["created_at_utc"],
            }
            for row in rows
        ]
