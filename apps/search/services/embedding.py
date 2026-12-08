"""Local embedding engine: multilingual-e5 exported to ONNX, run with ONNX Runtime.

Why not PyTorch / sentence-transformers: for inference only, ONNX Runtime gives the
same vectors with a fraction of the memory and image size (no 700 MB torch install),
and it can run an int8-quantised copy of the model that is 4x smaller and faster on CPU.

E5 models are trained with instruction prefixes: passages must be embedded as
``"passage: ..."`` and queries as ``"query: ..."``. The sentence vector is the mean of
the token vectors (padding excluded), L2-normalised, so cosine similarity equals the
dot product.

Text is split into tokens with the model's original SentencePiece file: it needs
~50 MB of RAM, against ~280 MB for the equivalent ``tokenizer.json`` loaded by
Hugging Face ``tokenizers``, and the ids are practically the same (checked on the indexed
corpus: 2036 of 2038 chunks identical; in the other two one word is split differently).

The model is loaded lazily, once per process, and shared by all threads
(``InferenceSession.run`` and ``SentencePieceProcessor.encode`` are thread-safe).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from typing import Any, Protocol

import numpy as np
from django.conf import settings

from apps.search.services.text_normalization import prepare_for_embedding

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]


class EmbeddingDimensionError(RuntimeError):
    pass


class Encoder(Protocol):
    """What EmbeddingService needs from a model backend."""

    dimension: int

    def count_tokens(self, text: str) -> int: ...

    def encode(self, texts: Sequence[str]) -> np.ndarray: ...


class XlmrTokenizer:
    """SentencePiece tokenizer with the XLM-RoBERTa vocabulary layout.

    XLM-RoBERTa (and so multilingual-e5) puts four special tokens in front of the
    SentencePiece vocabulary: ``<s>``=0, ``<pad>``=1, ``</s>``=2, ``<unk>``=3. A
    SentencePiece id is therefore shifted by one, and its own ``<unk>`` (0) maps to 3.
    """

    BOS, PAD, EOS, UNK = 0, 1, 2, 3

    def __init__(self, processor: Any, max_length: int = 512) -> None:
        self.processor = processor
        self.max_length = max_length

    @classmethod
    def from_file(cls, path: str, max_length: int = 512) -> XlmrTokenizer:
        import sentencepiece

        return cls(sentencepiece.SentencePieceProcessor(model_file=path), max_length)

    def _model_ids(self, pieces: list[int]) -> list[int]:
        return [piece + 1 if piece else self.UNK for piece in pieces]

    def count_tokens(self, text: str) -> int:
        return len(self.processor.encode(text))

    def encode_batch(self, texts: Sequence[str]) -> list[list[int]]:
        """Token ids with ``<s>`` ... ``</s>``, truncated to ``max_length``."""
        limit = self.max_length - 2
        return [
            [self.BOS, *self._model_ids(pieces[:limit]), self.EOS]
            for pieces in self.processor.encode(list(texts))
        ]


class OnnxEncoder:
    """SentencePiece tokenizer + transformer (ONNX Runtime) + mean pooling."""

    def __init__(self, session: Any, tokenizer: XlmrTokenizer) -> None:
        self.session = session
        self.tokenizer = tokenizer
        self.input_names = {item.name for item in session.get_inputs()}
        self.dimension = int(session.get_outputs()[0].shape[-1])

    @classmethod
    def load(
        cls,
        model_name: str,
        model_file: str,
        tokenizer_file: str,
        revision: str | None = None,
        num_threads: int = 0,
        cache_dir: str | None = None,
    ) -> OnnxEncoder:
        # Recent ONNX Runtime builds (checked: 1.32 on Linux) include usage telemetry
        # sent to a Microsoft endpoint. A self-hosted search must not call out, so it
        # is switched off before the import.
        os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download

        def fetch(filename: str) -> str:
            return hf_hub_download(model_name, filename, revision=revision, cache_dir=cache_dir)

        options = ort.SessionOptions()
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        options.inter_op_num_threads = 1
        # Without the arena, memory used by a large indexing batch is returned after
        # the batch instead of being kept for the life of the process (measured: same
        # speed, ~140 MB less resident memory in the worker).
        options.enable_cpu_mem_arena = False
        if num_threads > 0:
            options.intra_op_num_threads = num_threads
        session = ort.InferenceSession(
            fetch(model_file), sess_options=options, providers=["CPUExecutionProvider"]
        )
        return cls(session, XlmrTokenizer.from_file(fetch(tokenizer_file)))

    def count_tokens(self, text: str) -> int:
        return self.tokenizer.count_tokens(text)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        encodings = self.tokenizer.encode_batch(texts)
        width = max(len(ids) for ids in encodings)
        input_ids = np.full((len(encodings), width), XlmrTokenizer.PAD, dtype=np.int64)
        attention_mask = np.zeros((len(encodings), width), dtype=np.int64)
        for row, ids in enumerate(encodings):
            input_ids[row, : len(ids)] = ids
            attention_mask[row, : len(ids)] = 1

        feeds = {"input_ids": input_ids, "attention_mask": attention_mask}
        if "token_type_ids" in self.input_names:
            feeds["token_type_ids"] = np.zeros_like(input_ids)
        token_vectors = self.session.run(None, feeds)[0]  # (batch, tokens, dimension)

        mask = attention_mask[:, :, None].astype(np.float32)
        pooled = (token_vectors * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1.0)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        return (pooled / np.maximum(norms, 1e-12)).astype(np.float32)


class EmbeddingService:
    def __init__(
        self,
        model_name: str,
        dimension: int,
        model_file: str = "onnx/model_qint8_avx512_vnni.onnx",
        tokenizer_file: str = "sentencepiece.bpe.model",
        revision: str | None = None,
        batch_size: int = 16,
        query_prefix: str = "query: ",
        passage_prefix: str = "passage: ",
        transliterate: bool = True,
        cache_folder: str | None = None,
        num_threads: int = 0,
        query_cache_size: int = 256,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.model_file = model_file
        self.tokenizer_file = tokenizer_file
        self.revision = revision
        self.batch_size = batch_size
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix
        self.transliterate = transliterate
        self.cache_folder = cache_folder
        self.num_threads = num_threads
        self._model: Encoder | None = None
        self._load_lock = threading.Lock()
        self._query_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._query_cache_size = query_cache_size
        self._query_cache_lock = threading.Lock()

    @property
    def model_id(self) -> str:
        """Identifies the exact vectors this service produces (stored per document).

        Documents indexed with a different model id are re-indexed automatically.
        """
        revision = f"@{self.revision[:12]}" if self.revision else ""
        return f"{self.model_name}{revision}:{self.model_file}"

    # --- model lifecycle ---------------------------------------------------

    @property
    def model(self) -> Encoder:
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    self._model = self._load_model()
        return self._model

    def _load_model(self) -> Encoder:
        started = time.perf_counter()
        encoder = OnnxEncoder.load(
            self.model_name,
            self.model_file,
            self.tokenizer_file,
            revision=self.revision,
            num_threads=self.num_threads,
            cache_dir=self.cache_folder,
        )
        if encoder.dimension != self.dimension:
            raise EmbeddingDimensionError(
                f"Model {self.model_name} produces {encoder.dimension}-dimensional vectors, "
                f"but the database column expects {self.dimension}."
            )
        logger.info(
            "Loaded embedding model %s in %.1fs", self.model_id, time.perf_counter() - started
        )
        return encoder

    def warmup(self) -> None:
        self.embed_query("salom")

    # --- public API ----------------------------------------------------------

    def count_tokens(self, text: str) -> int:
        """Number of model tokens in ``text`` (without special tokens or prefix)."""
        return self.model.count_tokens(text)

    def prepare(self, text: str) -> str:
        return prepare_for_embedding(text, transliterate=self.transliterate)

    def embed_passages(
        self, texts: Sequence[str], progress: ProgressCallback | None = None
    ) -> np.ndarray:
        """Embed document passages in batches. Returns an (n, dimension) float32 array.

        Inputs are processed longest first, so each batch holds texts of similar
        length and little time is wasted on padding; the output keeps input order.
        """
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        inputs = [self.passage_prefix + self.prepare(text) for text in texts]
        order = sorted(range(len(inputs)), key=lambda index: -len(inputs[index]))
        result = np.zeros((len(inputs), self.dimension), dtype=np.float32)
        for start in range(0, len(order), self.batch_size):
            batch = order[start : start + self.batch_size]
            result[batch] = self._encode([inputs[index] for index in batch])
            if progress is not None:
                progress(min(start + len(batch), len(inputs)), len(inputs))
        return result

    def embed_query(self, query: str) -> np.ndarray:
        """Embed a search query (cached, because users often repeat queries)."""
        key = self.prepare(query)
        with self._query_cache_lock:
            cached = self._query_cache.get(key)
            if cached is not None:
                self._query_cache.move_to_end(key)
                return cached
        vector = self._encode([self.query_prefix + key])[0]
        with self._query_cache_lock:
            self._query_cache[key] = vector
            if len(self._query_cache) > self._query_cache_size:
                self._query_cache.popitem(last=False)
        return vector

    def _encode(self, inputs: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(inputs), dtype=np.float32)


_service: EmbeddingService | None = None
_service_lock = threading.Lock()


def get_embedding_service() -> EmbeddingService:
    """Process-wide singleton configured from Django settings."""
    global _service
    if _service is None:
        with _service_lock:
            if _service is None:
                _service = EmbeddingService(
                    model_name=settings.EMBEDDING_MODEL,
                    dimension=settings.EMBEDDING_DIMENSION,
                    model_file=settings.EMBEDDING_ONNX_FILE,
                    tokenizer_file=settings.EMBEDDING_TOKENIZER_FILE,
                    revision=settings.EMBEDDING_MODEL_REVISION or None,
                    batch_size=settings.EMBEDDING_BATCH_SIZE,
                    query_prefix=settings.EMBEDDING_QUERY_PREFIX,
                    passage_prefix=settings.EMBEDDING_PASSAGE_PREFIX,
                    transliterate=settings.TRANSLITERATE_CYRILLIC,
                    num_threads=settings.EMBEDDING_THREADS,
                )
    return _service


def set_embedding_service(service: EmbeddingService | None) -> None:
    """Replace the singleton (used by tests)."""
    global _service
    with _service_lock:
        _service = service
