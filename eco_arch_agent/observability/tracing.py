"""OpenTelemetry distributed tracing setup for local, OTLP, and Google Cloud Trace."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

_TRACING_INITIALIZED = False

try:
    from opentelemetry import trace  # type: ignore[import-untyped]
    from opentelemetry.sdk.resources import Resource  # type: ignore[import-untyped]
    from opentelemetry.sdk.trace import TracerProvider  # type: ignore[import-untyped]
    from opentelemetry.sdk.trace.export import (  # type: ignore[import-untyped]
        BatchSpanProcessor,
        ConsoleSpanExporter,
        SimpleSpanProcessor,
    )

    _HAS_OTEL = True
except ImportError:  # pragma: no cover - lightweight fallback when otel isn't installed
    trace = None
    Resource = None
    TracerProvider = None
    BatchSpanProcessor = None
    ConsoleSpanExporter = None
    SimpleSpanProcessor = None
    _HAS_OTEL = False


class _NoOpSpan:
    """No-op span used only when OpenTelemetry SDK is unavailable in minimal envs."""

    def set_attribute(self, _key: str, _value: Any) -> None:
        return None

    def record_exception(self, _exc: Exception) -> None:
        return None

    def end(self) -> None:
        return None

    def __enter__(self) -> _NoOpSpan:
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


class _NoOpTracer:
    @contextmanager
    def start_as_current_span(self, _name: str, **_kwargs: Any) -> Iterator[_NoOpSpan]:
        yield _NoOpSpan()

    def start_span(self, _name: str, **_kwargs: Any) -> _NoOpSpan:
        return _NoOpSpan()


def configure_tracing(
    *,
    service_name: str = "sustainable-community-arch-agent",
    enabled: bool = True,
    otlp_endpoint: str | None = None,
    gcp_project_id: str | None = None,
    console_export: bool = False,
) -> None:
    """Initialize OpenTelemetry TracerProvider and span exporters.

    Automatically wires:
    - OTLP HTTP exporter when ``OTEL_EXPORTER_OTLP_ENDPOINT`` is provided.
    - Google Cloud Trace exporter when ``GCP_PROJECT_ID`` and ``opentelemetry-exporter-gcp-trace``
      are available.
    - Console exporter when ``console_export=True`` for local debugging.
    """
    global _TRACING_INITIALIZED
    if _TRACING_INITIALIZED or not enabled or not _HAS_OTEL:
        return

    resource = Resource.create(
        {
            "service.name": service_name,
            "service.version": "0.1.0",
            "agent.framework": "google-adk",
        }
    )
    provider = TracerProvider(resource=resource)

    if otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # type: ignore[import-untyped]
                OTLPSpanExporter,
            )

            provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint))
            )
        except ImportError:
            pass

    if gcp_project_id:
        try:
            from opentelemetry.exporter.cloud_trace import (  # type: ignore[import-untyped]
                CloudTraceSpanExporter,
            )

            provider.add_span_processor(
                BatchSpanProcessor(CloudTraceSpanExporter(project_id=gcp_project_id))
            )
        except ImportError:
            pass

    if console_export and ConsoleSpanExporter is not None and SimpleSpanProcessor is not None:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    _TRACING_INITIALIZED = True


def get_tracer(name: str = "eco_arch_agent") -> Any:
    """Return an OpenTelemetry tracer (or safe no-op tracer if SDK is absent)."""
    if not _HAS_OTEL or trace is None:
        return _NoOpTracer()
    return trace.get_tracer(name)


def current_trace_context() -> dict[str, str]:
    """Return hex ``trace_id`` and ``span_id`` for the active OpenTelemetry span."""
    if not _HAS_OTEL or trace is None:
        return {"trace_id": "", "span_id": ""}
    span = trace.get_current_span()
    span_ctx = span.get_span_context() if span is not None else None
    if span_ctx is None or not getattr(span_ctx, "is_valid", False):
        return {"trace_id": "", "span_id": ""}
    return {
        "trace_id": format(span_ctx.trace_id, "032x"),
        "span_id": format(span_ctx.span_id, "016x"),
    }
