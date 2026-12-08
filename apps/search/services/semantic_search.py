"""Semantic (vector) search over indexed document chunks.

Pipeline: validate query -> embed with the "query: " prefix -> exact cosine
search in PostgreSQL (pgvector ``<=>``) -> collapse overlapping hits from the
same page -> top N results ordered by similarity.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field, replace

import numpy as np
from django.conf import settings
from pgvector.django import CosineDistance

from apps.documents.models import Document, DocumentChunk
from apps.search.services.embedding import EmbeddingService, get_embedding_service
from apps.search.services.highlighting import (
    HighlightedText,
    highlight_best_sentence,
    unpack_vectors,
)
from apps.search.services.text_normalization import collapse_whitespace, normalize_unicode

logger = logging.getLogger(__name__)


class InvalidQueryError(ValueError):
    """``str(exc)`` is a user-facing Uzbek message."""


@dataclass(frozen=True)
class SearchResult:
    rank: int
    document_id: int
    document_name: str
    page_number: int
    chunk_id: int
    text: str
    similarity: float  # cosine similarity in [-1, 1]
    highlighted: HighlightedText | None = None

    @property
    def similarity_percent(self) -> float:
        """Cosine similarity expressed as a percentage, without any rescaling."""
        return round(self.similarity * 100, 1)


@dataclass
class SearchResponse:
    query: str
    results: list[SearchResult] = field(default_factory=list)
    searched_chunks: int = 0
    ready_documents: int = 0
    elapsed_ms: float = 0.0


def clean_query(raw_query: str) -> str:
    query = collapse_whitespace(normalize_unicode(raw_query or "").replace("\n", " "))
    if len(query) < settings.SEARCH_MIN_QUERY_LENGTH:
        raise InvalidQueryError("Sörov juda qisqa: kamida 2 ta belgi kiriting.")
    if len(query) > settings.SEARCH_MAX_QUERY_LENGTH:
        raise InvalidQueryError(
            f"Sörov juda uzun: {settings.SEARCH_MAX_QUERY_LENGTH} belgidan oşmasin."
        )
    if not any(char.isalnum() for char in query):
        raise InvalidQueryError("Sörovda kamida bitta harf yoki raqam bölişi kerak.")
    return query


def semantic_search(
    raw_query: str,
    limit: int | None = None,
    embedder: EmbeddingService | None = None,
    highlight: bool | None = None,
) -> SearchResponse:
    started = time.perf_counter()
    query = clean_query(raw_query)
    limit = limit or settings.SEARCH_RESULT_LIMIT
    service = embedder or get_embedding_service()
    highlight = settings.SEARCH_HIGHLIGHT_SENTENCES if highlight is None else highlight

    response = SearchResponse(query=query)
    ready_chunks = DocumentChunk.objects.filter(document__status=Document.Status.READY)
    response.ready_documents = Document.objects.filter(status=Document.Status.READY).count()
    if response.ready_documents == 0:
        response.elapsed_ms = (time.perf_counter() - started) * 1000
        return response
    response.searched_chunks = ready_chunks.count()

    query_vector = service.embed_query(query)
    # Exact (sequential) cosine search: for a few thousand chunks this is a few
    # milliseconds and, unlike an ANN index, never misses a relevant chunk.
    candidates = (
        ready_chunks.annotate(distance=CosineDistance("embedding", query_vector.tolist()))
        .select_related("document")
        .only(
            "id",
            "page_number",
            "text",
            "document__id",
            "document__original_filename",
        )
        .order_by("distance", "id")[: max(settings.SEARCH_CANDIDATE_LIMIT, limit)]
    )

    seen_pages: set[tuple[int, int]] = set()
    seen_texts: set[str] = set()
    for chunk in candidates:
        # Overlapping chunks of the same page are near-duplicates: keep the best one.
        # The order is preserved, so a result is never promoted above a better one.
        page_key = (chunk.document_id, chunk.page_number)
        text_key = " ".join(chunk.text.lower().split())
        if page_key in seen_pages or text_key in seen_texts:
            continue
        seen_pages.add(page_key)
        seen_texts.add(text_key)
        response.results.append(
            SearchResult(
                rank=len(response.results) + 1,
                document_id=chunk.document_id,
                document_name=chunk.document.original_filename,
                page_number=chunk.page_number,
                chunk_id=chunk.id,
                text=chunk.text,
                similarity=1.0 - float(chunk.distance),
            )
        )
        if len(response.results) >= limit:
            break

    if highlight and response.results:
        response.results = _with_highlights(response.results, query_vector)

    response.elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "search query=%r results=%d chunks=%d took=%.0fms",
        query,
        len(response.results),
        response.searched_chunks,
        response.elapsed_ms,
    )
    return response


def _with_highlights(results: list[SearchResult], query_vector: np.ndarray) -> list[SearchResult]:
    """Attach the sentence most similar to the query; failures never break the search.

    Sentence vectors were stored at indexing time, so this is one small query for the
    final results and a dot product per result: no model call.
    """
    try:
        stored = dict(
            DocumentChunk.objects.filter(id__in=[r.chunk_id for r in results]).values_list(
                "id", "sentence_embeddings"
            )
        )
        return [
            replace(
                result,
                highlighted=highlight_best_sentence(
                    result.text,
                    unpack_vectors(stored.get(result.chunk_id), len(query_vector)),
                    query_vector,
                ),
            )
            for result in results
        ]
    except Exception:
        logger.exception("Sentence highlighting failed; returning plain results")
        return results
