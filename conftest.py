"""Shared pytest fixtures.

Unit tests never load the real neural model: ``FakeEmbeddingService`` produces
deterministic bag-of-words vectors, so ordering and storage logic can be tested
quickly and reproducibly. Real-model tests live in tests/test_model_integration.py.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator

import numpy as np
import pymupdf
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.search.services.embedding import EmbeddingService, set_embedding_service

DIMENSION = 384
_WORD_RE = re.compile(r"\w+", re.UNICODE)


class FakeEmbeddingService(EmbeddingService):
    """EmbeddingService with the neural network replaced by hashed bag-of-words vectors."""

    def __init__(self, batch_size: int = 4) -> None:
        super().__init__(model_name="fake/bag-of-words", dimension=DIMENSION, batch_size=batch_size)
        self.encoded_inputs: list[list[str]] = []

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def _encode(self, inputs: list[str]) -> np.ndarray:
        self.encoded_inputs.append(list(inputs))
        vectors = np.zeros((len(inputs), DIMENSION), dtype=np.float32)
        for row, text in enumerate(inputs):
            words = _WORD_RE.findall(text.lower().split(": ", 1)[-1])
            for word in words:
                stem = word[:5]  # crude stemming so "haqi"/"haqqi" style variants overlap
                bucket = int(hashlib.md5(stem.encode()).hexdigest(), 16) % DIMENSION
                vectors[row, bucket] += 1.0
            norm = np.linalg.norm(vectors[row])
            if norm == 0:
                vectors[row, 0] = 1.0
            else:
                vectors[row] /= norm
        return vectors


@pytest.fixture
def fake_embedder() -> Iterator[FakeEmbeddingService]:
    service = FakeEmbeddingService()
    set_embedding_service(service)
    yield service
    set_embedding_service(None)


@pytest.fixture(autouse=True, scope="session")
def _no_redis() -> None:
    """Messages sent by mistake in a test go to an in-memory broker, never to Redis."""
    from config.celery import app

    app.conf.broker_url = "memory://"


@pytest.fixture(autouse=True)
def _isolated_media(settings, tmp_path) -> None:
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


def build_pdf(pages: list[str | None], image_pages: tuple[int, ...] = ()) -> bytes:
    """Create a PDF in memory. ``None`` produces an empty page.

    Pages whose (0-based) index is in ``image_pages`` get an embedded image
    instead of text, imitating a scanned page.
    """
    document = pymupdf.open()
    for index, text in enumerate(pages):
        page = document.new_page(width=595, height=842)
        if index in image_pages:
            pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
            pixmap.clear_with(200)
            page.insert_image(pymupdf.Rect(50, 50, 300, 300), pixmap=pixmap)
            continue
        if text:
            page.insert_textbox(pymupdf.Rect(50, 50, 545, 800), text, fontsize=11)
    data = document.tobytes()
    document.close()
    return data


@pytest.fixture
def make_pdf() -> Callable[..., bytes]:
    return build_pdf


@pytest.fixture
def make_upload() -> Callable[..., SimpleUploadedFile]:
    def _make(
        name: str = "hujjat.pdf",
        pages: list[str | None] | None = None,
        content: bytes | None = None,
        content_type: str = "application/pdf",
    ) -> SimpleUploadedFile:
        if content is None:
            content = build_pdf(
                pages or ["Xodimning oylik ish haqi tarif stavkasi asosida aniqlanadi."]
            )
        return SimpleUploadedFile(name, content, content_type=content_type)

    return _make
