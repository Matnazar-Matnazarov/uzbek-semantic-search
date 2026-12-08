"""Background worker that indexes pending documents.

Usage:
    python manage.py run_indexer          # run forever (Docker "worker" service)
    python manage.py run_indexer --once   # process the current queue and exit
"""

from __future__ import annotations

import contextlib
import ctypes
import gc
import logging
import signal
import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.documents.services.indexing import (
    claim_next_document,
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


class Command(BaseCommand):
    help = "Index pending PDF documents (extract text, chunk, embed, store vectors)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--once", action="store_true", help="Process the queue once and exit.")

    def handle(self, *args: Any, once: bool = False, **options: Any) -> None:
        self._stopping = False
        previous = {
            sig: signal.signal(sig, self._request_stop) for sig in (signal.SIGTERM, signal.SIGINT)
        }
        try:
            self._run(once)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    def _run(self, once: bool) -> None:
        embedder = get_embedding_service()
        if not once:
            # Only the long-running worker may assume nothing else is processing documents.
            requeue_interrupted_documents()
            requeue_outdated_documents(embedder.model_id)
        self.stdout.write(f"Loading embedding model {embedder.model_id} ...")
        embedder.warmup()  # downloads the model on the very first start
        self.stdout.write(self.style.SUCCESS("Indexer is ready."))

        while not self._stopping:
            close_old_connections()
            document = claim_next_document()
            if document is not None:
                self.stdout.write(f"Indexing document {document.pk}: {document.original_filename}")
                result = index_document(document.pk, embedder)
                if result is not None:
                    self.stdout.write(f"  -> {result.status} ({result.chunk_count} chunks)")
                release_memory()
                continue
            if once:
                break
            time.sleep(settings.INDEXER_POLL_INTERVAL)
        self.stdout.write("Indexer stopped.")

    def _request_stop(self, signum: int, frame: Any) -> None:
        logger.info("Received signal %s, finishing the current document and stopping", signum)
        self._stopping = True
