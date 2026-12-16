"""Evaluate retrieval against evaluation/test_queries.json.

Reports precision@K, hit@K and topic/tone/keyword relevance.

    python evaluation/evaluate_rag.py --k 5
    python evaluation/evaluate_rag.py --k 3 --report evaluation/report_k3.json
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from statistics import mean

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import ensure_schema, get_engine, get_session_factory  # noqa: E402
from app.nlp.analysis import detect_category, extract_keywords  # noqa: E402
from app.rag.query_builder import AnalyzedQuery  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402
from app.services.container import build_container, reset_container  # noqa: E402

QUERIES_PATH = Path(__file__).with_name("test_queries.json")
REAL_POSTS_PATH = BACKEND / "data" / "raw" / "real_posts.json"


def _real_post_queries() -> list[dict]:
    records = json.loads(REAL_POSTS_PATH.read_text(encoding="utf-8"))
    queries = []
    for item in records:
        kws = item.get("keywords") or []
        kw_phrase = " and ".join(kws[:2]) if kws else item.get("topic", "")
        queries.append(
            {
                "query": f"{item.get('topic', '')} with {kw_phrase} in a {item.get('tone', 'professional')} style",
                "category": item.get("category", "General"),
                "topic": item.get("topic", ""),
                "tone": item.get("tone", "professional"),
                "relevant_keywords": kws[:2],
            }
        )
    return queries


def _seed_real_posts(container) -> None:
    tmp_db = Path(tempfile.mkdtemp(prefix="linkdine_eval_")) / "eval.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_db}"
    os.environ["AUTO_CREATE_TABLES"] = "true"
    get_settings.cache_clear()
    Base.metadata.drop_all(get_engine())
    ensure_schema(get_engine())
    with get_session_factory()() as session:
        container.knowledge.ingest_upload(
            session, filename=REAL_POSTS_PATH.name, content=REAL_POSTS_PATH.read_bytes(), created_by=None
        )


def evaluate(k: int, limit: int | None = None, *, real: bool = False, embedding_provider: str | None = None) -> dict:
    if embedding_provider:
        os.environ["EMBEDDING_PROVIDER"] = embedding_provider
        get_settings.cache_clear()
    container = build_container()
    reset_container(container)
    if real:
        _seed_real_posts(container)
        queries = _real_post_queries()[:limit]
    else:
        queries = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))["queries"][:limit]
    retriever = Retriever(container.vector_store, container.embeddings, container.settings)

    per_query = []
    with get_session_factory()() as session:
        for q in queries:
            detected_category, _ = detect_category(q["query"])
            keywords = list(dict.fromkeys(q.get("relevant_keywords", []) + extract_keywords(q["query"], 4)))
            analyzed = AnalyzedQuery(
                semantic_query=f"{q['topic']} {q['query']} LinkedIn post",
                knowledge_category=detected_category,
                keywords=keywords,
                tone=q["tone"],
            )
            result = retriever.retrieve(session, analyzed, top_k=k)
            items = result.items
            hits = [i for i in items if i["category"] == q["category"]]
            relevant_kw = {kw.lower() for kw in q.get("relevant_keywords", [])}
            kw_hits = [i for i in items if relevant_kw & {x.lower() for x in i["keywords"]}]
            per_query.append(
                {
                    "query": q["query"],
                    "expected_category": q["category"],
                    "detected_category": detected_category,
                    "precision_at_k": len(hits) / max(1, len(items)),
                    "hit_at_k": 1.0 if hits else 0.0,
                    "topic_relevance": 1.0 if any(i["topic"] == q["topic"] for i in items) else 0.0,
                    "tone_alignment": sum(1 for i in items if i["tone"] == q["tone"]) / max(1, len(items)),
                    "keyword_relevance": len(kw_hits) / max(1, len(items)),
                    "returned": len(items),
                }
            )

    summary = {
        "k": k,
        "queries": len(per_query),
        "embedding_provider": container.embeddings.provider_name,
        "embedding_model": container.embeddings.model,
        "vector_store": container.vector_store.name,
        "precision_at_k": round(mean(r["precision_at_k"] for r in per_query), 3) if per_query else 0.0,
        "hit_at_k": round(mean(r["hit_at_k"] for r in per_query), 3) if per_query else 0.0,
        "topic_relevance": round(mean(r["topic_relevance"] for r in per_query), 3) if per_query else 0.0,
        "tone_alignment": round(mean(r["tone_alignment"] for r in per_query), 3) if per_query else 0.0,
        "keyword_relevance": round(mean(r["keyword_relevance"] for r in per_query), 3) if per_query else 0.0,
    }
    return {"summary": summary, "per_query": per_query}


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RAG retrieval quality")
    parser.add_argument("--k", type=int, default=5, help="Top-K to evaluate")
    parser.add_argument("--limit", type=int, default=None, help="Only evaluate the first N queries")
    parser.add_argument("--real", action="store_true", help="Evaluate against data/raw/real_posts.json in a temp DB")
    parser.add_argument("--embedding", choices=["hashing", "local"], default=None, help="Override EMBEDDING_PROVIDER")
    parser.add_argument("--report", default=str(Path(__file__).with_name("report.json")))
    args = parser.parse_args()

    report = evaluate(args.k, args.limit, real=args.real, embedding_provider=args.embedding)
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    print(f"Per-query details written to {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
