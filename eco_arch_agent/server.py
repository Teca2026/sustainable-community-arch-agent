"""Production FastAPI application server for Cloud Run and local HTTP serving.

Wraps the ADK ``App`` and ``Runner`` with persistent sessions, async memory
consolidation, OpenTelemetry spans, explicit JSON schema inspection, and
dedicated Human-in-the-Loop confirmation endpoints.
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from google.adk.runners import Runner
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field

from eco_arch_agent.agent import app as adk_app
from eco_arch_agent.config import get_settings
from eco_arch_agent.memory.session_store import build_memory_service, build_session_service
from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.schemas.architecture import export_all_json_schemas

logger = get_logger(__name__)


class ChatRequest(BaseModel):
    """HTTP request payload for running a conversational turn."""

    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(default="architect_api_user", min_length=1, max_length=128)
    session_id: str | None = Field(default=None, max_length=128)
    message: str = Field(..., min_length=1, max_length=8000)


class ConfirmActionRequest(BaseModel):
    """HTTP request payload for approving or rejecting a paused HITL tool confirmation."""

    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(..., min_length=1, max_length=128)
    session_id: str = Field(..., min_length=1, max_length=128)
    confirmation_call_id: str = Field(..., min_length=1, max_length=256)
    approved: bool


class ChatResponse(BaseModel):
    """Structured HTTP response including any pending HITL confirmation requests."""

    session_id: str
    responses: list[dict[str, str]]
    confirmation_required: bool = False
    pending_confirmations: list[dict[str, Any]] = Field(default_factory=list)


_RUNNER: Runner | None = None
_SESSION_SERVICE: Any = None


@asynccontextmanager
async def _lifespan(_api: FastAPI):
    global _RUNNER, _SESSION_SERVICE
    settings = get_settings()
    _SESSION_SERVICE = build_session_service(settings)
    memory_service = build_memory_service(settings)
    _RUNNER = Runner(
        app=adk_app,
        session_service=_SESSION_SERVICE,
        memory_service=memory_service,
    )
    logger.info("fastapi_server_started", app_name=adk_app.name)
    try:
        yield
    finally:
        if _RUNNER is not None:
            await _RUNNER.close()
        logger.info("fastapi_server_stopped", app_name=adk_app.name)


fastapi_app = FastAPI(
    title="Sustainable Community Architecture Agent API",
    version="0.1.0",
    description=(
        "Google ADK multi-agent API for early-stage sustainable community building "
        "feasibility design with HITL confirmation, PII scrubbing, and OpenTelemetry."
    ),
    lifespan=_lifespan,
)


async def _execute_runner_turn(
    *,
    user_id: str,
    session_id: str,
    content: types.Content,
) -> ChatResponse:
    if _RUNNER is None or _SESSION_SERVICE is None:
        raise HTTPException(status_code=503, detail="Agent runner is not initialized.")

    existing = await _SESSION_SERVICE.get_session(
        app_name=adk_app.name,
        user_id=user_id,
        session_id=session_id,
    )
    if existing is None:
        await _SESSION_SERVICE.create_session(
            app_name=adk_app.name,
            user_id=user_id,
            session_id=session_id,
        )

    responses: list[dict[str, str]] = []
    pending_confirmations: list[dict[str, Any]] = []

    async for event in _RUNNER.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=content,
    ):
        ev_content = getattr(event, "content", None)
        author = str(getattr(event, "author", "agent"))
        for part in getattr(ev_content, "parts", None) or []:
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
                pending_confirmations.append(
                    {
                        "confirmation_call_id": getattr(fc, "id", ""),
                        "args": dict(getattr(fc, "args", None) or {}),
                    }
                )
            text = getattr(part, "text", None)
            if isinstance(text, str) and text.strip():
                responses.append({"author": author, "text": text.strip()})

    return ChatResponse(
        session_id=session_id,
        responses=responses,
        confirmation_required=bool(pending_confirmations),
        pending_confirmations=pending_confirmations,
    )


@fastapi_app.get("/healthz")
async def health_check() -> dict[str, str]:
    """Liveness and readiness probe for Cloud Run and local monitoring."""
    return {"status": "ok", "app": adk_app.name}


@fastapi_app.get("/schemas")
async def list_json_schemas() -> dict[str, Any]:
    """Expose formal JSON Schemas for all strict tool inputs and outputs."""
    return export_all_json_schemas()


@fastapi_app.post("/api/v1/chat", response_model=ChatResponse)
async def chat_turn(request: ChatRequest) -> ChatResponse:
    """Execute one conversational turn with persistent session state."""
    session_id = request.session_id or f"sess_{uuid.uuid4().hex[:10]}"
    content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=request.message)],
    )
    return await _execute_runner_turn(
        user_id=request.user_id,
        session_id=session_id,
        content=content,
    )


@fastapi_app.post("/api/v1/confirm", response_model=ChatResponse)
async def confirm_hitl_action(request: ConfirmActionRequest) -> ChatResponse:
    """Resume a paused Human-in-the-Loop confirmation with explicit architect approval."""
    logger.info(
        "api_hitl_confirmation_received",
        session_id=request.session_id,
        confirmation_call_id=request.confirmation_call_id,
        approved=request.approved,
    )
    content = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=request.confirmation_call_id,
                    name="adk_request_confirmation",
                    response={"confirmed": request.approved},
                )
            )
        ],
    )
    return await _execute_runner_turn(
        user_id=request.user_id,
        session_id=request.session_id,
        content=content,
    )
