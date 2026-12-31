"""Structured JSON logging with trace correlation and automatic PII scrubbing.

Uses ``structlog`` when installed (standard runtime dependency) with a built-in
stdlib JSON logger fallback so structured JSON logs remain guaranteed in every
environment without ever falling back to raw ``print()`` calls.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from eco_arch_agent.observability.tracing import current_trace_context
from eco_arch_agent.security.pii_redactor import PIIRedactor

_REDACTOR = PIIRedactor()
_CONFIGURED = False

try:
    import structlog  # type: ignore[import-untyped]

    _HAS_STRUCTLOG = True
except ImportError:  # pragma: no cover - fallback for stdlib-only checks
    structlog = None
    _HAS_STRUCTLOG = False


def _inject_trace_context(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    trace_ctx = current_trace_context()
    if trace_ctx["trace_id"]:
        event_dict.setdefault("trace_id", trace_ctx["trace_id"])
    if trace_ctx["span_id"]:
        event_dict.setdefault("span_id", trace_ctx["span_id"])
    return event_dict


def _redact_event_dict(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    return _REDACTOR.redact_value(event_dict)


class _StdlibJSONFormatter(logging.Formatter):
    """Fallback structured JSON formatter compatible with Cloud Logging."""

    def format(self, record: logging.LogRecord) -> str:
        trace_ctx = current_trace_context()
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        if trace_ctx["trace_id"]:
            payload["trace_id"] = trace_ctx["trace_id"]
        if trace_ctx["span_id"]:
            payload["span_id"] = trace_ctx["span_id"]
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(extra_fields)
        return json.dumps(_REDACTOR.redact_value(payload), default=str)


class _StdlibStructuredAdapter:
    """Thin structlog-compatible adapter over stdlib logging."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def _emit(self, level: int, event: str, **kwargs: Any) -> None:
        self._logger.log(level, event, extra={"structured_fields": kwargs})

    def info(self, event: str, **kwargs: Any) -> None:
        self._emit(logging.INFO, event, **kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        self._emit(logging.WARNING, event, **kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        self._emit(logging.ERROR, event, **kwargs)

    def debug(self, event: str, **kwargs: Any) -> None:
        self._emit(logging.DEBUG, event, **kwargs)


def configure_structured_logging(
    *,
    log_level: str = "INFO",
    redactor: PIIRedactor | None = None,
) -> None:
    """Configure process-wide structured JSON logging with PII scrubbing."""
    global _CONFIGURED, _REDACTOR
    if redactor is not None:
        _REDACTOR = redactor

    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    if _HAS_STRUCTLOG and structlog is not None:
        logging.basicConfig(
            format="%(message)s",
            stream=sys.stdout,
            level=numeric_level,
            force=True,
        )
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.stdlib.add_log_level,
                structlog.stdlib.add_logger_name,
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                _inject_trace_context,
                _redact_event_dict,
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
            logger_factory=structlog.stdlib.LoggerFactory(),
            cache_logger_on_first_use=True,
        )
    else:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_StdlibJSONFormatter())
        root_logger.handlers = [handler]

    _CONFIGURED = True


def get_logger(name: str) -> Any:
    """Return a structured JSON logger bound to ``name``."""
    if not _CONFIGURED:
        configure_structured_logging()
    if _HAS_STRUCTLOG and structlog is not None:
        return structlog.get_logger(name)
    return _StdlibStructuredAdapter(logging.getLogger(name))
