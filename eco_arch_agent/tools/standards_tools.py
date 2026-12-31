"""Semantic retrieval tool over the persistent green-building standards vector store."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from eco_arch_agent.config import get_settings
from eco_arch_agent.memory.vector_store import PersistentStandardsVectorStore
from eco_arch_agent.schemas.architecture import (
    StandardGuidelineHit,
    StandardsSearchInput,
    StandardsSearchOutput,
    ToolErrorResponse,
)

_STORE_SINGLETON: PersistentStandardsVectorStore | None = None


def get_standards_vector_store() -> PersistentStandardsVectorStore:
    """Return the persistent SQLite vector store singleton."""
    global _STORE_SINGLETON
    if _STORE_SINGLETON is None:
        settings = get_settings()
        settings.ensure_local_directories()
        _STORE_SINGLETON = PersistentStandardsVectorStore(db_path=settings.memory_db_path)
    return _STORE_SINGLETON


def search_green_building_standards(
    query: str,
    top_k: int = 3,
    min_relevance_score: float = 0.12,
) -> dict[str, Any]:
    """Search the persistent green-building standards vector store for applicable sustainability rules.

    Retrieves synthetic LEED/EDGE/WELL-inspired guidelines covering communal green spaces,
    biosolar roofs, shared laundry greywater recycling, heat-pump laundry efficiency,
    daylit coworking design, passive courtyard cooling, and low-carbon mass timber.

    Args:
        query: Natural-language architectural search query (3-200 characters), e.g.,
            "biosolar roof conflict solar garden" or "shared laundry greywater irrigation".
        top_k: Maximum number of matching guidelines to return (1 to 8). Defaults to 3.
        min_relevance_score: Minimum cosine similarity threshold between 0.0 and 1.0.
            Defaults to 0.12.

    Returns:
        A validated JSON dictionary with ``results`` (list of matched guidelines with
        guideline_id, framework, requirement, target_metric, and relevance_score).
        If no guideline meets ``min_relevance_score``, returns a guided error telling the
        agent to broaden keywords rather than returning irrelevant noise.
    """
    try:
        params = StandardsSearchInput(
            query=query,
            top_k=top_k,
            min_relevance_score=min_relevance_score,
        )
    except ValidationError as exc:
        err = exc.errors()[0]
        return ToolErrorResponse(
            error_code="INVALID_STANDARDS_QUERY",
            message=f"Invalid standards search query: {err['msg']}",
            recovery_instructions=(
                "Provide a descriptive architectural query (3-200 characters) and top_k between 1 and 8, "
                "then retry search_green_building_standards."
            ),
        ).model_dump()

    store = get_standards_vector_store()
    raw_hits = store.search(
        params.query,
        top_k=params.top_k,
        min_relevance_score=params.min_relevance_score,
    )
    if not raw_hits:
        return ToolErrorResponse(
            error_code="NO_RELEVANT_STANDARDS_FOUND",
            message=(
                f"No green-building guidelines exceeded relevance floor {params.min_relevance_score} "
                f"for query '{params.query}'."
            ),
            recovery_instructions=(
                "Reformulate the query using core sustainable architecture terms such as "
                "'green space courtyard', 'biosolar roof solar', 'greywater laundry irrigation', "
                "'coworking daylight', 'passive cooling', or 'embodied carbon timber', and retry."
            ),
        ).model_dump()

    output = StandardsSearchOutput(
        query=params.query,
        backend="sqlite_vector_store",
        results=[StandardGuidelineHit(**hit) for hit in raw_hits],
    )
    return output.model_dump()
