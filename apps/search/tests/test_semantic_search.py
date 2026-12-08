import numpy as np
import pytest
from django.urls import reverse

from apps.documents.models import Document, DocumentChunk
from apps.search.services.highlighting import pack_vectors, sentence_texts
from apps.search.services.semantic_search import InvalidQueryError, clean_query, semantic_search

pytestmark = pytest.mark.django_db


def make_document(name: str, status: str = Document.Status.READY) -> Document:
    return Document.objects.create(
        original_filename=name,
        file=f"documents/{name}",
        file_size=1,
        sha256=name.ljust(64, "0")[:64],
        page_count=100,
        status=status,
    )


def add_chunk(
    document: Document,
    page: int,
    text: str,
    embedder,
    index: int | None = None,
    with_sentences: bool = True,
) -> DocumentChunk:
    """Store a chunk the way the indexer does (chunk vector + sentence vectors)."""
    vector = embedder.embed_passages([text])[0]
    sentences = sentence_texts(text) if with_sentences else []
    return DocumentChunk.objects.create(
        sentence_embeddings=pack_vectors(embedder.embed_passages(sentences)) if sentences else None,
        document=document,
        page_number=page,
        chunk_index=index
        if index is not None
        else DocumentChunk.objects.filter(document=document).count(),
        text=text,
        token_count=len(text.split()),
        embedding=vector,
    )


@pytest.fixture
def library(fake_embedder):
    labour = make_document("mehnat.pdf")
    economy = make_document("iqtisodiyot.pdf")
    add_chunk(
        labour,
        12,
        "Xodimning ish haqi tarif stavkasi va ishlagan vaqti asosida hisoblanadi.",
        fake_embedder,
    )
    add_chunk(labour, 40, "Mehnat ta'tili har yili kamida 21 kalendar kun beriladi.", fake_embedder)
    add_chunk(
        economy, 3, "Inflyatsiya narxlar umumiy darajasining o'sishini anglatadi.", fake_embedder
    )
    add_chunk(
        economy,
        7,
        "Ish haqi va mukofotlar korxona xarajatlarining katta qismini tashkil qiladi.",
        fake_embedder,
    )
    return labour, economy


def test_results_are_sorted_by_descending_similarity(library, fake_embedder):
    response = semantic_search(
        "ish haqi qanday hisoblanadi", embedder=fake_embedder, highlight=False
    )
    similarities = [r.similarity for r in response.results]
    assert similarities == sorted(similarities, reverse=True)
    assert response.results[0].document_name == "mehnat.pdf"
    assert response.results[0].page_number == 12
    assert [r.rank for r in response.results] == list(range(1, len(response.results) + 1))


def test_similarity_is_plain_cosine_similarity(library, fake_embedder):
    query = "inflyatsiya nimani anglatadi"
    response = semantic_search(query, embedder=fake_embedder, highlight=False)
    top = response.results[0]
    chunk = DocumentChunk.objects.get(pk=top.chunk_id)
    query_vector = fake_embedder.embed_query(query)
    stored = np.asarray(chunk.embedding)
    expected = float(
        query_vector @ stored / (np.linalg.norm(query_vector) * np.linalg.norm(stored))
    )
    assert top.similarity == pytest.approx(expected, abs=1e-5)
    assert top.similarity_percent == round(expected * 100, 1)
    assert top.page_number == 3


def test_top_limit_is_respected(fake_embedder):
    document = make_document("katta.pdf")
    for page in range(1, 31):
        add_chunk(
            document,
            page,
            f"Sahifa {page}: ish haqi hisoblash tartibi bandi {page}.",
            fake_embedder,
        )
    response = semantic_search("ish haqi", embedder=fake_embedder, highlight=False)
    assert len(response.results) == 10
    assert len({r.page_number for r in response.results}) == 10


def test_overlapping_chunks_of_one_page_are_collapsed(fake_embedder):
    document = make_document("bitta.pdf")
    add_chunk(document, 5, "Ish haqi tarif stavkasi asosida hisoblanadi.", fake_embedder)
    add_chunk(
        document,
        5,
        "Ish haqi tarif stavkasi asosida hisoblanadi va mukofot qo'shiladi.",
        fake_embedder,
    )
    add_chunk(document, 6, "Ish haqi har oy to'lanadi.", fake_embedder)
    response = semantic_search("ish haqi", embedder=fake_embedder, highlight=False)
    assert [r.page_number for r in response.results] == [5, 6] or [
        r.page_number for r in response.results
    ] == [6, 5]


def test_documents_that_are_not_ready_are_ignored(fake_embedder):
    pending = make_document("kutilmoqda.pdf", status=Document.Status.INDEXING)
    add_chunk(pending, 1, "Ish haqi tarif stavkasi asosida hisoblanadi.", fake_embedder)
    response = semantic_search("ish haqi", embedder=fake_embedder)
    assert response.results == []
    assert response.ready_documents == 0


def test_empty_index_returns_no_results_without_embedding(fake_embedder):
    response = semantic_search("ish haqi", embedder=fake_embedder)
    assert response.results == []
    assert fake_embedder.encoded_inputs == []


def test_query_uses_query_prefix(library, fake_embedder):
    fake_embedder.encoded_inputs.clear()
    semantic_search("inflyatsiya", embedder=fake_embedder, highlight=False)
    assert fake_embedder.encoded_inputs == [["query: inflyatsiya"]]


def test_best_sentence_is_highlighted(fake_embedder):
    document = make_document("uzun.pdf")
    add_chunk(
        document,
        2,
        "Korxona yil davomida yangi uskunalar sotib oldi. "
        "Inflyatsiya narxlar o'sishini anglatadi. "
        "Yillik hisobot kengashda tasdiqlandi.",
        fake_embedder,
    )
    calls_before = len(fake_embedder.encoded_inputs)
    result = semantic_search("inflyatsiya nima", embedder=fake_embedder, highlight=True).results[0]
    marked = [s.text for s in result.highlighted.segments if s.highlighted]
    assert marked == ["Inflyatsiya narxlar o'sishini anglatadi."]
    # Sentence vectors come from the index: only the query itself was embedded.
    assert len(fake_embedder.encoded_inputs) == calls_before + 1


def test_chunk_without_stored_sentence_vectors_is_shown_plain(fake_embedder):
    document = make_document("eski.pdf")
    add_chunk(
        document,
        1,
        "Birinchi gap shu yerda. Inflyatsiya narxlar o'sishini anglatadi.",
        fake_embedder,
        with_sentences=False,
    )
    result = semantic_search("inflyatsiya", embedder=fake_embedder, highlight=True).results[0]
    assert result.highlighted is None


def test_query_in_reformed_alphabet_finds_classic_text(library, fake_embedder):
    classic = semantic_search("ish haqi hisoblanadi", embedder=fake_embedder, highlight=False)
    reformed = semantic_search("iş haqi hisoblanadi", embedder=fake_embedder, highlight=False)
    assert [r.chunk_id for r in reformed.results] == [r.chunk_id for r in classic.results]
    assert [r.similarity for r in reformed.results] == [r.similarity for r in classic.results]


@pytest.mark.parametrize("query", ["", " ", "a", "?!", "x" * 501])
def test_invalid_queries_are_rejected(query):
    with pytest.raises(InvalidQueryError):
        clean_query(query)


def test_query_is_normalised():
    assert clean_query("  ish   haqi\n qanday ") == "ish haqi qanday"


def test_search_page_renders_results(client, library, fake_embedder):
    response = client.get(reverse("search:index"), {"q": "ish haqi qanday hisoblanadi"})
    body = response.content.decode()
    assert response.status_code == 200
    assert "Qidiruv natijalari" in body
    assert "mehnat.pdf" in body
    assert "Sahifa: 12" in body
    assert "#page=12" in body
    assert "%" in body


def test_htmx_search_returns_fragment_only(client, library, fake_embedder):
    response = client.get(reverse("search:index"), {"q": "inflyatsiya"}, HTTP_HX_REQUEST="true")
    body = response.content.decode()
    assert "<html" not in body
    assert "Qidiruv natijalari" in body


def test_search_page_shows_validation_error(client, library):
    response = client.get(reverse("search:index"), {"q": "a"})
    assert "Sörov juda qisqa" in response.content.decode()


def test_search_page_without_documents_shows_empty_state(client, fake_embedder):
    response = client.get(reverse("search:index"), {"q": "ish haqi"})
    assert "Qidiruvga tayyor hujjat yöq" in response.content.decode()
