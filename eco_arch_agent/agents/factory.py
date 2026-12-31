"""Google ADK multi-agent orchestration factory with strategic model routing.

Architecture Pattern:
    eco_arch_coordinator (LlmAgent, Gemini Pro)
    └── feasibility_design_pipeline (SequentialAgent)
        ├── site_and_program_research (ParallelAgent)
        │   ├── climate_and_standards_researcher (LlmAgent, Gemini Flash)
        │   └── spatial_community_planner (LlmAgent, Gemini Flash)
        ├── design_refinement_loop (LoopAgent, max_iterations=3)
        │   ├── sustainability_systems_engineer (LlmAgent, Gemini Pro)
        │   └── feasibility_critic_agent (LlmAgent, Gemini Pro — self-eval + escalate)
        └── brief_publisher_agent (LlmAgent, Gemini Flash + HITL export tool)

Every sub-agent is instantiated through a factory function so agent instances are
never reused across multiple parent trees.
"""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.genai import types

from eco_arch_agent.config import ModelRouter, ModelTier
from eco_arch_agent.prompts import (
    BRIEF_PUBLISHER_PROMPT,
    CLIMATE_RESEARCHER_PROMPT,
    COORDINATOR_CONSTITUTION,
    FEASIBILITY_CRITIC_PROMPT,
    SPATIAL_PLANNER_PROMPT,
    SUSTAINABILITY_ENGINEER_PROMPT,
)
from eco_arch_agent.tools import (
    build_hitl_export_tool,
    calculate_community_space_allocation,
    estimate_closed_loop_energy_and_greywater,
    finalize_design_refinement,
    lookup_site_climate_and_solar_profile,
    search_green_building_standards,
)


def _default_generate_config(thinking_level: str = "medium") -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
        http_options=types.HttpOptions(timeout=60_000),
    )


async def _initialize_session_state(callback_context: CallbackContext) -> None:
    """Seed required session state keys before turn 1 to avoid missing-key errors."""
    defaults: dict[str, Any] = {
        "climate_and_standards_notes": "",
        "space_allocation_notes": "",
        "sustainability_model_notes": "",
        "critic_feedback": "",
    }
    for key, value in defaults.items():
        if key not in callback_context.state:
            callback_context.state[key] = value


def create_climate_and_standards_agent(router: ModelRouter | None = None) -> LlmAgent:
    """Create the fast-tier agent researching synthetic climate data and green guidelines."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="climate_and_standards_researcher",
        model=model_router.build_adk_model(ModelTier.FAST),
        description=(
            "Looks up synthetic site climate/solar/rainfall profiles and searches the "
            "persistent green-building standards vector store."
        ),
        instruction=CLIMATE_RESEARCHER_PROMPT,
        tools=[
            lookup_site_climate_and_solar_profile,
            search_green_building_standards,
        ],
        output_key="climate_and_standards_notes",
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )


def create_spatial_community_planner(router: ModelRouter | None = None) -> LlmAgent:
    """Create the fast-tier agent balancing residential, green space, coworking, and laundry areas."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="spatial_community_planner",
        model=model_router.build_adk_model(ModelTier.FAST),
        description=(
            "Calculates building footprint, residential livability, shared coworking seats, "
            "shared laundry facilities, green spaces, and rooftop solar availability."
        ),
        instruction=SPATIAL_PLANNER_PROMPT,
        tools=[calculate_community_space_allocation],
        output_key="space_allocation_notes",
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )


def create_site_and_program_research_agent(router: ModelRouter | None = None) -> ParallelAgent:
    """Create a ParallelAgent executing climate research and spatial programming concurrently."""
    model_router = router or ModelRouter()
    return ParallelAgent(
        name="site_and_program_research",
        description=(
            "Runs climate/green-standards research and community spatial allocation concurrently."
        ),
        sub_agents=[
            create_climate_and_standards_agent(model_router),
            create_spatial_community_planner(model_router),
        ],
    )


def create_sustainability_systems_engineer(router: ModelRouter | None = None) -> LlmAgent:
    """Create the reasoning-tier agent sizing solar PV, passive cooling, and greywater loops."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="sustainability_systems_engineer",
        model=model_router.build_adk_model(ModelTier.REASONING),
        description=(
            "Models closed-loop solar PV, passive cooling, shared-laundry greywater irrigation, "
            "carbon savings, and CapEx trade-offs."
        ),
        instruction=SUSTAINABILITY_ENGINEER_PROMPT,
        tools=[
            estimate_closed_loop_energy_and_greywater,
            calculate_community_space_allocation,
            search_green_building_standards,
        ],
        output_key="sustainability_model_notes",
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )


def create_feasibility_critic_agent(router: ModelRouter | None = None) -> LlmAgent:
    """Create the reasoning-tier self-evaluation critic that audits trade-offs and exits the loop."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="feasibility_critic_agent",
        model=model_router.build_adk_model(ModelTier.REASONING),
        description=(
            "Audits livability, rooftop solar vs. garden conflicts, closed-loop water/energy "
            "performance, and CapEx budget compliance before terminating the refinement loop."
        ),
        instruction=FEASIBILITY_CRITIC_PROMPT,
        tools=[finalize_design_refinement],
        output_key="critic_feedback",
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )


def create_design_refinement_loop(router: ModelRouter | None = None) -> LoopAgent:
    """Create a bounded LoopAgent pairing sustainability engineering with self-evaluation critique."""
    model_router = router or ModelRouter()
    return LoopAgent(
        name="design_refinement_loop",
        description=(
            "Iteratively refines renewable energy, greywater recycling, rooftop splits, and CapEx "
            "until the critic confirms feasibility or max_iterations is reached."
        ),
        sub_agents=[
            create_sustainability_systems_engineer(model_router),
            create_feasibility_critic_agent(model_router),
        ],
        max_iterations=3,
    )


def create_brief_publisher_agent(router: ModelRouter | None = None) -> LlmAgent:
    """Create the fast-tier publisher with an explicit Human-in-the-Loop brief export tool."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="brief_publisher_agent",
        model=model_router.build_adk_model(ModelTier.FAST),
        description=(
            "Compiles the final Sustainable Community Concept Brief and handles HITL-gated "
            "architect approval and file export."
        ),
        instruction=BRIEF_PUBLISHER_PROMPT,
        tools=[build_hitl_export_tool()],
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )


def create_feasibility_design_pipeline(router: ModelRouter | None = None) -> SequentialAgent:
    """Create the SequentialAgent orchestrating research, iterative refinement, and publication."""
    model_router = router or ModelRouter()
    return SequentialAgent(
        name="feasibility_design_pipeline",
        description=(
            "End-to-end early-stage sustainable community architecture workflow: "
            "parallel site/spatial analysis -> iterative sustainability critique loop -> "
            "concept brief publication and HITL-gated export."
        ),
        sub_agents=[
            create_site_and_program_research_agent(model_router),
            create_design_refinement_loop(model_router),
            create_brief_publisher_agent(model_router),
        ],
    )


def create_coordinator_agent(router: ModelRouter | None = None) -> LlmAgent:
    """Create the root coordinator agent that triages user intent and delegates full designs."""
    model_router = router or ModelRouter()
    return LlmAgent(
        name="eco_arch_coordinator",
        model=model_router.build_adk_model(ModelTier.REASONING),
        description=(
            "Root coordinator for sustainable community architecture feasibility studies."
        ),
        instruction=COORDINATOR_CONSTITUTION,
        tools=[
            lookup_site_climate_and_solar_profile,
            search_green_building_standards,
            build_hitl_export_tool(),
        ],
        sub_agents=[create_feasibility_design_pipeline(model_router)],
        before_agent_callback=_initialize_session_state,
        generate_content_config=_default_generate_config(thinking_level="medium"),
    )
