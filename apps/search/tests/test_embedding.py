from types import SimpleNamespace
from unittest import mock

import numpy as np
import pytest

from apps.search.services.embedding import (
    EmbeddingDimensionError,
    EmbeddingService,
    OnnxEncoder,
    XlmrTokenizer,
)


class StubEncoder:
    """Stands in for OnnxEncoder: records inputs, returns random unit vectors."""

    dimension = 8

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def encode(self, texts):
        self.calls.append(list(texts))
        vectors = np.random.default_rng(len(self.calls)).normal(size=(len(texts), 8))
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


@pytest.fixture
def service():
    svc = EmbeddingService(model_name="stub", dimension=8, batch_size=3)
    svc._model = StubEncoder()
    return svc


def test_passages_get_passage_prefix_and_are_normalised(service):
    vectors = service.embed_passages(["Ish haqi oyiga bir marta to'lanadi.", "Inflyatsiya"])
    assert sorted(service.model.calls[0]) == [
        "passage: Inflyatsiya",
        "passage: Ish haqi oyiga bir marta to'lanadi.",
    ]
    assert vectors.shape == (2, 8)
    assert vectors.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=1e-5)


def test_passages_are_batched_by_length_but_returned_in_input_order(service):
    texts = ["a", "bbbbbbbb", "cc", "dddddd"]
    service.embed_passages(texts)
    # Longest first, so a batch holds texts of similar length (less padding).
    assert service.model.calls[0] == ["passage: bbbbbbbb", "passage: dddddd", "passage: cc"]

    class EchoLength(StubEncoder):
        def encode(self, inputs):
            return np.array([[len(text)] + [0] * 7 for text in inputs], dtype=np.float32)

    service._model = EchoLength()
    vectors = service.embed_passages(texts)
    assert [int(v[0]) for v in vectors] == [len("passage: " + t) for t in texts]


def test_query_gets_query_prefix(service):
    vector = service.embed_query("  ish haqi   qanday hisoblanadi ")
    assert service.model.calls[0] == ["query: ish haqi qanday hisoblanadi"]
    assert vector.shape == (8,)
    assert np.linalg.norm(vector) == pytest.approx(1.0, rel=1e-5)


def test_passages_and_queries_are_normalised_the_same_way(service):
    service.embed_query("oʻzbek tili")
    service.embed_passages(["o‘zbek tili"])
    assert service.model.calls[0] == ["query: o'zbek tili"]
    assert service.model.calls[1] == ["passage: o'zbek tili"]


@pytest.mark.parametrize(
    "spelling",
    [
        "o'zbek tili va g'isht, shahar, choy",
        "özbek tili va ğişt, şahar, çoy",
        "ўзбек тили ва ғишт, шаҳар, чой",
    ],
)
def test_classic_reformed_and_cyrillic_spellings_reach_the_model_identically(service, spelling):
    service.embed_query(spelling)
    assert service.model.calls[0] == ["query: o'zbek tili va g'isht, shahar, choy"]


def test_embedding_runs_in_batches_and_reports_progress(service):
    progress: list[tuple[int, int]] = []
    vectors = service.embed_passages(
        [f"matn {i}" for i in range(7)], progress=lambda d, t: progress.append((d, t))
    )
    assert [len(call) for call in service.model.calls] == [3, 3, 1]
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


def test_count_tokens_uses_the_model_tokenizer(service):
    assert service.count_tokens("ish haqi qanday") == 3


def test_model_id_names_model_revision_and_file():
    svc = EmbeddingService(
        model_name="intfloat/multilingual-e5-small",
        dimension=384,
        model_file="onnx/model.onnx",
        revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
    )
    assert svc.model_id == "intfloat/multilingual-e5-small@614241f622f5:onnx/model.onnx"


def test_dimension_mismatch_is_detected():
    svc = EmbeddingService(model_name="stub", dimension=384)
    wrong = SimpleNamespace(dimension=768)
    with (
        mock.patch.object(OnnxEncoder, "load", return_value=wrong),
        pytest.raises(EmbeddingDimensionError),
    ):
        svc._load_model()


def test_model_is_loaded_only_once():
    svc = EmbeddingService(model_name="stub", dimension=8)
    with mock.patch.object(EmbeddingService, "_load_model", return_value=StubEncoder()) as load:
        svc.embed_query("bir")
        svc.embed_query("ikki")
        svc.embed_passages(["uch"])
    assert load.call_count == 1


class FakeSession:
    """ONNX Runtime session stand-in: token vector = (token id, 1, 0, ...)."""

    def __init__(self) -> None:
        self.feeds: dict | None = None

    def get_inputs(self):
        return [SimpleNamespace(name=n) for n in ("input_ids", "attention_mask", "token_type_ids")]

    def get_outputs(self):
        return [SimpleNamespace(shape=["batch", "tokens", 4])]

    def run(self, _outputs, feeds):
        self.feeds = feeds
        ids = feeds["input_ids"].astype(np.float32)
        out = np.zeros((*ids.shape, 4), dtype=np.float32)
        out[:, :, 0] = ids
        out[:, :, 1] = 1.0
        return [out]


class FakeSentencePiece:
    """SentencePiece stand-in: fixed piece ids per text (0 = SentencePiece <unk>)."""

    def __init__(self) -> None:
        self.pieces = {"bir ikki uch": [2, 0, 6], "to'rt": [3], "uzun": list(range(5, 25))}

    def encode(self, text):
        if isinstance(text, list):
            return [self.pieces[item] for item in text]
        return self.pieces[text]


def test_xlmr_tokenizer_shifts_ids_and_adds_special_tokens():
    tokenizer = XlmrTokenizer(FakeSentencePiece(), max_length=6)
    # <s>=0, piece+1, SentencePiece <unk> (0) -> 3, </s>=2
    assert tokenizer.encode_batch(["bir ikki uch", "to'rt"]) == [[0, 3, 3, 7, 2], [0, 4, 2]]
    # Truncated to max_length including <s> and </s>.
    assert tokenizer.encode_batch(["uzun"]) == [[0, 6, 7, 8, 9, 2]]
    assert tokenizer.count_tokens("uzun") == 20


def test_onnx_encoder_mean_pools_without_padding_and_normalises():
    session = FakeSession()
    encoder = OnnxEncoder(session, XlmrTokenizer(FakeSentencePiece()))
    vectors = encoder.encode(["bir ikki uch", "to'rt"])

    assert encoder.dimension == 4
    # Ids: [0, 3, 3, 7, 2] and [0, 4, 2]; the second is padded with <pad> (1)
    # and the padding is masked out of the mean.
    np.testing.assert_array_equal(session.feeds["input_ids"][1], [0, 4, 2, 1, 1])
    np.testing.assert_array_equal(session.feeds["attention_mask"][1], [1, 1, 1, 0, 0])
    np.testing.assert_array_equal(session.feeds["token_type_ids"], np.zeros((2, 5)))
    expected = np.array([[3.0, 1.0, 0, 0], [2.0, 1.0, 0, 0]])  # means over real tokens
    expected /= np.linalg.norm(expected, axis=1, keepdims=True)
    np.testing.assert_allclose(vectors, expected, rtol=1e-6)
    assert encoder.count_tokens("bir ikki uch") == 3
