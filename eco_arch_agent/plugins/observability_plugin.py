"""ADK plugin for distributed OpenTelemetry tracing and Intent-vs-Outcome structured logging."""

from __future__ import annotations

import time
from typing import Any

from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.observability.tracing import get_tracer
from eco_arch_agent.security.pii_redactor import PIIRedactor

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


logger = get_logger(__name__)


class ObservabilityPlugin(BasePlugin):
    """Records OpenTelemetry spans and paired Intent vs. Outcome structured JSON logs.

    For every agent turn and tool invocation:
    1. ``before_*`` emits an explicit ``phase="intent"`` event capturing what the
       agent intends to execute (agent/tool name, sanitized arguments, target goal)
       and opens an OpenTelemetry span.
    2. ``after_*`` or ``on_*_error`` emits a matching ``phase="outcome"`` event
       capturing actual status, elapsed latency, and sanitized outcome summary,
       then closes the span.
    """

    def __init__(
        self,
        redactor: PIIRedactor | None = None,
        *,
        name: str = "observability_plugin",
    ) -> None:
        super().__init__(name=name)
        self.redactor = redactor or PIIRedactor()
        self.tracer = get_tracer("eco_arch_agent.plugin")
        self._active_tool_runs: dict[str, tuple[float, Any]] = {}
        self._active_agent_runs: dict[str, tuple[float, Any]] = {}
        self._active_invocations: dict[str, tuple[float, Any]] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def _record_event(self, event_name: str, **fields: Any) -> None:
        sanitized = self.redactor.redact_value(fields)
        self.audit_trail.append({"event": event_name, **sanitized})
        # Bound in-memory audit buffer for long-running servers
        if len(self.audit_trail) > 500:
            self.audit_trail = self.audit_trail[-250:]
        logger.info(event_name, **sanitized)

    async def before_run_callback(self, *, invocation_context: Any) -> None:
        invocation_id = getattr(invocation_context, "invocation_id", "unknown")
        session_id = getattr(getattr(invocation_context, "session", None), "id", "unknown")
        user_id = getattr(getattr(invocation_context, "session", None), "user_id", "unknown")
        span = self.tracer.start_span("eco_arch.invocation")
        span.set_attribute("invocation.id", invocation_id)
        span.set_attribute("session.id", session_id)
        span.set_attribute("user.id", user_id)
        self._active_invocations[invocation_id] = (time.perf_counter(), span)
        self._record_event(
            "run_intent",
            phase="intent",
            invocation_id=invocation_id,
            session_id=session_id,
            intended_action="execute_eco_arch_workflow",
        )
        return None

    async def after_run_callback(self, *, invocation_context: Any) -> None:
        invocation_id = getattr(invocation_context, "invocation_id", "unknown")
        session_id = getattr(getattr(invocation_context, "session", None), "id", "unknown")
        started, span = self._active_invocations.pop(invocation_id, (time.perf_counter(), None))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        if span is not None:
            span.set_attribute("invocation.latency_ms", latency_ms)
            span.end()
        self._record_event(
            "run_outcome",
            phase="outcome",
            invocation_id=invocation_id,
            session_id=session_id,
            status="completed",
            latency_ms=latency_ms,
        )
        return None

    async def before_agent_callback(
        self,
        *,
        agent: Any,
        callback_context: Any,
    ) -> None:
        agent_name = getattr(agent, "name", "unknown_agent")
        invocation_id = getattr(callback_context, "invocation_id", "unknown")
        key = f"{invocation_id}:{agent_name}"
        span = self.tracer.start_span(f"agent.{agent_name}")
        span.set_attribute("agent.name", agent_name)
        span.set_attribute("invocation.id", invocation_id)
        self._active_agent_runs[key] = (time.perf_counter(), span)
        self._record_event(
            "agent_intent",
            phase="intent",
            agent_name=agent_name,
            invocation_id=invocation_id,
            intended_action=f"invoke_agent:{agent_name}",
        )
        return None

    async def after_agent_callback(
        self,
        *,
        agent: Any,
        callback_context: Any,
    ) -> None:
        agent_name = getattr(agent, "name", "unknown_agent")
        invocation_id = getattr(callback_context, "invocation_id", "unknown")
        key = f"{invocation_id}:{agent_name}"
        started, span = self._active_agent_runs.pop(key, (time.perf_counter(), None))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        if span is not None:
            span.set_attribute("agent.latency_ms", latency_ms)
            span.end()
        self._record_event(
            "agent_outcome",
            phase="outcome",
            agent_name=agent_name,
            invocation_id=invocation_id,
            status="completed",
            latency_ms=latency_ms,
        )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> None:
        tool_name = getattr(tool, "name", str(tool))
        agent_name = getattr(tool_context, "agent_name", "unknown_agent")
        key = f"{agent_name}:{tool_name}"
        span = self.tracer.start_span(f"tool.{tool_name}")
        span.set_attribute("tool.name", tool_name)
        span.set_attribute("agent.name", agent_name)
        self._active_tool_runs[key] = (time.perf_counter(), span)
        self._record_event(
            "tool_intent",
            phase="intent",
            agent_name=agent_name,
            tool_name=tool_name,
            intended_args=tool_args,
        )
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> None:
        tool_name = getattr(tool, "name", str(tool))
        agent_name = getattr(tool_context, "agent_name", "unknown_agent")
        key = f"{agent_name}:{tool_name}"
        started, span = self._active_tool_runs.pop(key, (time.perf_counter(), None))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        outcome_status = result.get("status", "success") if isinstance(result, dict) else "success"
        if span is not None:
            span.set_attribute("tool.status", outcome_status)
            span.set_attribute("tool.latency_ms", latency_ms)
            span.end()
        self._record_event(
            "tool_outcome",
            phase="outcome",
            agent_name=agent_name,
            tool_name=tool_name,
            status=outcome_status,
            latency_ms=latency_ms,
            outcome_summary=result if isinstance(result, dict) else str(result)[:300],
        )
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        error: Exception,
    ) -> dict[str, Any]:
        """Log unhandled tool exceptions as outcomes and return guided recovery to the LLM."""
        tool_name = getattr(tool, "name", str(tool))
        agent_name = getattr(tool_context, "agent_name", "unknown_agent")
        key = f"{agent_name}:{tool_name}"
        started, span = self._active_tool_runs.pop(key, (time.perf_counter(), None))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        if span is not None:
            span.record_exception(error)
            span.set_attribute("tool.status", "error")
            span.end()
        self._record_event(
            "tool_outcome",
            phase="outcome",
            agent_name=agent_name,
            tool_name=tool_name,
            status="error",
            latency_ms=latency_ms,
            error_type=type(error).__name__,
            error_message=str(error),
        )
        return {
            "status": "error",
            "error_code": "UNHANDLED_TOOL_EXCEPTION",
            "message": f"Tool '{tool_name}' encountered an unexpected error: {error}",
            "recovery_instructions": (
                "Verify all parameter names, units, and numeric bounds for this tool, "
                "adjust invalid inputs, and retry."
            ),
        }
