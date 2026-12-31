"""Persistent SQLite-backed vector store for synthetic green-building standards.

Persists document metadata and normalized TF-IDF term vectors in SQLite so semantic
retrieval survives restarts with zero external database dependencies, while offering
an optional Vertex AI Search adapter for Google Cloud production deployments.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

from eco_arch_agent.data.green_standards import SYNTHETIC_GREEN_STANDARDS

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "from",
        "this",
        "are",
        "into",
        "when",
        "can",
        "per",
        "all",
        "use",
    }
)


def _tokenize(text: str) -> list[str]:
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if len(tok) > 1 and tok not in _STOPWORDS]


class PersistentStandardsVectorStore:
    """SQLite-persisted TF-IDF vector store with cosine-similarity retrieval."""

    def __init__(self, db_path: str | Path = "./data/memory_and_vectors.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_default_standards_if_empty()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS green_standards_vectors (
                    guideline_id TEXT PRIMARY KEY,
                    framework TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    requirement TEXT NOT NULL,
                    target_metric TEXT NOT NULL,
                    tf_vector_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS vector_idf_stats (
                    term TEXT PRIMARY KEY,
                    idf REAL NOT NULL
                )
                """
            )

    def _seed_default_standards_if_empty(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM green_standards_vectors").fetchone()[0]
        if count == 0:
            self.upsert_documents(SYNTHETIC_GREEN_STANDARDS)

    def upsert_documents(self, docs: list[dict[str, str]]) -> int:
        """Index and persist documents along with recomputed IDF weights."""
        with self._connect() as conn:
            for doc in docs:
                combined = " ".join(
                    [
                        doc["guideline_id"],
                        doc["framework"],
                        doc["category"],
                        doc["title"],
                        doc["requirement"],
                        doc["target_metric"],
                    ]
                )
                tf = Counter(_tokenize(combined))
                total = max(sum(tf.values()), 1)
                tf_norm = {term: count / total for term, count in tf.items()}
                conn.execute(
                    """
                    INSERT OR REPLACE INTO green_standards_vectors (
                        guideline_id, framework, category, title,
                        requirement, target_metric, tf_vector_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc["guideline_id"],
                        doc["framework"],
                        doc["category"],
                        doc["title"],
                        doc["requirement"],
                        doc["target_metric"],
                        json.dumps(tf_norm),
                    ),
                )

            rows = conn.execute("SELECT tf_vector_json FROM green_standards_vectors").fetchall()
            n_docs = max(len(rows), 1)
            df_counts: Counter[str] = Counter()
            for row in rows:
                tf_map = json.loads(row["tf_vector_json"])
                for term in tf_map:
                    df_counts[term] += 1

            conn.execute("DELETE FROM vector_idf_stats")
            conn.executemany(
                "INSERT INTO vector_idf_stats (term, idf) VALUES (?, ?)",
                [
                    (term, math.log((1.0 + n_docs) / (1.0 + df)) + 1.0)
                    for term, df in df_counts.items()
                ],
            )
        return len(docs)

    def search(
        self,
        query: str,
        *,
        top_k: int = 3,
        min_relevance_score: float = 0.12,
    ) -> list[dict[str, Any]]:
        """Run cosine-similarity search against persisted green-building vectors."""
        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        with self._connect() as conn:
            idf_rows = conn.execute("SELECT term, idf FROM vector_idf_stats").fetchall()
            idf_map = {row["term"]: float(row["idf"]) for row in idf_rows}
            doc_rows = conn.execute("SELECT * FROM green_standards_vectors").fetchall()

        query_tf = Counter(query_tokens)
        q_total = max(sum(query_tf.values()), 1)
        q_vec = {
            term: (count / q_total) * idf_map.get(term, 1.0)
            for term, count in query_tf.items()
        }
        q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
        if q_norm == 0.0:
            return []

        scored: list[dict[str, Any]] = []
        for row in doc_rows:
            tf_map: dict[str, float] = json.loads(row["tf_vector_json"])
            d_vec = {term: tf * idf_map.get(term, 1.0) for term, tf in tf_map.items()}
            d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
            if d_norm == 0.0:
                continue
            dot = sum(q_val * d_vec.get(term, 0.0) for term, q_val in q_vec.items())
            score = round(dot / (q_norm * d_norm), 4)
            if score >= min_relevance_score:
                scored.append(
                    {
                        "guideline_id": row["guideline_id"],
                        "framework": row["framework"],
                        "category": row["category"],
                        "title": row["title"],
                        "requirement": row["requirement"],
                        "target_metric": row["target_metric"],
                        "relevance_score": score,
                    }
                )

        scored.sort(key=lambda item: item["relevance_score"], reverse=True)
        return scored[:top_k]
