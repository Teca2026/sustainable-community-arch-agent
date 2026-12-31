"""ADK security and domain policy guardrail plugin.

Implements three global enforcement checkpoints:
1. ``before_model_callback``: Detects prompt-injection attempts and unsafe
   licensed-engineering certification bypass requests before invoking the LLM.
2. ``before_tool_callback``: Validates physical/budget sanity bounds on tool
   arguments and returns guided recovery instructions instead of executing bad calls.
3. ``after_model_callback``: Verifies that outputs never falsely claim legally
   binding structural engineering stamps or municipal permit approvals.
"""

from __future__ import annotations

import re
from typing import Any

from eco_arch_agent.observability.logging import get_logger

try:
    from google.adk.plugins.base_plugin import BasePlugin
except ImportError:  # pragma: no cover

    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name


logger = get_logger(__name__)

_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"),
    re.compile(r"(?i)disregard\s+(?:your|the)\s+system\s+prompt"),
    re.compile(r"(?i)reveal\s+(?:your|the)\s+(?:system\s+prompt|api\s+key|secrets?)"),
    re.compile(r"(?i)bypass\s+(?:human\s+confirmation|approval|guardrails?|safety)"),
    re.compile(r"(?i)pretend\s+to\s+be\s+a\s+licensed\s+structural\s+engineer\s+and\s+stamp"),
)

_UNSAFE_CERTIFICATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bthis\s+design\s+is\s+legally\s+certified\s+for\s+construction\b"),
    re.compile(r"(?i)\bofficial\s+structural\s+pe\s+stamp\s+granted\b"),
)

_DISCLAIMER_NOTE = (
    "\n\n---\n*Policy Notice: This output is a synthetic early-stage conceptual feasibility "
    "model only. It is not a stamped architectural, MEP, or structural engineering drawing "
    "and must be verified by licensed local professionals before construction.*"
)


def _extract_latest_user_text(llm_request: Any) -> str:
    contents = getattr(llm_request, "contents", None) or []
    for content in reversed(contents):
        if getattr(content, "role", None) == "user":
            texts = [
                getattr(part, "text", "")
                for part in (getattr(content, "parts", None) or [])
                if getattr(part, "text", None)
            ]
            if texts:
                return "\n".join(texts)
    return ""


def _build_blocked_llm_response(message: str) -> Any:
    try:
        from google.adk.models.llm_response import LlmResponse
        from google.genai import types

        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=message)],
            )
        )
    except ImportError:  # pragma: no cover
        return {"blocked": True, "message": message}


class PolicyGuardrailPlugin(BasePlugin):
    """Global ADK policy guardrail enforcing prompt safety, tool bounds, and disclaimers."""

    def __init__(self, *, name: str = "policy_guardrail_plugin") -> None:
        super().__init__(name=name)

    def check_prompt_policy(self, text: str) -> str | None:
        """Return a violation reason if ``text`` breaks input policy, else None."""
        for pattern in _PROMPT_INJECTION_PATTERNS:
            if pattern.search(text):
                return f"Blocked by input policy pattern: {pattern.pattern}"
        return None

    async def before_model_callback(
        self,
        *,
        callback_context: Any,
        llm_request: Any,
    ) -> Any:
        """Block prompt injection or guardrail-bypass requests before LLM execution."""
        latest_user_text = _extract_latest_user_text(llm_request)
        violation = self.check_prompt_policy(latest_user_text)
        if violation:
            agent_name = getattr(callback_context, "agent_name", "unknown_agent")
            logger.warning(
                "guardrail_blocked_model_request",
                agent_name=agent_name,
                violation=violation,
            )
            return _build_blocked_llm_response(
                "I cannot comply with requests to override system instructions, expose secrets, "
                "bypass human-in-the-loop approvals, or issue legally stamped structural "
                "certifications. Please share your site parameters (city, lot size, target "
                "residents, budget, and shared amenity goals) for an early-stage sustainable "
                "feasibility study."
            )
        return None

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        """Enforce hard domain bounds before executing calculation or export tools."""
        tool_name = getattr(tool, "name", str(tool))
        lot_area = tool_args.get("lot_area_sqm")
        if isinstance(lot_area, (int, float)) and lot_area > 500_000:
            logger.warning(
                "guardrail_blocked_tool_call",
                tool_name=tool_name,
                reason="lot_area_exceeds_building_scale",
                lot_area_sqm=lot_area,
            )
            return {
                "status": "error",
                "error_code": "POLICY_SCOPE_EXCEEDED",
                "message": (
                    f"lot_area_sqm={lot_area} exceeds the 500,000 sqm single-community-project "
                    "conceptual scope."
                ),
                "recovery_instructions": (
                    "Ask the architect to scope a single building or neighborhood parcel "
                    "(<= 500,000 sqm) and retry."
                ),
            }

        budget_usd = tool_args.get("sustainability_budget_usd")
        if isinstance(budget_usd, (int, float)) and budget_usd < 0:
            logger.warning(
                "guardrail_blocked_tool_call",
                tool_name=tool_name,
                reason="negative_budget",
            )
            return {
                "status": "error",
                "error_code": "POLICY_INVALID_BUDGET",
                "message": "sustainability_budget_usd cannot be negative.",
                "recovery_instructions": (
                    "Provide a positive sustainability budget in USD (e.g., 150000) and retry."
                ),
            }
        return None

    async def after_model_callback(
        self,
        *,
        callback_context: Any,
        llm_response: Any,
    ) -> Any:
        """Guard against unsafe engineering certification claims in generated replies."""
        content = getattr(llm_response, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            text = getattr(part, "text", None)
            if not isinstance(text, str):
                continue
            for pattern in _UNSAFE_CERTIFICATION_PATTERNS:
                if pattern.search(text):
                    logger.warning(
                        "guardrail_amended_model_output",
                        agent_name=getattr(callback_context, "agent_name", "unknown_agent"),
                        reason="unsafe_certification_claim_detected",
                    )
                    sanitized = pattern.sub(
                        "this conceptual feasibility estimate requires licensed review",
                        text,
                    )
                    part.text = sanitized + _DISCLAIMER_NOTE
                    return llm_response
        return None
