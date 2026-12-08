"""Validation and storage of uploaded PDF files."""

from __future__ import annotations

import hashlib
import logging
import unicodedata
from pathlib import PurePath

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction

from apps.documents.models import Document
from apps.documents.services.indexing_queue import enqueue_indexing
from apps.documents.services.pdf_extraction import PdfExtractionError, count_pages

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/acrobat",
    # Some clients (curl, older browsers) send a generic type; the real check is the signature.
    "application/octet-stream",
}
PDF_SIGNATURE = b"%PDF-"
# The PDF spec allows a few bytes of garbage before the header.
SIGNATURE_SEARCH_WINDOW = 1024


class UploadRejectedError(Exception):
    """``str(exc)`` is a user-facing Uzbek message."""


class DuplicateDocumentError(UploadRejectedError):
    def __init__(self, existing: Document) -> None:
        self.existing = existing
        super().__init__(f"Bu fayl avval yuklangan: «{existing.original_filename}».")


def display_filename(name: str) -> str:
    """User-visible file name: base name only, no control characters, bounded length."""
    base = PurePath(name.replace("\\", "/")).name
    base = "".join(ch for ch in unicodedata.normalize("NFC", base) if ch.isprintable()).strip()
    if not base:
        base = "hujjat.pdf"
    if len(base) > 255:
        stem, _, suffix = base.rpartition(".")
        base = f"{stem[: 250 - len(suffix)]}.{suffix}" if stem else base[:255]
    return base


def _read_head(uploaded: UploadedFile) -> bytes:
    uploaded.seek(0)
    head = uploaded.read(SIGNATURE_SEARCH_WINDOW)
    uploaded.seek(0)
    return head


def _sha256(uploaded: UploadedFile) -> str:
    digest = hashlib.sha256()
    uploaded.seek(0)
    for block in uploaded.chunks():
        digest.update(block)
    uploaded.seek(0)
    return digest.hexdigest()


def _page_count(uploaded: UploadedFile) -> int:
    temporary_path = getattr(uploaded, "temporary_file_path", None)
    if callable(temporary_path):
        return count_pages(temporary_path())
    uploaded.seek(0)
    data = uploaded.read()
    uploaded.seek(0)
    return count_pages(data)


def validate_pdf(uploaded: UploadedFile) -> tuple[str, int]:
    """Validate an uploaded file and return ``(sha256, page_count)``."""
    name = uploaded.name or ""
    if not name.lower().endswith(".pdf"):
        raise UploadRejectedError("Faqat PDF fayllarni yuklaş mumkin (.pdf kengaytmasi).")
    if uploaded.size is None or uploaded.size == 0:
        raise UploadRejectedError("Fayl böş.")
    if uploaded.size > settings.MAX_UPLOAD_SIZE:
        raise UploadRejectedError(
            f"Fayl hajmi {settings.MAX_UPLOAD_SIZE_MB} MB dan oşmasligi kerak."
        )
    content_type = (uploaded.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise UploadRejectedError("Fayl turi PDF emas.")
    if PDF_SIGNATURE not in _read_head(uploaded):
        raise UploadRejectedError("Fayl tarkibi PDF formatiga mos emas.")

    try:
        page_count = _page_count(uploaded)
    except PdfExtractionError as exc:
        raise UploadRejectedError(str(exc)) from exc
    if page_count > settings.MAX_PDF_PAGES:
        raise UploadRejectedError(
            f"Sahifalar soni {settings.MAX_PDF_PAGES} tadan oşmasligi kerak "
            f"(faylda {page_count} ta)."
        )
    return _sha256(uploaded), page_count


def create_document(uploaded: UploadedFile) -> Document:
    """Validate, store and register a PDF. The document is queued for indexing."""
    sha256, page_count = validate_pdf(uploaded)

    existing = Document.objects.filter(sha256=sha256).first()
    if existing is not None:
        raise DuplicateDocumentError(existing)

    document = Document(
        original_filename=display_filename(uploaded.name or ""),
        file_size=uploaded.size,
        sha256=sha256,
        page_count=page_count,
        status=Document.Status.PENDING,
    )
    # The file is written first; if the row cannot be inserted the file is removed,
    # so the storage never contains files without a database record.
    document.file.save("upload.pdf", uploaded, save=False)
    try:
        with transaction.atomic():
            document.save()
            enqueue_indexing(document.pk)
    except IntegrityError as exc:
        document.file.delete(save=False)
        concurrent = Document.objects.filter(sha256=sha256).first()
        if concurrent is not None:
            raise DuplicateDocumentError(concurrent) from exc
        raise
    except Exception:
        document.file.delete(save=False)
        raise
    logger.info("Uploaded document %s (%s pages)", document.pk, page_count)
    return document
