"""Indexing pipeline: PDF -> page texts -> chunks -> embeddings -> pgvector.

The pipeline runs in the Celery worker (``apps/documents/tasks.py``). Redis only
carries "index document N" messages; the document row is the source of truth. A
task first claims its document with a conditional UPDATE (pending -> extracting),
so a duplicated or stale message can never index the same document twice.
"""

from __future__ import annotations

import contextlib
import logging
import time
from typing import Any

import numpy as np
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.documents.models import Document, DocumentChunk
from apps.documents.services.indexing_queue import enqueue_indexing
from apps.documents.services.pdf_extraction import PdfExtractionError, extract_pages
from apps.search.services.chunking import TextChunker
from apps.search.services.embedding import EmbeddingService, get_embedding_service
from apps.search.services.highlighting import pack_vectors, sentence_texts

logger = logging.getLogger(__name__)

_BULK_CREATE_BATCH = 500


class DocumentDeletedError(Exception):
    """The document was deleted while it was being processed."""


def _update(document_id: int, **fields: Any) -> None:
    """UPDATE a document row without ever re-inserting a deleted one (unlike save())."""
    fields.setdefault("updated_at", timezone.now())
    if Document.objects.filter(pk=document_id).update(**fields) == 0:
        raise DocumentDeletedError(document_id)


def claim_document(document_id: int) -> bool:
    """Atomically move a pending document to "extracting". False if it is not pending.

    Only one of several messages for the same document can win this UPDATE.
    """
    claimed = Document.objects.filter(pk=document_id, status=Document.Status.PENDING).update(
        status=Document.Status.EXTRACTING,
        progress=0,
        error_message="",
        processing_started_at=timezone.now(),
        updated_at=timezone.now(),
    )
    return claimed == 1


def requeue_interrupted_documents() -> int:
    """Return documents left half-processed by a crashed worker to "pending".

    Called once when the worker starts. The deployment runs a single worker process
    (see docker-compose.yml), so nothing else can be processing them at that moment.
    """
    count = Document.objects.filter(
        status__in=[Document.Status.EXTRACTING, Document.Status.INDEXING]
    ).update(status=Document.Status.PENDING, progress=0, updated_at=timezone.now())
    if count:
        logger.warning("Re-queued %d interrupted document(s)", count)
    return count


def requeue_outdated_documents(model_id: str) -> int:
    """Mark documents whose vectors were produced by another model as "pending".

    Vectors of different models are not comparable, so after EMBEDDING_MODEL or
    EMBEDDING_ONNX_FILE changes every ready document is indexed again by the worker.
    Ready documents are not being processed, so this is safe at any time.
    """
    count = (
        Document.objects.filter(status=Document.Status.READY)
        .exclude(embedding_model=model_id)
        .update(status=Document.Status.PENDING, progress=0, updated_at=timezone.now())
    )
    if count:
        logger.warning("Re-queued %d document(s) indexed with another model", count)
    return count


def enqueue_pending_documents() -> int:
    """Send a message for every pending document (oldest first).

    Covers messages that never reached Redis (broker down during an upload) or were
    lost with it. Duplicates are harmless: only one task can claim a document.
    """
    ids = list(
        Document.objects.filter(status=Document.Status.PENDING)
        .order_by("created_at", "pk")
        .values_list("pk", flat=True)
    )
    enqueue_indexing(*ids)
    return len(ids)


def _sentence_plan(chunks: list[Any]) -> tuple[list[list[str]], list[str]]:
    """Sentences of every chunk and the unique sentences of the document.

    Overlapping chunks share sentences; each distinct sentence is embedded once.
    """
    per_chunk = [sentence_texts(chunk.text) for chunk in chunks]
    unique = list(dict.fromkeys(sentence for sentences in per_chunk for sentence in sentences))
    return per_chunk, unique


def build_chunker(embedder: EmbeddingService) -> TextChunker:
    return TextChunker(
        count_tokens=embedder.count_tokens,
        max_tokens=settings.CHUNK_MAX_TOKENS,
        overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
        min_tokens=settings.CHUNK_MIN_TOKENS,
    )


def index_document(document_id: int, embedder: EmbeddingService | None = None) -> Document | None:
    """Run the full pipeline for one document. Never raises for document-level errors.

    Returns the refreshed document, or None if it was deleted in the meantime.
    """
    embedder = embedder or get_embedding_service()
    started = time.perf_counter()
    try:
        document = Document.objects.get(pk=document_id)
        _update(document_id, status=Document.Status.EXTRACTING, progress=0, error_message="")

        if not document.file or not document.file.storage.exists(document.file.name):
            raise PdfExtractionError("PDF fayl serverda topilmadi. Hujjatni qayta yuklang.")
        extraction = extract_pages(document.file.path)
        chunks = build_chunker(embedder).split_pages(extraction.text_pages)
        if not chunks:
            raise PdfExtractionError("Hujjatdan qidiruv uçun yaroqli matn parçalari olinmadi.")
        _update(
            document_id,
            status=Document.Status.INDEXING,
            page_count=extraction.page_count,
            pages_without_text=extraction.pages_without_text,
        )

        def report_progress(done: int, total: int) -> None:
            _update(document_id, progress=int(done * 100 / total))

        # Chunk vectors (for search) and sentence vectors (for highlighting) are
        # computed in one pass, so the progress bar covers both.
        per_chunk, unique_sentences = (
            _sentence_plan(chunks)
            if settings.SEARCH_HIGHLIGHT_SENTENCES
            else ([[]] * len(chunks), [])
        )
        all_vectors = embedder.embed_passages(
            [chunk.text for chunk in chunks] + unique_sentences, report_progress
        )
        vectors = all_vectors[: len(chunks)]
        sentence_row = {
            sentence: all_vectors[len(chunks) + row]
            for row, sentence in enumerate(unique_sentences)
        }

        with transaction.atomic():
            # Lock the row: a concurrent delete waits for us or we see it is gone.
            locked = Document.objects.select_for_update().filter(pk=document_id).first()
            if locked is None:
                raise DocumentDeletedError(document_id)
            DocumentChunk.objects.filter(document_id=document_id).delete()
            DocumentChunk.objects.bulk_create(
                [
                    DocumentChunk(
                        document_id=document_id,
                        page_number=chunk.page_number,
                        chunk_index=index,
                        text=chunk.text,
                        token_count=chunk.token_count,
                        embedding=vector,
                        sentence_embeddings=(
                            pack_vectors(np.stack([sentence_row[s] for s in sentences]))
                            if sentences
                            else None
                        ),
                    )
                    for index, (chunk, vector, sentences) in enumerate(
                        zip(chunks, vectors, per_chunk, strict=True)
                    )
                ],
                batch_size=_BULK_CREATE_BATCH,
            )
            _update(
                document_id,
                status=Document.Status.READY,
                progress=100,
                chunk_count=len(chunks),
                embedding_model=embedder.model_id,
                indexed_at=timezone.now(),
                error_message="",
            )
        logger.info(
            "Indexed document %s: %d pages, %d chunks, %d sentences in %.1fs",
            document_id,
            extraction.page_count,
            len(chunks),
            len(unique_sentences),
            time.perf_counter() - started,
        )
    except (Document.DoesNotExist, DocumentDeletedError):
        logger.info("Document %s was deleted during indexing; skipped", document_id)
        return None
    except PdfExtractionError as exc:
        _fail(document_id, str(exc))
    except Exception as exc:
        logger.exception("Indexing of document %s failed", document_id)
        _fail(
            document_id,
            f"Kutilmagan xatolik yuz berdi ({type(exc).__name__}). Qayta urinib köring.",
        )
    return Document.objects.filter(pk=document_id).first()


def _fail(document_id: int, message: str) -> None:
    logger.warning("Document %s failed: %s", document_id, message)
    with contextlib.suppress(DocumentDeletedError):
        _update(document_id, status=Document.Status.FAILED, progress=0, error_message=message)
