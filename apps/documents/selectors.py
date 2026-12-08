"""Read-only queries used by views and templates."""

from __future__ import annotations

from dataclasses import dataclass

from django.db.models import QuerySet

from apps.documents.models import Document


def list_documents() -> QuerySet[Document]:
    # The list never needs chunk rows, so no join or N+1 query is involved.
    return Document.objects.order_by("-created_at", "-pk")


@dataclass(frozen=True)
class LibraryStats:
    total: int
    ready: int
    processing: int
    failed: int
    chunks: int

    @property
    def has_processing(self) -> bool:
        return self.processing > 0


def library_stats() -> LibraryStats:
    rows = list(Document.objects.values_list("status", "chunk_count"))
    statuses = [status for status, _ in rows]
    return LibraryStats(
        total=len(rows),
        ready=statuses.count(Document.Status.READY),
        processing=sum(statuses.count(s) for s in Document.PROCESSING_STATUSES),
        failed=statuses.count(Document.Status.FAILED),
        chunks=sum(chunks for status, chunks in rows if status == Document.Status.READY),
    )
