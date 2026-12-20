"""
Dedicated benchmark DB helpers for pgvector RAG indexing.

Uses BENCHMARK_DATABASE_URL only. Never targets the development database for
destructive setup. Schema: baseline_rag.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Sequence
from urllib.parse import urlparse, urlunparse

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from benchmark.retrieval.chunks import EvidenceChunk

SCHEMA = "baseline_rag"
DEFAULT_DIM = 1536


def benchmark_database_url() -> str:
    explicit = os.environ.get("BENCHMARK_DATABASE_URL")
    if explicit:
        return explicit
    base = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://afterfact:replace_with_local_password@127.0.0.1:15432/afterfact",
    )
    parsed = urlparse(base)
    return urlunparse(parsed._replace(path="/afterfact_benchmark"))


def _admin_url(bench_url: str) -> str:
    parsed = urlparse(bench_url)
    # Connect to maintenance DB on same host
    return urlunparse(parsed._replace(path="/afterfact"))


def ensure_benchmark_database(bench_url: str | None = None) -> str:
    url = bench_url or benchmark_database_url()
    admin = create_engine(_admin_url(url), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = 'afterfact_benchmark'")
            ).scalar()
            if not exists:
                conn.execute(text("CREATE DATABASE afterfact_benchmark"))
    finally:
        admin.dispose()
    return url


def create_engine_for_benchmark(bench_url: str | None = None) -> Engine:
    url = ensure_benchmark_database(bench_url)
    return create_engine(url, pool_pre_ping=True)


def init_rag_schema(engine: Engine, *, dimensions: int = DEFAULT_DIM) -> None:
    if dimensions < 1:
        raise ValueError("embedding dimensions must be positive")
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS {SCHEMA}.evidence_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    source_version_id TEXT,
                    assertion_id TEXT,
                    decision_id TEXT,
                    subject_key TEXT,
                    predicate TEXT,
                    valid_from TIMESTAMPTZ,
                    valid_to TIMESTAMPTZ,
                    recorded_at TIMESTAMPTZ,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    embedding vector({dimensions}),
                    embedding_model TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
                )
                """
            )
        )
        conn.execute(
            text(
                f"""
                CREATE INDEX IF NOT EXISTS evidence_chunks_scenario_idx
                ON {SCHEMA}.evidence_chunks (scenario_id)
                """
            )
        )


@dataclass
class RetrievedChunk:
    chunk_id: str
    content: str
    score: float
    assertion_id: str | None
    decision_id: str | None
    valid_from: datetime | None
    valid_to: datetime | None
    recorded_at: datetime | None


def upsert_chunks(
    engine: Engine,
    chunks: Sequence[EvidenceChunk],
    *,
    embeddings: Sequence[list[float]] | None,
    embedding_model: str | None,
    dimensions: int = DEFAULT_DIM,
) -> int:
    if embeddings is not None and len(embeddings) != len(chunks):
        raise ValueError("embeddings length must match chunks")
    if embeddings:
        for emb in embeddings:
            if len(emb) != dimensions:
                raise ValueError(
                    f"embedding length {len(emb)} does not match configured dimensions {dimensions}"
                )
    count = 0
    with engine.begin() as conn:
        for i, chunk in enumerate(chunks):
            emb = embeddings[i] if embeddings is not None else None
            params = {
                "chunk_id": chunk.chunk_id,
                "scenario_id": chunk.scenario_id,
                "source_version_id": chunk.source_version_id or None,
                "assertion_id": chunk.assertion_id,
                "decision_id": chunk.decision_id,
                "subject_key": chunk.subject_key,
                "predicate": chunk.predicate,
                "valid_from": chunk.valid_from,
                "valid_to": chunk.valid_to,
                "recorded_at": chunk.recorded_at,
                "content": chunk.content,
                "content_hash": chunk.content_hash,
                "embedding_model": embedding_model,
            }
            if emb is None:
                conn.execute(
                    text(
                        f"""
                        INSERT INTO {SCHEMA}.evidence_chunks (
                            chunk_id, scenario_id, source_version_id, assertion_id, decision_id,
                            subject_key, predicate, valid_from, valid_to, recorded_at,
                            content, content_hash, embedding, embedding_model
                        ) VALUES (
                            :chunk_id, :scenario_id, :source_version_id, :assertion_id, :decision_id,
                            :subject_key, :predicate, :valid_from, :valid_to, :recorded_at,
                            :content, :content_hash, NULL, :embedding_model
                        )
                        ON CONFLICT (chunk_id) DO UPDATE SET
                            content = EXCLUDED.content,
                            content_hash = EXCLUDED.content_hash
                        """
                    ),
                    params,
                )
            else:
                params["embedding"] = "[" + ",".join(str(float(x)) for x in emb) + "]"
                conn.execute(
                    text(
                        f"""
                        INSERT INTO {SCHEMA}.evidence_chunks (
                            chunk_id, scenario_id, source_version_id, assertion_id, decision_id,
                            subject_key, predicate, valid_from, valid_to, recorded_at,
                            content, content_hash, embedding, embedding_model
                        ) VALUES (
                            :chunk_id, :scenario_id, :source_version_id, :assertion_id, :decision_id,
                            :subject_key, :predicate, :valid_from, :valid_to, :recorded_at,
                            :content, :content_hash, CAST(:embedding AS vector), :embedding_model
                        )
                        ON CONFLICT (chunk_id) DO UPDATE SET
                            content = EXCLUDED.content,
                            content_hash = EXCLUDED.content_hash,
                            embedding = EXCLUDED.embedding,
                            embedding_model = EXCLUDED.embedding_model
                        """
                    ),
                    params,
                )
            count += 1
    return count


def _row_to_retrieved(row: Any, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=row.chunk_id,
        content=row.content,
        score=score,
        assertion_id=row.assertion_id,
        decision_id=row.decision_id,
        valid_from=row.valid_from,
        valid_to=row.valid_to,
        recorded_at=row.recorded_at,
    )


def static_similarity_search(
    engine: Engine,
    *,
    scenario_id: str,
    query_embedding: list[float],
    top_k: int,
) -> list[RetrievedChunk]:
    emb_literal = "[" + ",".join(str(float(x)) for x in query_embedding) + "]"
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT chunk_id, content, assertion_id, decision_id,
                       valid_from, valid_to, recorded_at,
                       (embedding <=> CAST(:emb AS vector)) AS distance
                FROM {SCHEMA}.evidence_chunks
                WHERE scenario_id = :scenario_id AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT :top_k
                """
            ),
            {"emb": emb_literal, "scenario_id": scenario_id, "top_k": top_k},
        ).fetchall()
    return [_row_to_retrieved(r, score=1.0 - float(r.distance)) for r in rows]


def timestamp_filtered_search(
    engine: Engine,
    *,
    scenario_id: str,
    query_embedding: list[float],
    top_k: int,
    known_at: datetime,
    valid_at: datetime,
    analysis_timestamp: datetime,
) -> tuple[list[RetrievedChunk], list[RetrievedChunk]]:
    """
    Return (historical_view, current_view).

    Historical: recorded_at <= known_at AND valid window contains valid_at.
    Current: recorded_at <= analysis_timestamp AND valid window contains valid_at.
    """
    emb_literal = "[" + ",".join(str(float(x)) for x in query_embedding) + "]"

    def _query(recorded_cutoff: datetime) -> list[RetrievedChunk]:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT chunk_id, content, assertion_id, decision_id,
                           valid_from, valid_to, recorded_at,
                           (embedding <=> CAST(:emb AS vector)) AS distance
                    FROM {SCHEMA}.evidence_chunks
                    WHERE scenario_id = :scenario_id
                      AND embedding IS NOT NULL
                      AND recorded_at IS NOT NULL
                      AND recorded_at <= :recorded_cutoff
                      AND (
                        valid_from IS NULL
                        OR (
                          valid_from <= :valid_at
                          AND (valid_to IS NULL OR :valid_at < valid_to)
                        )
                      )
                    ORDER BY embedding <=> CAST(:emb AS vector)
                    LIMIT :top_k
                    """
                ),
                {
                    "emb": emb_literal,
                    "scenario_id": scenario_id,
                    "recorded_cutoff": recorded_cutoff,
                    "valid_at": valid_at,
                    "top_k": top_k,
                },
            ).fetchall()
        return [_row_to_retrieved(r, score=1.0 - float(r.distance)) for r in rows]

    return _query(known_at), _query(analysis_timestamp)


def lexical_fallback_search(
    chunks: Sequence[EvidenceChunk],
    *,
    query: str,
    top_k: int,
    recorded_cutoff: datetime | None = None,
    valid_at: datetime | None = None,
) -> list[RetrievedChunk]:
    """In-memory retrieval for mock mode (no embeddings)."""
    q = query.lower()
    scored: list[tuple[float, EvidenceChunk]] = []
    for chunk in chunks:
        if recorded_cutoff is not None and chunk.recorded_at is not None:
            if chunk.recorded_at > recorded_cutoff:
                continue
        if valid_at is not None and chunk.valid_from is not None:
            if valid_at < chunk.valid_from:
                continue
            if chunk.valid_to is not None and not (valid_at < chunk.valid_to):
                continue
        score = sum(1.0 for tok in q.split() if tok in chunk.content.lower())
        scored.append((score, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    out: list[RetrievedChunk] = []
    for score, chunk in scored[:top_k]:
        out.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                content=chunk.content,
                score=score,
                assertion_id=chunk.assertion_id,
                decision_id=chunk.decision_id,
                valid_from=chunk.valid_from,
                valid_to=chunk.valid_to,
                recorded_at=chunk.recorded_at,
            )
        )
    return out


def export_cache_key(content_hash: str, model: str, dimensions: int) -> str:
    return f"{content_hash}:{model}:{dimensions}"
