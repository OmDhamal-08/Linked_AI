import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from sqlalchemy import and_, func, select, text
from sqlalchemy.orm import Session

from app.core.errors import VectorStoreError
from app.core.logging import get_logger, log_event
from app.models.knowledge import KnowledgeItem

logger = get_logger(__name__)
FILTER_COLUMNS = {"category", "tone", "audience", "hook_type"}


@dataclass
class Candidate:
    item: KnowledgeItem
    vector_score: float  # cosine similarity in [-1, 1]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _active_filtered(session: Session, filters: dict[str, Any] | None):
    conditions = [KnowledgeItem.is_active.is_(True)]
    for column, value in (filters or {}).items():
        if value and column in FILTER_COLUMNS:
            conditions.append(getattr(KnowledgeItem, column) == value)
    return select(KnowledgeItem).where(and_(*conditions))


class VectorStore(ABC):
    name: str = "base"

    @abstractmethod
    def search_similar(
        self, session: Session, query_vector: list[float], *, k: int, filters: dict[str, Any] | None = None
    ) -> list[Candidate]: ...


class PythonVectorStore(VectorStore):
    name = "python"

    def __init__(self) -> None:
        self._snapshot_key: tuple[int, Any] | None = None
        self._cached_items: list[KnowledgeItem] = []
        self._cached_matrix: Any = None  # numpy float32 (N, D) unit-normalized rows when numpy is available

    def _load_active(self, session: Session) -> list[KnowledgeItem]:
        key = session.execute(
            select(func.count(KnowledgeItem.id), func.max(KnowledgeItem.updated_at)).where(KnowledgeItem.is_active.is_(True))
        ).one()
        snapshot_key = (int(key[0] or 0), key[1])
        if snapshot_key != self._snapshot_key:
            items = [
                i
                for i in session.scalars(select(KnowledgeItem).where(KnowledgeItem.is_active.is_(True))).all()
                if i.embedding
            ]
            for item in items:
                # Detach cached ORM objects from the request session so attributes remain readable across sessions.
                session.expunge(item)
            self._cached_items = items
            self._cached_matrix = self._build_matrix(items)
            self._snapshot_key = snapshot_key
        return self._cached_items

    @staticmethod
    def _build_matrix(items: list[KnowledgeItem]) -> Any:
        if not items:
            return None
        try:
            import numpy as np
        except ImportError:
            return None
        matrix = np.asarray([i.embedding for i in items], dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return matrix / norms

    def search_similar(
        self, session: Session, query_vector: list[float], *, k: int, filters: dict[str, Any] | None = None
    ) -> list[Candidate]:
        try:
            items = self._load_active(session)
            if not items:
                return []
            active_filters = {col: val for col, val in (filters or {}).items() if val and col in FILTER_COLUMNS}
            if self._cached_matrix is not None:
                import numpy as np

                q = np.asarray(query_vector, dtype=np.float32)
                q_norm = float(np.linalg.norm(q))
                if q_norm == 0.0:
                    scores = np.zeros(len(items), dtype=np.float32)
                else:
                    scores = self._cached_matrix @ (q / q_norm)
                scored = [
                    Candidate(item=item, vector_score=float(scores[idx]))
                    for idx, item in enumerate(items)
                    if all(getattr(item, col) == val for col, val in active_filters.items())
                ]
            else:
                scored = [
                    Candidate(item=i, vector_score=_cosine(query_vector, i.embedding))
                    for i in items
                    if all(getattr(i, col) == val for col, val in active_filters.items())
                ]
        except Exception as exc:  # noqa: BLE001
            log_event(logger, logging.ERROR, "vector_search_failed", store=self.name, error=type(exc).__name__)
            raise VectorStoreError() from exc
        scored.sort(key=lambda c: c.vector_score, reverse=True)
        return scored[:k]


class PgVectorStore(VectorStore):
    """Uses pgvector's cosine distance operator (<=>) inside PostgreSQL."""

    name = "pgvector"

    @staticmethod
    def _literal(vector: list[float]) -> str:
        return "[" + ",".join(f"{float(x):.8f}" for x in vector) + "]"

    def search_similar(
        self, session: Session, query_vector: list[float], *, k: int, filters: dict[str, Any] | None = None
    ) -> list[Candidate]:
        clauses = ["is_active = TRUE", "embedding IS NOT NULL"]
        params: dict[str, Any] = {"qvec": self._literal(query_vector), "k": k}
        for column, value in (filters or {}).items():
            if value and column in FILTER_COLUMNS:
                clauses.append(f"{column} = :f_{column}")
                params[f"f_{column}"] = value
        where = " AND ".join(clauses)
        sql = text(
            f"""
            SELECT id, 1 - (embedding <=> CAST(:qvec AS vector)) AS score
            FROM knowledge_items
            WHERE {where}
            ORDER BY embedding <=> CAST(:qvec AS vector)
            LIMIT :k
            """
        )
        try:
            rows = session.execute(sql, params).all()
            if not rows:
                return []
            ids = [r.id for r in rows]
            items = {i.id: i for i in session.scalars(select(KnowledgeItem).where(KnowledgeItem.id.in_(ids)))}
        except Exception as exc:  # noqa: BLE001
            log_event(logger, logging.ERROR, "vector_search_failed", store=self.name, error=type(exc).__name__)
            raise VectorStoreError() from exc
        return [Candidate(item=items[r.id], vector_score=float(r.score)) for r in rows if r.id in items]


def build_vector_store(mode: str, dialect_name: str) -> VectorStore:
    if mode == "pgvector" or (mode == "auto" and dialect_name == "postgresql"):
        return PgVectorStore()
    return PythonVectorStore()
