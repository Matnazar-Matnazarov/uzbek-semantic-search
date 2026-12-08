from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest


def app_settings(request: HttpRequest) -> dict[str, Any]:
    return {
        "MAX_UPLOAD_SIZE_MB": settings.MAX_UPLOAD_SIZE_MB,
        "MAX_FILES_PER_UPLOAD": settings.MAX_FILES_PER_UPLOAD,
        "EMBEDDING_MODEL": settings.EMBEDDING_MODEL,
    }
