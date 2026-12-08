"""Integration tests with the real multilingual-e5 model.

They download (once) and load the ONNX model and are therefore opt-in:

    RUN_MODEL_TESTS=1 pytest -m model
"""

from __future__ import annotations

import os

import numpy as np
import pytest
from django.conf import settings

from apps.documents.models import Document
from apps.documents.services.indexing import index_document
from apps.documents.services.upload import create_document
from apps.search.services.embedding import EmbeddingService
from apps.search.services.semantic_search import semantic_search

pytestmark = [
    pytest.mark.model,
    pytest.mark.skipif(
        os.environ.get("RUN_MODEL_TESTS") != "1", reason="set RUN_MODEL_TESTS=1 to run"
    ),
]

SALARY = (
    "Xodimning oylik mehnat haqi ishlagan vaqti va belgilangan tarif stavkasi asosida aniqlanadi."
)
INFLATION = (
    "Narxlarning umumiy darajasi barqaror o'sib borishi pulning xarid qobiliyatini pasaytiradi."
)
GEOGRAPHY = "Amudaryo Orol dengiziga quyiladigan eng yirik daryolardan biri hisoblanadi."


@pytest.fixture(scope="module")
def embedder() -> EmbeddingService:
    pytest.importorskip("onnxruntime")
    return EmbeddingService(
        model_name=settings.EMBEDDING_MODEL,
        dimension=384,
        model_file=settings.EMBEDDING_ONNX_FILE,
        tokenizer_file=settings.EMBEDDING_TOKENIZER_FILE,
        revision=settings.EMBEDDING_MODEL_REVISION,
    )


def test_vectors_have_expected_dimension_and_unit_norm(embedder):
    vectors = embedder.embed_passages([SALARY, INFLATION])
    assert vectors.shape == (2, 384)
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=1e-4)


def test_paraphrased_query_is_closest_to_the_right_passage(embedder):
    passages = embedder.embed_passages([SALARY, INFLATION, GEOGRAPHY])
    query = embedder.embed_query("ish haqi qanday hisoblanadi")
    scores = passages @ query
    assert int(np.argmax(scores)) == 0, scores


def test_inflation_query_matches_definition_without_the_word(embedder):
    passages = embedder.embed_passages([SALARY, INFLATION, GEOGRAPHY])
    query = embedder.embed_query("inflyatsiya nimani anglatadi")
    scores = passages @ query
    assert int(np.argmax(scores)) == 1, scores


def test_cyrillic_query_matches_latin_passage(embedder):
    passages = embedder.embed_passages([SALARY, INFLATION, GEOGRAPHY])
    query = embedder.embed_query("иш ҳақи қандай ҳисобланади")
    assert int(np.argmax(passages @ query)) == 0


def test_reformed_alphabet_query_gets_the_classic_vector(embedder):
    classic = embedder.embed_query("o'zbek tilida ish haqi qanday hisoblanadi")
    reformed = embedder.embed_query("özbek tilida iş haqi qanday hisoblanadi")
    np.testing.assert_array_equal(classic, reformed)


def test_tokenizer_counts_are_positive_and_bounded(embedder):
    tokens = embedder.count_tokens(SALARY)
    assert 10 < tokens < 60


@pytest.mark.django_db
def test_end_to_end_index_and_search(embedder, make_upload):
    pages = [
        SALARY + " Mukofot va qo'shimcha to'lovlar alohida hisoblanadi.",
        INFLATION + " Markaziy bank inflyatsiyani pasaytirish uchun foiz stavkasini oshiradi.",
        GEOGRAPHY + " Daryo suvidan sug'orishda keng foydalaniladi.",
    ]
    document = create_document(make_upload("integratsiya.pdf", pages=pages))
    document = index_document(document.pk, embedder)
    assert document.status == Document.Status.READY

    response = semantic_search("maosh qanday hisoblanadi", embedder=embedder)
    assert response.results[0].page_number == 1
    similarities = [r.similarity for r in response.results]
    assert similarities == sorted(similarities, reverse=True)
    assert 0 < response.results[0].similarity_percent <= 100
