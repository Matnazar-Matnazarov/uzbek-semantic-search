"""Download (if needed) and load the embedding model once, so later starts are fast."""

from __future__ import annotations

import time
from typing import Any

from django.core.management.base import BaseCommand

from apps.search.services.embedding import get_embedding_service


class Command(BaseCommand):
    help = "Download the embedding model into the Hugging Face cache and verify it."

    def handle(self, *args: Any, **options: Any) -> None:
        embedder = get_embedding_service()
        started = time.perf_counter()
        vector = embedder.embed_query("ish haqi qanday hisoblanadi")
        self.stdout.write(
            self.style.SUCCESS(
                f"Model {embedder.model_name} is ready: dimension={vector.shape[0]}, "
                f"took {time.perf_counter() - started:.1f}s"
            )
        )
