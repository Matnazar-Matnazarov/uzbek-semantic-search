from pathlib import Path

import pytest
from django.urls import reverse

from apps.documents.models import Document, DocumentChunk
from apps.documents.services.indexing import index_document
from apps.documents.services.lifecycle import delete_document, request_reindex
from apps.documents.services.upload import create_document

pytestmark = pytest.mark.django_db


@pytest.fixture
def indexed_document(make_upload, fake_embedder):
    document = create_document(
        make_upload(pages=["Ish haqi tarif stavkasi asosida hisoblanadi. " * 5])
    )
    return index_document(document.pk, fake_embedder)


def test_delete_removes_chunks_and_file(indexed_document, django_capture_on_commit_callbacks):
    path = Path(indexed_document.file.path)
    assert DocumentChunk.objects.filter(document=indexed_document).exists()
    with django_capture_on_commit_callbacks(execute=True):
        delete_document(indexed_document)
    assert not Document.objects.exists()
    assert not DocumentChunk.objects.exists()
    assert not path.exists()


def test_delete_view_with_htmx_returns_table(
    client, indexed_document, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse("documents:delete", args=[indexed_document.pk]), HTTP_HX_REQUEST="true"
        )
    assert response.status_code == 200
    body = response.content.decode()
    assert 'id="documents-table"' in body
    assert "o&#x27;chirildi" in body


def test_delete_requires_post(client, indexed_document):
    response = client.get(reverse("documents:delete", args=[indexed_document.pk]))
    assert response.status_code == 405
    assert Document.objects.filter(pk=indexed_document.pk).exists()


def test_reindex_only_for_finished_documents(indexed_document):
    assert request_reindex(indexed_document) is True
    indexed_document.refresh_from_db()
    assert indexed_document.status == Document.Status.PENDING
    # Second click while pending changes nothing.
    assert request_reindex(indexed_document) is False


def test_reindex_view(client, indexed_document):
    response = client.post(reverse("documents:reindex", args=[indexed_document.pk]), follow=True)
    assert response.status_code == 200
    indexed_document.refresh_from_db()
    assert indexed_document.status == Document.Status.PENDING


def test_pdf_is_served_inline_by_id(client, indexed_document):
    response = client.get(reverse("documents:pdf", args=[indexed_document.pk]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"].startswith("inline")
    assert b"".join(response.streaming_content).startswith(b"%PDF")


def test_pdf_of_unknown_document_is_404(client):
    assert client.get(reverse("documents:pdf", args=[999])).status_code == 404


def test_document_list_page_renders(client, indexed_document):
    response = client.get(reverse("documents:list"))
    body = response.content.decode()
    assert response.status_code == 200
    assert "Hujjatlarni yuklash" in body
    assert indexed_document.original_filename in body
    assert "Qidiruvga tayyor" in body


def test_table_polls_only_while_processing(client, make_upload):
    response = client.get(reverse("documents:table"))
    assert "hx-trigger" not in response.content.decode()
    create_document(make_upload())
    response = client.get(reverse("documents:table"))
    assert 'hx-trigger="every 2s"' in response.content.decode()
    assert "Kutilmoqda" in response.content.decode()


def test_healthz(client):
    response = client.get("/healthz/")
    assert response.json() == {"status": "ok"}


def test_read_only_pages_answer_head_requests(client):
    # Uptime monitors and proxies often probe with HEAD.
    for url in (reverse("search:index"), reverse("documents:list"), reverse("healthz")):
        assert client.head(url).status_code == 200, url
