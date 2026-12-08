import pytest

from apps.documents.models import Document, DocumentChunk
from apps.documents.services.indexing import (
    claim_next_document,
    index_document,
    requeue_interrupted_documents,
    requeue_outdated_documents,
)
from apps.documents.services.upload import create_document
from apps.search.services.highlighting import sentence_texts, unpack_vectors

pytestmark = pytest.mark.django_db

PAGE_1 = "Xodimning oylik ish haqi ishlagan vaqti va tarif stavkasi asosida aniqlanadi. " * 3
PAGE_3 = "Inflyatsiya - bu narxlar umumiy darajasining barqaror o'sishi. " * 3


def test_full_pipeline_creates_chunks_with_page_numbers(make_upload, fake_embedder):
    document = create_document(make_upload(pages=[PAGE_1, None, PAGE_3]))
    result = index_document(document.pk, fake_embedder)

    assert result.status == Document.Status.READY
    assert result.progress == 100
    assert result.page_count == 3
    assert result.pages_without_text == 1
    assert result.embedding_model == fake_embedder.model_id
    chunks = list(DocumentChunk.objects.filter(document=result).order_by("chunk_index"))
    assert result.chunk_count == len(chunks) >= 2
    assert {c.page_number for c in chunks} == {1, 3}
    assert "ish haqi" in chunks[0].text
    assert all(len(c.embedding) == 384 for c in chunks)
    # Passages were embedded with the E5 passage prefix.
    assert all(
        text.startswith("passage: ") for batch in fake_embedder.encoded_inputs for text in batch
    )


def test_reindexing_replaces_chunks(make_upload, fake_embedder):
    document = create_document(make_upload(pages=[PAGE_1]))
    index_document(document.pk, fake_embedder)
    first_ids = set(DocumentChunk.objects.values_list("id", flat=True))
    index_document(document.pk, fake_embedder)
    second_ids = set(DocumentChunk.objects.values_list("id", flat=True))
    assert first_ids
    assert second_ids
    assert not first_ids & second_ids


def test_scanned_pdf_ends_in_failed_status_with_message(make_upload, make_pdf, fake_embedder):
    document = create_document(make_upload(content=make_pdf([None], image_pages=(0,))))
    result = index_document(document.pk, fake_embedder)
    assert result.status == Document.Status.FAILED
    assert "skanerlangan" in result.error_message
    assert not DocumentChunk.objects.exists()


def test_unexpected_error_is_recorded_not_raised(make_upload, fake_embedder, monkeypatch):
    document = create_document(make_upload(pages=[PAGE_1]))
    monkeypatch.setattr(
        fake_embedder, "_encode", lambda inputs: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    result = index_document(document.pk, fake_embedder)
    assert result.status == Document.Status.FAILED
    assert "RuntimeError" in result.error_message


def test_missing_file_fails_gracefully(make_upload, fake_embedder):
    document = create_document(make_upload(pages=[PAGE_1]))
    document.file.storage.delete(document.file.name)
    result = index_document(document.pk, fake_embedder)
    assert result.status == Document.Status.FAILED
    assert "topilmadi" in result.error_message


def test_document_deleted_during_indexing_is_not_resurrected(
    make_upload, fake_embedder, monkeypatch
):
    document = create_document(make_upload(pages=[PAGE_1]))
    original = fake_embedder.embed_passages

    def delete_then_embed(texts, progress=None):
        Document.objects.filter(pk=document.pk).delete()
        return original(texts)

    monkeypatch.setattr(fake_embedder, "embed_passages", delete_then_embed)
    assert index_document(document.pk, fake_embedder) is None
    assert not Document.objects.exists()
    assert not DocumentChunk.objects.exists()


def test_status_transitions_through_processing_states(make_upload, fake_embedder, monkeypatch):
    document = create_document(make_upload(pages=[PAGE_1]))
    seen: list[str] = []
    original = fake_embedder.embed_passages

    def spy(texts, progress=None):
        seen.append(Document.objects.get(pk=document.pk).status)
        return original(texts, progress)

    monkeypatch.setattr(fake_embedder, "embed_passages", spy)
    claimed = claim_next_document()
    assert claimed.pk == document.pk
    assert claimed.status == Document.Status.EXTRACTING
    result = index_document(claimed.pk, fake_embedder)
    assert seen == [Document.Status.INDEXING]
    assert result.status == Document.Status.READY


def test_claim_takes_oldest_pending_document_once(make_upload):
    first = create_document(make_upload("a.pdf", pages=["Birinchi hujjat matni."]))
    second = create_document(make_upload("b.pdf", pages=["Ikkinchi hujjat matni."]))
    assert claim_next_document().pk == first.pk
    assert claim_next_document().pk == second.pk
    assert claim_next_document() is None


def test_sentence_vectors_are_stored_for_highlighting(make_upload, fake_embedder):
    text = (
        "Ish haqi oyiga bir marta to'lanadi. Mukofot alohida hisoblanadi. Ta'til yiliga beriladi."
    )
    document = create_document(make_upload(pages=[text]))
    index_document(document.pk, fake_embedder)
    chunk = DocumentChunk.objects.get(document=document)
    vectors = unpack_vectors(chunk.sentence_embeddings, 384)
    assert vectors.shape == (len(sentence_texts(chunk.text)), 384)


def test_documents_indexed_with_another_model_are_requeued(make_upload, fake_embedder):
    current = index_document(create_document(make_upload(name="a.pdf")).pk, fake_embedder)
    old = index_document(
        create_document(make_upload(name="b.pdf", pages=[PAGE_3])).pk,
        fake_embedder,
    )
    Document.objects.filter(pk=old.pk).update(embedding_model="old/model")
    assert requeue_outdated_documents(fake_embedder.model_id) == 1
    assert Document.objects.get(pk=old.pk).status == Document.Status.PENDING
    assert Document.objects.get(pk=current.pk).status == Document.Status.READY


def test_interrupted_documents_are_requeued(make_upload):
    document = create_document(make_upload(pages=["Matn."]))
    Document.objects.filter(pk=document.pk).update(status=Document.Status.INDEXING, progress=40)
    assert requeue_interrupted_documents() == 1
    document.refresh_from_db()
    assert document.status == Document.Status.PENDING
    assert document.progress == 0


def test_run_indexer_once_processes_queue(make_upload, fake_embedder, monkeypatch):
    from django.core.management import call_command

    # close_old_connections() would close the test transaction's connection.
    monkeypatch.setattr(
        "apps.documents.management.commands.run_indexer.close_old_connections", lambda: None
    )

    document = create_document(make_upload(pages=[PAGE_1]))
    call_command("run_indexer", "--once")
    document.refresh_from_db()
    assert document.status == Document.Status.READY
