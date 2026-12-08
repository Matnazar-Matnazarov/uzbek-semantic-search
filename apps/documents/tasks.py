"""Celery tasks and worker hooks for background indexing.

Run the worker with (see scripts/entrypoint.sh):

    celery -A config worker --pool=solo --concurrency=1

One process, one document at a time: indexing is CPU-bound and ONNX Runtime
already uses every core, so a second process would only double the memory.
"""

from __future__ import annotations

import contextlib
import ctypes
import gc
import logging
from typing import Any

from celery import shared_task
from celery.signals import worker_ready
from django.db import OperationalError

from apps.documents.services.indexing import (
    claim_document,
    enqueue_pending_documents,
    index_document,
    requeue_interrupted_documents,
    requeue_outdated_documents,
)
from apps.search.services.embedding import get_embedding_service

logger = logging.getLogger(__name__)


def release_memory() -> None:
    """Give memory freed after a document back to the operating system.

    Text extraction and embedding of a large PDF allocate hundreds of MB. glibc keeps
    freed memory in its heaps, so an idle worker would hold the peak of the largest
    document forever; malloc_trim returns it. No-op where glibc is not available.
    """
    gc.collect()
    with contextlib.suppress(OSError, AttributeError):
        ctypes.CDLL("libc.so.6").malloc_trim(0)


@shared_task(bind=True, name="documents.index_document", max_retries=5)
def index_document_task(self: Any, document_id: int) -> str:
    """Index one document. Returns the final status (for logs)."""
    try:
        claimed = claim_document(document_id)
    except OperationalError as exc:  # database restarting: try again later
        raise self.retry(exc=exc, countdown=min(2**self.request.retries * 5, 300)) from exc
    if not claimed:
        # Another message for the same document won, or it was deleted / is not pending.
        logger.info("Document %s is not pending; message skipped", document_id)
        return "skipped"
    try:
        result = index_document(document_id)
    finally:
        release_memory()
    return result.status if result is not None else "deleted"


@worker_ready.connect
def prepare_worker(**kwargs: Any) -> None:
    """Load the model and bring the queue in line with the database on worker start."""
    embedder = get_embedding_service()
    logger.info("Loading embedding model %s ...", embedder.model_id)
    embedder.warmup()  # downloads the model on the very first start
    requeue_interrupted_documents()
    requeue_outdated_documents(embedder.model_id)
    queued = enqueue_pending_documents()
    logger.info("Indexer is ready (%d pending document(s) queued)", queued)
