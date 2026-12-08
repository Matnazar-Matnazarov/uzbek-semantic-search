"""Gunicorn settings. Every worker process loads the embedding model once, after fork."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = int(os.environ.get("WEB_WORKERS", "1"))
threads = int(os.environ.get("WEB_THREADS", "4"))
worker_class = "gthread"
timeout = int(os.environ.get("WEB_TIMEOUT", "120"))
graceful_timeout = 30
accesslog = "-"
errorlog = "-"
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1")


def post_worker_init(worker):
    """Load the model before the first request instead of during it."""
    from apps.search.services.embedding import get_embedding_service

    try:
        get_embedding_service().warmup()
    except Exception:  # the app still serves pages; search reports the error
        worker.log.exception("Embedding model warm-up failed")
