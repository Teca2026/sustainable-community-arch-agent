"""ADK plugin that actively scrubs PII from user messages, tool results, and model responses."""

from __future__ import annotations

from typing import Any

from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.security.pii_redactor import PIIRedactor

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


logger = get_logger(__name__)


class PIIRedactionPlugin(BasePlugin):
    """Global ADK plugin scrubbing PII before text enters sessions, logs, or memory."""

    def __init__(
        self,
        redactor: PIIRedactor | None = None,
        *,
        name: str = "pii_redaction_plugin",
    ) -> None:
        super().__init__(name=name)
        self.redactor = redactor or PIIRedactor()

    def _scrub_content(self, content: Any) -> tuple[Any, dict[str, int]]:
        """Scrub text parts on a google.genai.types.Content-like object."""
        if content is None or not getattr(content, "parts", None):
            return content, {}

        total_counts: dict[str, int] = {}
        changed = False
        new_parts = []
        for part in content.parts:
            text = getattr(part, "text", None)
            if isinstance(text, str) and text:
                res = self.redactor.redact_text(text)
                if res.had_pii:
                    changed = True
                    for k, v in res.redactions_applied.items():
                        total_counts[k] = total_counts.get(k, 0) + v
                    try:
                        from google.genai import types

                        new_parts.append(types.Part.from_text(text=res.redacted_text))
                    except ImportError:  # pragma: no cover
                        part.text = res.redacted_text
                        new_parts.append(part)
                    continue
            new_parts.append(part)

        if not changed:
            return content, {}

        try:
            from google.genai import types

            return types.Content(role=content.role, parts=new_parts), total_counts
        except ImportError:  # pragma: no cover
            content.parts = new_parts
            return content, total_counts

    async def on_user_message_callback(
        self,
        *,
        invocation_context: Any,
        user_message: Any,
    ) -> Any:
        """Scrub PII from raw user input before any agent or session event stores it."""
        scrubbed, counts = self._scrub_content(user_message)
        if counts:
            session_id = getattr(getattr(invocation_context, "session", None), "id", "unknown")
            logger.info(
                "pii_scrubbed_user_message",
                session_id=session_id,
                redactions=counts,
                engine="cloud_dlp+regex" if self.redactor.use_cloud_dlp else "regex",
            )
            return scrubbed
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Ensure tool outputs never re-introduce unredacted PII into session state."""
        if not isinstance(result, dict):
            return None
        scrubbed = self.redactor.redact_value(result)
        if scrubbed != result:
            logger.info(
                "pii_scrubbed_tool_output",
                tool_name=getattr(tool, "name", str(tool)),
            )
            return scrubbed
        return None
