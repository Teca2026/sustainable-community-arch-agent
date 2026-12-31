"""Unit tests for persistent SQLite vector store, async memory consolidation, and ModelRouter."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from eco_arch_agent.config import AppSettings, ModelRouter, ModelTier
from eco_arch_agent.memory.async_memory import AsyncMemoryConsolidator
from eco_arch_agent.memory.vector_store import PersistentStandardsVectorStore


def test_persistent_vector_store_survives_reinstantiation(tmp_path: Path) -> None:
    db_path = tmp_path / "vectors.db"
    store_first = PersistentStandardsVectorStore(db_path=db_path)
    store_first.upsert_documents(
        [
            {
                "guideline_id": "ECO-CUSTOM-99",
                "framework": "Synthetic Custom Guide",
                "category": "Biophilic Acoustics",
                "title": "Moss Acoustic Partitions for Coworking",
                "requirement": "Use preserved moss acoustic panels between coworking zones.",
                "target_metric": "NRC >= 0.70 in shared lounges",
            }
        ]
    )

    # Re-open from disk to prove persistence across process restarts
    store_second = PersistentStandardsVectorStore(db_path=db_path)
    hits = store_second.search("moss acoustic panels coworking", top_k=2)
    assert hits[0]["guideline_id"] == "ECO-CUSTOM-99"


@pytest.mark.asyncio
async def test_async_memory_consolidator_persists_scrubbed_memories_in_background(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "async_mem.db"
    consolidator = AsyncMemoryConsolidator(db_path=db_path)

    fake_session = SimpleNamespace(
        id="sess_001",
        user_id="arch_user_42",
        state={
            "city": "Lisbon",
            "client_email": "private.owner@example.com",
            "prefers_biosolar_roof": True,
        },
        events=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            text="Architect contact private.owner@example.com prefers mass timber."
                        )
                    ]
                )
            )
        ],
    )

    task = consolidator.schedule_session_consolidation(session=fake_session)
    assert task is not None
    await consolidator.wait_for_pending()

    recalled = consolidator.recall_recent_memories("arch_user_42", limit=3)
    assert len(recalled) == 1
    assert "private.owner@example.com" not in recalled[0]["summary"]
    assert "[REDACTED_EMAIL]" in recalled[0]["summary"]
    assert recalled[0]["state_snapshot"]["client_email"] == "[REDACTED_EMAIL]"
    assert recalled[0]["state_snapshot"]["prefers_biosolar_roof"] is True


def test_model_router_separates_fast_and_reasoning_tiers() -> None:
    settings = AppSettings(
        fast_model="gemini-3.5-flash-lite",
        reasoning_model="gemini-3.8-flash",
        compaction_model="gemini-3.5-flash-lite",
    )
    router = ModelRouter(settings)
    assert router.resolve_model_name(ModelTier.FAST) == "gemini-3.5-flash-lite"
    assert router.resolve_model_name(ModelTier.REASONING) == "gemini-3.8-flash"
    assert (
        router.route_for_task_complexity(requires_multi_constraint_tradeoffs=True)
        == ModelTier.REASONING
    )
    assert (
        router.route_for_task_complexity(requires_multi_constraint_tradeoffs=False)
        == ModelTier.FAST
    )
