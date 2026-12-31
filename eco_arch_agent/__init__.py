"""Sustainable Community Architecture Multi-Agent System (Google ADK)."""

try:
    from . import agent  # noqa: F401
except ImportError:  # pragma: no cover - allows running lightweight unit tests without ADK
    agent = None  # type: ignore[assignment]

__all__ = ["agent"]
