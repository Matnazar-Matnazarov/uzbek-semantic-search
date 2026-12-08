"""Celery integration: queueing after commit, the indexing task and worker start-up.

No Redis is needed: ``delay`` is replaced by a recorder, and tasks run in-process
with ``apply()``.
"""

import pytest
from kombu.exceptions import OperationalError as BrokerError

from apps.documents import tasks
from apps.documents.models import Document
from apps.documents.services.indexing import index_document
from apps.documents.services.lifecycle import request_reindex
from apps.documents.services.upload import create_document

pytestmark = pytest.mark.django_db

TEXT = "Xodimning oylik ish haqi tarif stavkasi asosida aniqlanadi. " * 3


@pytest.fixture
def sent(monkeypatch) -> list[int]:
    """Document ids passed to index_document_task.delay()."""
    calls: list[int] = []
    monkeypatch.setattr(tasks.index_document_task, "delay", calls.append)
    return calls


def test_upload_is_queued_only_after_commit(make_upload, sent, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        document = create_document(make_upload(pages=[TEXT]))
        assert sent == []  # the worker must not see a row that is not committed yet
    assert len(callbacks) == 1
    assert sent == [document.pk]


def test_reindex_is_queued(make_upload, fake_embedder, sent, django_capture_on_commit_callbacks):
    document = index_document(create_document(make_upload(pages=[TEXT])).pk, fake_embedder)
    with django_capture_on_commit_callbacks(execute=True):
        assert request_reindex(document) is True
    assert sent == [document.pk]


def test_upload_succeeds_when_redis_is_down(
    make_upload, monkeypatch, django_capture_on_commit_callbacks
):
    def broker_down(document_id):
        raise BrokerError("Error 111 connecting to redis:6379. Connection refused.")

    monkeypatch.setattr(tasks.index_document_task, "delay", broker_down)
    with django_capture_on_commit_callbacks(execute=True):
        document = create_document(make_upload(pages=[TEXT]))
    # Still pending: the worker queues it again when it starts.
    assert Document.objects.get(pk=document.pk).status == Document.Status.PENDING


def test_task_indexes_pending_document(make_upload, fake_embedder):
    document = create_document(make_upload(pages=[TEXT]))
    assert tasks.index_document_task.apply(args=[document.pk]).get() == Document.Status.READY
    assert Document.objects.get(pk=document.pk).chunk_count >= 1


def test_duplicate_message_is_skipped(make_upload, fake_embedder):
    document = create_document(make_upload(pages=[TEXT]))
    tasks.index_document_task.apply(args=[document.pk])
    encoded = len(fake_embedder.encoded_inputs)
    assert tasks.index_document_task.apply(args=[document.pk]).get() == "skipped"
    assert len(fake_embedder.encoded_inputs) == encoded  # nothing was embedded again


def test_message_for_deleted_document_is_skipped(fake_embedder):
    assert tasks.index_document_task.apply(args=[10**9]).get() == "skipped"


def test_worker_start_requeues_and_sends_every_pending_document(
    make_upload, fake_embedder, sent, django_capture_on_commit_callbacks
):
    interrupted = create_document(make_upload("a.pdf", pages=[TEXT]))
    Document.objects.filter(pk=interrupted.pk).update(status=Document.Status.INDEXING)
    outdated = index_document(
        create_document(make_upload("b.pdf", pages=["Inflyatsiya darajasi. " * 5])).pk,
        fake_embedder,
    )
    Document.objects.filter(pk=outdated.pk).update(embedding_model="old/model")
    current = index_document(
        create_document(make_upload("c.pdf", pages=["Bank krediti foizi. " * 5])).pk,
        fake_embedder,
    )
    waiting = create_document(make_upload("d.pdf", pages=["Soliq imtiyozlari. " * 5]))
    sent.clear()

    with django_capture_on_commit_callbacks(execute=True):
        tasks.prepare_worker()

    assert sent == [interrupted.pk, outdated.pk, waiting.pk]  # oldest first
    assert Document.objects.get(pk=current.pk).status == Document.Status.READY
