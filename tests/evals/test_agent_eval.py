"""Automated ADK AgentEvaluator regression suite against the golden dataset."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).parent
EVALSET_PATH = EVAL_DIR / "eco_arch.evalset.json"
CONFIG_PATH = EVAL_DIR / "test_config.json"


def test_golden_evalset_structure_is_valid() -> None:
    """Offline structural check verifying the golden dataset schema is intact."""
    data = json.loads(EVALSET_PATH.read_text(encoding="utf-8"))
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    assert data["eval_set_id"] == "eco_arch_golden_evalset_v1"
    assert len(data["eval_cases"]) >= 3
    for case in data["eval_cases"]:
        assert "eval_id" in case
        assert len(case["conversation"]) >= 1
        assert case["session_input"]["app_name"] == "eco_arch_agent"
    assert "criteria" in cfg
    assert cfg["criteria"]["tool_trajectory_avg_score"] >= 0.5


@pytest.mark.eval
@pytest.mark.asyncio
async def test_adk_agent_golden_evalset() -> None:
    """Execute live ADK AgentEvaluator regression tests against the golden dataset.

    Requires ``GEMINI_API_KEY`` in the environment (automatically triggered in CI
    when the repository secret is configured, or locally via ``make eval``).
    """
    if not os.getenv("GEMINI_API_KEY") and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "FALSE").upper() != "TRUE":
        pytest.skip("GEMINI_API_KEY is not set; skipping live LLM evaluation.")

    from google.adk.evaluation.agent_evaluator import AgentEvaluator

    await AgentEvaluator.evaluate(
        agent_module="eco_arch_agent",
        eval_dataset_file_path_or_dir=str(EVALSET_PATH),
        num_runs=1,
    )
