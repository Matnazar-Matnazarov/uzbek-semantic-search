from __future__ import annotations

import uuid
from pathlib import PurePosixPath

from django.conf import settings
from django.db import models
from pgvector.django import VectorField


def document_upload_path(instance: Document, filename: str) -> str:
    """Store uploads under a random name; the user-supplied name is never used on disk."""
    return str(PurePosixPath("documents") / f"{uuid.uuid4().hex}.pdf")


class Document(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        EXTRACTING = "extracting", "Matn ajratilmoqda"
        INDEXING = "indexing", "Indekslanmoqda"
        READY = "ready", "Tayyor"
        FAILED = "failed", "Xatolik"

    PROCESSING_STATUSES = (Status.PENDING, Status.EXTRACTING, Status.INDEXING)

    original_filename = models.CharField(max_length=255)
    file = models.FileField(upload_to=document_upload_path, max_length=255)
    file_size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64, unique=True)
    page_count = models.PositiveIntegerField(default=0)
    pages_without_text = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    progress = models.PositiveSmallIntegerField(default=0)  # 0..100 while indexing
    error_message = models.TextField(blank=True)
    embedding_model = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processing_started_at = models.DateTimeField(null=True, blank=True)
    indexed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.original_filename

    @property
    def is_processing(self) -> bool:
        return self.status in self.PROCESSING_STATUSES

    @property
    def is_ready(self) -> bool:
        return self.status == self.Status.READY

    @property
    def can_reindex(self) -> bool:
        return self.status in (self.Status.READY, self.Status.FAILED)


class DocumentChunk(models.Model):
    """A passage of one PDF page together with its embedding vector."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    page_number = models.PositiveIntegerField()  # 1-based physical page in the PDF
    chunk_index = models.PositiveIntegerField()  # position inside the document
    text = models.TextField()  # original text shown to the user
    token_count = models.PositiveIntegerField()
    embedding = VectorField(dimensions=settings.EMBEDDING_DIMENSION)
    # Vectors of the chunk's sentences (float16, row-major, one row per sentence of
    # split_sentences(text)), computed at indexing time so that highlighting the best
    # sentence of a search result costs a dot product instead of a model call.
    sentence_embeddings = models.BinaryField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["document_id", "chunk_index"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "chunk_index"], name="unique_chunk_index_per_document"
            ),
        ]
        indexes = [models.Index(fields=["document", "page_number"])]

    def __str__(self) -> str:
        return f"{self.document_id}:{self.page_number}:{self.chunk_index}"
