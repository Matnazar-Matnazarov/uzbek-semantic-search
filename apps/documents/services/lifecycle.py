"""Document lifecycle operations that do not involve the embedding model."""

from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from apps.documents.models import Document
from apps.documents.services.indexing_queue import enqueue_indexing

logger = logging.getLogger(__name__)


def delete_document(document: Document) -> None:
    """Delete the document, its chunks (FK cascade) and, after commit, its PDF file."""
    storage, name = document.file.storage, document.file.name
    with transaction.atomic():
        document.delete()
        if name:
            transaction.on_commit(lambda: storage.delete(name))
    logger.info("Deleted document file %s", name)


def request_reindex(document: Document) -> bool:
    """Queue a finished (ready or failed) document for indexing again.

    The conditional UPDATE makes this safe against double clicks and against a
    document that is already being processed. Returns False if nothing changed.
    """
    updated = Document.objects.filter(
        pk=document.pk, status__in=[Document.Status.READY, Document.Status.FAILED]
    ).update(
        status=Document.Status.PENDING, progress=0, error_message="", updated_at=timezone.now()
    )
    if updated == 1:
        enqueue_indexing(document.pk)
    return updated == 1
