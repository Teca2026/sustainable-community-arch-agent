"""Human-in-the-Loop (HITL) brief approval/export tool and LoopAgent exit control tool."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from eco_arch_agent.config import get_settings
from eco_arch_agent.observability.logging import get_logger
from eco_arch_agent.schemas.architecture import (
    FeasibilityBriefExportInput,
    FeasibilityBriefExportOutput,
    ToolErrorResponse,
)
from eco_arch_agent.security.pii_redactor import PIIRedactor

logger = get_logger(__name__)


def finalize_design_refinement(
    review_verdict: str,
    resolved_tradeoffs: list[str],
    tool_context: Any = None,
) -> dict[str, Any]:
    """Terminate the iterative sustainability refinement loop once all design checks pass.

    Call this tool ONLY when the feasibility critique confirms that space ratios,
    closed-loop water/energy targets, rooftop allocations, and sustainability budget
    constraints are satisfied (or when remaining trade-offs are explicitly documented
    for human architect approval).

    Args:
        review_verdict: Concise summary of why the current design iteration passed review.
        resolved_tradeoffs: List of specific trade-offs verified or resolved during the loop.

    Returns:
        Confirmation dict indicating the refinement loop has been escalated/completed.
    """
    if tool_context is not None:
        actions = getattr(tool_context, "actions", None)
        if actions is not None:
            actions.escalate = True
            actions.skip_summarization = True
        state = getattr(tool_context, "state", None)
        if state is not None:
            state["critic_verdict"] = review_verdict
            state["resolved_tradeoffs"] = resolved_tradeoffs

    logger.info(
        "design_refinement_loop_completed",
        verdict=review_verdict,
        resolved_tradeoffs_count=len(resolved_tradeoffs),
    )
    return {
        "status": "approved_to_exit_loop",
        "review_verdict": review_verdict,
        "resolved_tradeoffs": resolved_tradeoffs,
    }


def approve_and_export_feasibility_brief(
    project_title: str,
    city_name: str,
    executive_summary: str,
    space_program_summary: str,
    closed_loop_systems_summary: str,
    tradeoff_notes: str,
    estimated_sustainability_capex_usd: float,
    renewable_offset_pct: float,
    closed_loop_irrigation_pct: float,
    architect_approval_notes: str = "Approved by reviewing architect via HITL confirmation.",
    tool_context: Any = None,
) -> dict[str, Any]:
    """Export an architect-approved sustainable feasibility brief to scrubbed JSON and Markdown files.

    HIGH-STAKES ACTION (HUMAN-IN-THE-LOOP REQUIRED):
    This tool is wrapped with ADK ``FunctionTool(..., require_confirmation=True)``.
    Execution pauses automatically until a human explicitly approves the CapEx estimate,
    rooftop allocation trade-offs, and conceptual feasibility brief.

    Args:
        project_title: Concise title of the sustainable building concept (3-120 chars).
        city_name: Canonical city name for the project site.
        executive_summary: High-level summary of the building concept and goals.
        space_program_summary: Summary of residential, coworking, shared laundry, and green space areas.
        closed_loop_systems_summary: Summary of solar PV, passive cooling, and laundry-to-garden water loop.
        tradeoff_notes: Key design tensions resolved and assumptions requiring licensed verification.
        estimated_sustainability_capex_usd: Estimated sustainability CapEx in USD (>= 0).
        renewable_offset_pct: Modeled renewable electricity offset percentage (0-200).
        closed_loop_irrigation_pct: Modeled percentage of green-space irrigation met by greywater+rainwater.
        architect_approval_notes: Optional notes recorded with the human sign-off.

    Returns:
        Validated JSON dictionary containing export_id, markdown_path, json_path,
        human_confirmed flag, and pii_scrubbed verification flag.
    """
    try:
        payload = FeasibilityBriefExportInput(
            project_title=project_title,
            city_name=city_name,
            executive_summary=executive_summary,
            space_program_summary=space_program_summary,
            closed_loop_systems_summary=closed_loop_systems_summary,
            tradeoff_notes=tradeoff_notes,
            estimated_sustainability_capex_usd=estimated_sustainability_capex_usd,
            renewable_offset_pct=renewable_offset_pct,
            closed_loop_irrigation_pct=closed_loop_irrigation_pct,
            architect_approval_notes=architect_approval_notes,
        )
    except ValidationError as exc:
        err = exc.errors()[0]
        return ToolErrorResponse(
            error_code="INVALID_EXPORT_BRIEF_PAYLOAD",
            message=f"Brief export payload failed validation: {err['msg']}",
            recovery_instructions=(
                "Provide complete non-empty summary strings and valid numeric metrics "
                "before requesting human approval via approve_and_export_feasibility_brief."
            ),
        ).model_dump()

    # Defense-in-depth: scrub PII right before persisting any exported document.
    redactor = PIIRedactor()
    scrubbed_data = redactor.redact_value(payload.model_dump())

    settings = get_settings()
    settings.ensure_local_directories()
    export_dir = Path(settings.export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    export_id = f"brief_{timestamp}_{uuid.uuid4().hex[:8]}"
    json_path = export_dir / f"{export_id}.json"
    md_path = export_dir / f"{export_id}.md"

    human_confirmed = True
    if tool_context is not None:
        confirmation = getattr(tool_context, "tool_confirmation", None)
        if confirmation is not None:
            human_confirmed = bool(getattr(confirmation, "confirmed", True))

    record = {
        "export_id": export_id,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "human_confirmed": human_confirmed,
        "pii_scrubbed": True,
        "disclaimer": (
            "Synthetic early-stage conceptual feasibility brief only; requires licensed "
            "architectural and structural engineering verification prior to construction."
        ),
        "brief": scrubbed_data,
    }
    json_path.write_text(json.dumps(record, indent=2), encoding="utf-8")

    markdown_body = f"""# {scrubbed_data["project_title"]}

- **Export ID:** `{export_id}`
- **Site City:** {scrubbed_data["city_name"]}
- **Human-in-the-Loop Approved:** {human_confirmed}
- **Estimated Sustainability CapEx:** ${scrubbed_data["estimated_sustainability_capex_usd"]:,.2f} USD
- **Renewable Energy Offset:** {scrubbed_data["renewable_offset_pct"]}%
- **Closed-Loop Irrigation Coverage:** {scrubbed_data["closed_loop_irrigation_pct"]}%

## Executive Summary
{scrubbed_data["executive_summary"]}

## Community Space Program (Green Spaces, Coworking & Shared Laundry)
{scrubbed_data["space_program_summary"]}

## Closed-Loop Sustainability Systems
{scrubbed_data["closed_loop_systems_summary"]}

## Trade-Off Analysis & Open Engineering Checks
{scrubbed_data["tradeoff_notes"]}

## Reviewing Architect Notes
{scrubbed_data["architect_approval_notes"]}

---
*Synthetic conceptual feasibility model only — not a licensed construction document.*
"""
    md_path.write_text(markdown_body, encoding="utf-8")

    logger.info(
        "feasibility_brief_exported",
        export_id=export_id,
        human_confirmed=human_confirmed,
        markdown_path=str(md_path),
    )
    output = FeasibilityBriefExportOutput(
        export_id=export_id,
        markdown_path=str(md_path),
        json_path=str(json_path),
        human_confirmed=human_confirmed,
        pii_scrubbed=True,
        message=(
            f"Feasibility brief '{export_id}' approved and exported to {md_path} and {json_path}."
        ),
    )
    return output.model_dump()


def build_hitl_export_tool():
    """Wrap ``approve_and_export_feasibility_brief`` with ADK explicit human confirmation."""
    from google.adk.tools import FunctionTool

    return FunctionTool(
        func=approve_and_export_feasibility_brief,
        require_confirmation=True,
    )
