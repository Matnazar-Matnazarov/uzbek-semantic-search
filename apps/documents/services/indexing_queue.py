"""Sending "index this document" messages to the Celery worker."""

from __future__ import annotations

import logging

from django.db import transaction
from kombu.exceptions import OperationalError as BrokerError

logger = logging.getLogger(__name__)


def enqueue_indexing(*document_ids: int) -> None:
    """Queue documents for indexing once the current transaction commits.

    Sending after commit guarantees the worker sees the pending row. If Redis is
    unreachable the upload still succeeds: the document stays "pending" and the
    worker queues it again when it starts (``enqueue_pending_documents``).
    """
    if not document_ids:
        return

    def send() -> None:
        from apps.documents.tasks import index_document_task

        for document_id in document_ids:
            try:
                index_document_task.delay(document_id)
            except BrokerError:
                logger.exception(
                    "Could not queue document %s (is Redis running?); it stays pending",
                    document_id,
                )
                return

    transaction.on_commit(send)
