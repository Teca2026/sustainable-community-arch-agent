"""Interactive local CLI for testing with a Gemini API key, persistent SQLite sessions, and HITL."""

from __future__ import annotations

import asyncio
import sys
import uuid
from typing import Any

from google.adk.runners import Runner
from google.genai import types

from eco_arch_agent.agent import app
from eco_arch_agent.config import get_settings
from eco_arch_agent.memory.session_store import build_memory_service, build_session_service
from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.security.secrets import SecretConfigurationError, SecretProvider

logger = get_logger(__name__)


def _extract_confirmation_requests(event: Any) -> list[dict[str, Any]]:
    """Detect ADK Human-in-the-Loop ``adk_request_confirmation`` function calls in an event."""
    requests: list[dict[str, Any]] = []
    content = getattr(event, "content", None)
    for part in getattr(content, "parts", None) or []:
        fc = getattr(part, "function_call", None)
        if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
            requests.append(
                {
                    "id": getattr(fc, "id", ""),
                    "args": dict(getattr(fc, "args", None) or {}),
                }
            )
    return requests


def _extract_text_parts(event: Any) -> list[str]:
    texts: list[str] = []
    content = getattr(event, "content", None)
    for part in getattr(content, "parts", None) or []:
        text = getattr(part, "text", None)
        if isinstance(text, str) and text.strip():
            texts.append(text.strip())
    return texts


async def run_interactive_cli(
    *,
    user_id: str = "architect_local",
    session_id: str | None = None,
) -> None:
    """Start a persistent multi-turn CLI session with explicit HITL confirmation support."""
    settings = get_settings()
    secret_provider = SecretProvider(
        gcp_project_id=settings.gcp_project_id,
        use_secret_manager=settings.use_secret_manager,
    )
    try:
        secret_provider.ensure_gemini_api_key()
    except SecretConfigurationError as exc:
        logger.error("cli_startup_missing_secret", error=str(exc))
        sys.stderr.write(f"\nConfiguration error: {exc}\n")
        return

    session_service = build_session_service(settings)
    memory_service = build_memory_service(settings)
    runner = Runner(
        app=app,
        session_service=session_service,
        memory_service=memory_service,
    )

    active_session_id = session_id or f"session_{uuid.uuid4().hex[:8]}"
    existing = await session_service.get_session(
        app_name=app.name,
        user_id=user_id,
        session_id=active_session_id,
    )
    if existing is None:
        await session_service.create_session(
            app_name=app.name,
            user_id=user_id,
            session_id=active_session_id,
        )

    sys.stdout.write(
        "\n=================================================================\n"
        " Sustainable Community Architecture Agent (Local Gemini API CLI)\n"
        f" Session ID: {active_session_id} (persisted to SQLite)\n"
        " Type 'exit' or 'quit' to stop.\n"
        "=================================================================\n"
    )

    try:
        while True:
            try:
                user_text = input("\nArchitect > ").strip()
            except EOFError:
                break

            if not user_text:
                continue
            if user_text.lower() in {"exit", "quit"}:
                break

            next_message: types.Content | None = types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_text)],
            )

            while next_message is not None:
                pending_confirmations: list[dict[str, Any]] = []
                async for event in runner.run_async(
                    user_id=user_id,
                    session_id=active_session_id,
                    new_message=next_message,
                ):
                    pending_confirmations.extend(_extract_confirmation_requests(event))
                    for text in _extract_text_parts(event):
                        author = getattr(event, "author", "agent")
                        sys.stdout.write(f"\n[{author}]\n{text}\n")

                if not pending_confirmations:
                    next_message = None
                    continue

                # Human-in-the-Loop confirmation prompt before executing high-stakes tool
                confirmation_parts = []
                for req in pending_confirmations:
                    sys.stdout.write(
                        "\n[HUMAN-IN-THE-LOOP APPROVAL REQUIRED]\n"
                        f"Pending high-stakes action details: {req['args']}\n"
                    )
                    decision = input("Approve and execute this action? [y/N] > ").strip().lower()
                    approved = decision in {"y", "yes"}
                    logger.info(
                        "hitl_decision_recorded",
                        session_id=active_session_id,
                        confirmation_id=req["id"],
                        approved=approved,
                    )
                    confirmation_parts.append(
                        types.Part(
                            function_response=types.FunctionResponse(
                                id=req["id"],
                                name="adk_request_confirmation",
                                response={"confirmed": approved},
                            )
                        )
                    )

                next_message = types.Content(role="user", parts=confirmation_parts)
    finally:
        await runner.close()


def main() -> None:
    """Console script entrypoint (`eco-arch-cli`)."""
    asyncio.run(run_interactive_cli())


if __name__ == "__main__":
    main()
