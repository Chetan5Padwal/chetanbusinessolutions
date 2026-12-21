"""Lightweight Hybrid Vector Embeddings RAG module (OpenAI-compatible `/embeddings`).

Uses pure-Python cosine similarity (zero extra heavy dependencies like numpy/FAISS)
and caches knowledge-base chunk vectors to `data_dir/kb_embeddings_cache.json` keyed
by a SHA-256 fingerprint of `(model, chunks)` so container restarts reuse vectors
with zero extra embedding calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from pathlib import Path

import httpx

from .config import Settings
from .knowledge import KNOWLEDGE_CHUNKS, KnowledgeChunk

logger = logging.getLogger(__name__)

# In-memory cache keyed by (cache_path, fingerprint) -> {chunk_id: unit_vector}
_MEMORY_VECTOR_CACHE: dict[tuple[str, str], dict[str, list[float]]] = {}

# Chunks meaningful for semantic retrieval (skip pure greeting/thanks)
_INDEXABLE_CHUNKS: tuple[KnowledgeChunk, ...] = tuple(
    chunk
    for chunk in KNOWLEDGE_CHUNKS
    if chunk.id not in {"greeting", "thanks"}
)


def _chunk_document_text(chunk: KnowledgeChunk) -> str:
    parts = [chunk.title]
    if chunk.solution_name:
        parts.append(f"Solution: {chunk.solution_name}")
    if chunk.rag_summary:
        parts.append(chunk.rag_summary)
    elif chunk.reply:
        parts.append(chunk.reply)
    if chunk.keywords:
        parts.append("Related terms: " + ", ".join(chunk.keywords[:14]))
    return "\n".join(parts)


def _compute_kb_fingerprint(model: str) -> str:
    payload = [model, *(_chunk_document_text(c) for c in _INDEXABLE_CHUNKS)]
    raw = "\n---\n".join(payload).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def _normalize_vector(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0.0:
        return vec
    return [v / norm for v in vec]


def _cosine_similarity_unit(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    return sum(x * y for x, y in zip(a, b))


async def _fetch_embeddings(
    settings: Settings,
    texts: list[str],
    *,
    timeout: float = 12.0,
) -> list[list[float]] | None:
    if not settings.embeddings_configured or not texts:
        return None

    base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    url = f"{base}/embeddings"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_embedding_model,
                    "input": texts,
                },
            )
            response.raise_for_status()
            data = response.json()

        items = data.get("data") or []
        if len(items) != len(texts):
            return None
        # Ensure original index order
        items_sorted = sorted(items, key=lambda item: item.get("index", 0))
        vectors = [_normalize_vector([float(x) for x in item["embedding"]]) for item in items_sorted]
        return vectors
    except Exception as exc:
        logger.warning("Embeddings request failed (%s); falling back to keyword RAG.", type(exc).__name__)
        return None


def _load_disk_cache(cache_file: Path, expected_fingerprint: str) -> dict[str, list[float]] | None:
    if not cache_file.exists():
        return None
    try:
        raw = json.loads(cache_file.read_text(encoding="utf-8"))
        if raw.get("fingerprint") != expected_fingerprint:
            return None
        vectors = raw.get("vectors")
        if isinstance(vectors, dict) and len(vectors) == len(_INDEXABLE_CHUNKS):
            return {k: [float(x) for x in v] for k, v in vectors.items()}
    except Exception:
        return None
    return None


def _save_disk_cache(
    cache_file: Path,
    fingerprint: str,
    model: str,
    vectors: dict[str, list[float]],
) -> None:
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps(
                {
                    "fingerprint": fingerprint,
                    "model": model,
                    "vectors": vectors,
                },
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
    except Exception as exc:
        logger.warning("Could not write embeddings cache file: %s", exc)


async def _get_or_build_kb_vectors(settings: Settings) -> dict[str, list[float]] | None:
    fingerprint = _compute_kb_fingerprint(settings.openai_embedding_model)
    cache_file = settings.data_dir / "kb_embeddings_cache.json"
    mem_key = (str(cache_file.resolve()), fingerprint)

    if mem_key in _MEMORY_VECTOR_CACHE:
        return _MEMORY_VECTOR_CACHE[mem_key]

    disk_vectors = _load_disk_cache(cache_file, fingerprint)
    if disk_vectors is not None:
        _MEMORY_VECTOR_CACHE[mem_key] = disk_vectors
        return disk_vectors

    docs = [_chunk_document_text(chunk) for chunk in _INDEXABLE_CHUNKS]
    fetched = await _fetch_embeddings(settings, docs, timeout=15.0)
    if fetched is None:
        return None

    vector_map = {chunk.id: vec for chunk, vec in zip(_INDEXABLE_CHUNKS, fetched)}
    _MEMORY_VECTOR_CACHE[mem_key] = vector_map
    _save_disk_cache(cache_file, fingerprint, settings.openai_embedding_model, vector_map)
    logger.info(
        "Built and cached %d knowledge-base embeddings with %s.",
        len(vector_map),
        settings.openai_embedding_model,
    )
    return vector_map


async def retrieve_semantic_chunks(
    settings: Settings,
    query: str,
    *,
    top_k: int = 3,
    min_score: float = 0.30,
) -> list[tuple[KnowledgeChunk, float]]:
    """Returns top semantically similar KnowledgeChunks using OpenAI-compatible embeddings."""
    if not settings.embeddings_configured or not (query or "").strip():
        return []

    kb_vectors = await _get_or_build_kb_vectors(settings)
    if not kb_vectors:
        return []

    query_vecs = await _fetch_embeddings(settings, [query.strip()], timeout=8.0)
    if not query_vecs:
        return []
    q_vec = query_vecs[0]

    scored: list[tuple[KnowledgeChunk, float]] = []
    for chunk in _INDEXABLE_CHUNKS:
        c_vec = kb_vectors.get(chunk.id)
        if not c_vec:
            continue
        sim = _cosine_similarity_unit(q_vec, c_vec)
        if sim >= min_score:
            scored.append((chunk, sim))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]
