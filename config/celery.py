"""Celery application: background indexing of uploaded PDF documents.

Redis is only the message transport. The document row in PostgreSQL stays the
source of truth for the indexing state, so a lost or duplicated message can
never lose or double-index a document (see apps/documents/tasks.py).
"""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
