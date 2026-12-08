"""PDF inspection and page-by-page text extraction with PyMuPDF."""

from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from apps.search.services.text_normalization import (
    collapse_whitespace,
    looks_garbled,
    normalize_unicode,
)

logger = logging.getLogger(__name__)

# Text with fewer meaningful characters than this is treated as "no text".
MIN_PAGE_TEXT_CHARS = 20

_EXTRACT_FLAGS = (
    pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_MEDIABOX_CLIP | pymupdf.TEXT_DEHYPHENATE
)
_PAGE_NUMBER_RE = re.compile(r"^[\W_]*(?:\d{1,4}|[ivxlcdm]{1,6})[\W_]*$", re.IGNORECASE)
_DIGITS_RE = re.compile(r"\d+")
# Table-of-contents dot leaders ("1.4. Inflyatsiya ............ 18") and similar fillers.
_LEADER_RE = re.compile(r"(?:\s*[.…·_]\s*){4,}")
_MAX_FURNITURE_LENGTH = 120


class PdfExtractionError(Exception):
    """Raised for PDFs that cannot be processed. ``str(exc)`` is a user-facing Uzbek message."""


@dataclass(frozen=True)
class PageText:
    page_number: int  # 1-based physical page number
    text: str  # paragraphs separated by blank lines
    has_images: bool = False

    @property
    def has_text(self) -> bool:
        return len(re.sub(r"\W", "", self.text)) >= MIN_PAGE_TEXT_CHARS


@dataclass
class ExtractionResult:
    page_count: int
    pages: list[PageText] = field(default_factory=list)

    @property
    def text_pages(self) -> list[PageText]:
        return [page for page in self.pages if page.has_text]

    @property
    def pages_without_text(self) -> int:
        return self.page_count - len(self.text_pages)


def _open(source: str | Path | bytes) -> pymupdf.Document:
    try:
        if isinstance(source, bytes):
            document = pymupdf.open(stream=source, filetype="pdf")
        else:
            document = pymupdf.open(str(source), filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several unrelated exception types
        raise PdfExtractionError("Fayl buzilgan yoki haqiqiy PDF emas.") from exc
    if not document.is_pdf:
        document.close()
        raise PdfExtractionError("Fayl PDF formatida emas.")
    if document.needs_pass:
        document.close()
        raise PdfExtractionError("PDF parol bilan himoyalangan. Parolsiz nusxasini yuklang.")
    if document.page_count == 0:
        document.close()
        raise PdfExtractionError("PDF faylda birorta ham sahifa yo'q.")
    return document


def count_pages(source: str | Path | bytes) -> int:
    """Open the PDF to validate it and return its page count."""
    document = _open(source)
    try:
        return document.page_count
    finally:
        document.close()


def _furniture_key(block: str) -> str:
    """Key used to detect running headers/footers: digits are ignored (page numbers vary)."""
    return _DIGITS_RE.sub("#", block.lower())


def _page_blocks(page: pymupdf.Page) -> list[str]:
    blocks: list[str] = []
    for block in page.get_text("blocks", flags=_EXTRACT_FLAGS, sort=True):
        if block[6] != 0:  # 0 = text block, 1 = image block
            continue
        # Lines inside one block belong to the same paragraph.
        text = normalize_unicode(block[4]).replace("\n", " ")
        text = collapse_whitespace(_LEADER_RE.sub(" ", text))
        if not text or _PAGE_NUMBER_RE.match(text) or looks_garbled(text):
            continue
        blocks.append(text)
    return blocks


def extract_pages(source: str | Path | bytes) -> ExtractionResult:
    """Extract normalised text for every page, preserving physical page numbers.

    Running headers and footers (short blocks repeated on many pages) are removed
    because they add identical noise to many chunks.
    """
    document = _open(source)
    try:
        raw_pages: list[tuple[int, list[str], bool]] = []
        for index, page in enumerate(document):
            try:
                blocks = _page_blocks(page)
                has_images = bool(page.get_images(full=False))
            except Exception:
                logger.warning("Failed to read page %s", index + 1, exc_info=True)
                blocks, has_images = [], False
            raw_pages.append((index + 1, blocks, has_images))
        page_count = document.page_count
    finally:
        document.close()

    furniture = _detect_running_furniture([blocks for _, blocks, _ in raw_pages])
    result = ExtractionResult(page_count=page_count)
    for page_number, blocks, has_images in raw_pages:
        last = len(blocks) - 1
        kept = [
            block
            for position, block in enumerate(blocks)
            if not (_is_edge(position, last) and _furniture_key(block) in furniture)
        ]
        page_text = "\n\n".join(kept)
        if looks_garbled(page_text):
            # A page whose font has no Unicode mapping yields noise, not text.
            page_text = ""
        result.pages.append(
            PageText(page_number=page_number, text=page_text, has_images=has_images)
        )

    if not result.text_pages:
        if any(page.has_images for page in result.pages):
            raise PdfExtractionError(
                "PDF ichida ajratib olinadigan matn yo'q: hujjat skanerlangan (rasm) "
                "ko'rinishida. OCR hozircha qo'llab-quvvatlanmaydi."
            )
        raise PdfExtractionError("PDF faylda ajratib olinadigan matn topilmadi.")
    return result


def _is_edge(position: int, last: int) -> bool:
    return position < 2 or position > last - 2


def _detect_running_furniture(pages: list[list[str]]) -> set[str]:
    """Keys of short top/bottom blocks repeated on at least half of the pages (min. 3).

    Only the first and last two blocks of a page are considered: running headers
    and footers live there, while body text is never removed.
    """
    if len(pages) < 3:
        return set()
    counts: Counter[str] = Counter()
    for blocks in pages:
        edges = blocks[:2] + blocks[-2:]
        counts.update({_furniture_key(b) for b in edges if len(b) <= _MAX_FURNITURE_LENGTH})
    threshold = max(3, len(pages) // 2)
    return {key for key, count in counts.items() if count >= threshold}
