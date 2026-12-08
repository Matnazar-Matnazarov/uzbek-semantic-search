from unittest import mock

import numpy as np
import pytest

from apps.search.services.embedding import EmbeddingDimensionError, EmbeddingService


class StubModel:
    """Imitates SentenceTransformer.encode/tokenizer without loading a network."""

    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension
        self.calls: list[dict] = []
        self.tokenizer = mock.Mock(
            side_effect=lambda text, add_special_tokens: {
                "input_ids": list(range(len(text.split()) + (2 if add_special_tokens else 0)))
            }
        )

    def encode(self, inputs, **kwargs):
        self.calls.append({"inputs": list(inputs), **kwargs})
        rng = np.random.default_rng(len(self.calls))
        vectors = rng.normal(size=(len(inputs), self.dimension))
        if kwargs.get("normalize_embeddings"):
            vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors


@pytest.fixture
def service():
    svc = EmbeddingService(model_name="stub", dimension=8, batch_size=3)
    svc._model = StubModel()
    return svc


def test_passages_get_passage_prefix_and_are_normalised(service):
    vectors = service.embed_passages(["Ish haqi oyiga bir marta to'lanadi.", "Inflyatsiya"])
    inputs = service.model.calls[0]["inputs"]
    assert inputs == ["passage: Ish haqi oyiga bir marta to'lanadi.", "passage: Inflyatsiya"]
    assert service.model.calls[0]["normalize_embeddings"] is True
    assert vectors.shape == (2, 8)
    assert vectors.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=1e-5)


def test_query_gets_query_prefix(service):
    vector = service.embed_query("  ish haqi   qanday hisoblanadi ")
    assert service.model.calls[0]["inputs"] == ["query: ish haqi qanday hisoblanadi"]
    assert vector.shape == (8,)
    assert np.linalg.norm(vector) == pytest.approx(1.0, rel=1e-5)


def test_passages_and_queries_are_normalised_the_same_way(service):
    service.embed_query("oʻzbek tili")
    service.embed_passages(["o‘zbek tili"])
    assert service.model.calls[0]["inputs"] == ["query: o'zbek tili"]
    assert service.model.calls[1]["inputs"] == ["passage: o'zbek tili"]


def test_uzbek_cyrillic_is_transliterated_before_embedding(service):
    service.embed_query("иш ҳақи")
    assert service.model.calls[0]["inputs"] == ["query: ish haqi"]


def test_embedding_runs_in_batches_and_reports_progress(service):
    progress: list[tuple[int, int]] = []
    vectors = service.embed_passages(
        [f"matn {i}" for i in range(7)], progress=lambda d, t: progress.append((d, t))
    )
    assert [len(call["inputs"]) for call in service.model.calls] == [3, 3, 1]
    assert progress == [(3, 7), (6, 7), (7, 7)]
    assert vectors.shape == (7, 8)


def test_empty_passage_list_does_not_call_model(service):
    assert service.embed_passages([]).shape == (0, 8)
    assert service.model.calls == []


def test_repeated_queries_are_served_from_cache(service):
    first = service.embed_query("inflyatsiya")
    second = service.embed_query("inflyatsiya ")
    assert len(service.model.calls) == 1
    np.testing.assert_array_equal(first, second)


def test_count_tokens_excludes_special_tokens(service):
    assert service.count_tokens("ish haqi qanday") == 3


def test_dimension_mismatch_is_detected():
    pytest.importorskip("sentence_transformers")
    svc = EmbeddingService(model_name="stub", dimension=384, device="cpu")
    fake_model = mock.Mock()
    fake_model.get_sentence_embedding_dimension.return_value = 768
    with (
        mock.patch("sentence_transformers.SentenceTransformer", return_value=fake_model),
        pytest.raises(EmbeddingDimensionError),
    ):
        svc._load_model()


def test_model_is_loaded_only_once():
    svc = EmbeddingService(model_name="stub", dimension=8)
    with mock.patch.object(EmbeddingService, "_load_model", return_value=StubModel()) as load:
        svc.embed_query("bir")
        svc.embed_query("ikki")
        svc.embed_passages(["uch"])
    assert load.call_count == 1
