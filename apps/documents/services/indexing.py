"""Indexing pipeline: PDF -> page texts -> chunks -> embeddings -> pgvector.

The pipeline is executed by the ``run_indexer`` worker process (see
``management/commands/run_indexer.py``). The database row is the job queue:
a document in the ``pending`` state is claimed with ``SELECT ... FOR UPDATE
SKIP LOCKED``, so two workers can never process the same document.
"""

from __future__ import annotations

import contextlib
import logging
import time
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.documents.models import Document, DocumentChunk
from apps.documents.services.pdf_extraction import PdfExtractionError, extract_pages
from apps.search.services.chunking import TextChunker
from apps.search.services.embedding import EmbeddingService, get_embedding_service

logger = logging.getLogger(__name__)

_BULK_CREATE_BATCH = 500


class DocumentDeletedError(Exception):
    """The document was deleted while it was being processed."""


def _update(document_id: int, **fields: Any) -> None:
    """UPDATE a document row without ever re-inserting a deleted one (unlike save())."""
    fields.setdefault("updated_at", timezone.now())
    if Document.objects.filter(pk=document_id).update(**fields) == 0:
        raise DocumentDeletedError(document_id)


def claim_next_document() -> Document | None:
    """Atomically take the oldest pending document and mark it as being extracted."""
    with transaction.atomic():
        document = (
            Document.objects.select_for_update(skip_locked=True)
            .filter(status=Document.Status.PENDING)
            .order_by("created_at", "pk")
            .first()
        )
        if document is None:
            return None
        document.status = Document.Status.EXTRACTING
        document.progress = 0
        document.error_message = ""
        document.processing_started_at = timezone.now()
        document.save(
            update_fields=[
                "status",
                "progress",
                "error_message",
                "processing_started_at",
                "updated_at",
            ]
        )
    return document


def requeue_interrupted_documents() -> int:
    """Return documents left half-processed by a crashed worker to the queue.

    Called once when the (single) worker starts, so nothing else can be
    processing these documents at that moment.
    """
    count = Document.objects.filter(
        status__in=[Document.Status.EXTRACTING, Document.Status.INDEXING]
    ).update(status=Document.Status.PENDING, progress=0, updated_at=timezone.now())
    if count:
        logger.warning("Re-queued %d interrupted document(s)", count)
    return count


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
            raise PdfExtractionError("Hujjatdan qidiruv uchun yaroqli matn parchalari olinmadi.")
        _update(
            document_id,
            status=Document.Status.INDEXING,
            page_count=extraction.page_count,
            pages_without_text=extraction.pages_without_text,
        )

        def report_progress(done: int, total: int) -> None:
            _update(document_id, progress=int(done * 100 / total))

        vectors = embedder.embed_passages([chunk.text for chunk in chunks], report_progress)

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
                    )
                    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
                ],
                batch_size=_BULK_CREATE_BATCH,
            )
            _update(
                document_id,
                status=Document.Status.READY,
                progress=100,
                chunk_count=len(chunks),
                embedding_model=embedder.model_name,
                indexed_at=timezone.now(),
                error_message="",
            )
        logger.info(
            "Indexed document %s: %d pages, %d chunks in %.1fs",
            document_id,
            extraction.page_count,
            len(chunks),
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
            f"Kutilmagan xatolik yuz berdi ({type(exc).__name__}). Qayta urinib ko'ring.",
        )
    return Document.objects.filter(pk=document_id).first()


def _fail(document_id: int, message: str) -> None:
    logger.warning("Document %s failed: %s", document_id, message)
    with contextlib.suppress(DocumentDeletedError):
        _update(document_id, status=Document.Status.FAILED, progress=0, error_message=message)
