"""Local embedding engine built on sentence-transformers (multilingual-e5 by default).

The model is loaded lazily, once per process, and shared by all threads.
E5 models are trained with instruction prefixes: passages must be embedded as
``"passage: ..."`` and queries as ``"query: ..."``. Vectors are L2-normalised,
so cosine similarity equals the dot product.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

import numpy as np
from django.conf import settings

from apps.search.services.text_normalization import prepare_for_embedding

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]


class EmbeddingDimensionError(RuntimeError):
    pass


class EmbeddingService:
    def __init__(
        self,
        model_name: str,
        dimension: int,
        device: str = "auto",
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
        self.device = device
        self.batch_size = batch_size
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix
        self.transliterate = transliterate
        self.cache_folder = cache_folder
        self.num_threads = num_threads
        self._model: SentenceTransformer | None = None
        self._load_lock = threading.Lock()
        self._query_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._query_cache_size = query_cache_size
        self._query_cache_lock = threading.Lock()

    # --- model lifecycle ---------------------------------------------------

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    self._model = self._load_model()
        return self._model

    def _resolve_device(self) -> str:
        if self.device != "auto":
            return self.device
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"

    def _load_model(self) -> SentenceTransformer:
        import torch
        from sentence_transformers import SentenceTransformer

        if self.num_threads > 0:
            torch.set_num_threads(self.num_threads)
        device = self._resolve_device()
        started = time.perf_counter()
        model = SentenceTransformer(self.model_name, device=device, cache_folder=self.cache_folder)
        model.eval()
        get_dimension = getattr(model, "get_embedding_dimension", None) or (
            model.get_sentence_embedding_dimension
        )
        actual = get_dimension()
        if actual != self.dimension:
            raise EmbeddingDimensionError(
                f"Model {self.model_name} produces {actual}-dimensional vectors, "
                f"but the database column expects {self.dimension}."
            )
        logger.info(
            "Loaded embedding model %s on %s in %.1fs (max_seq_length=%s)",
            self.model_name,
            device,
            time.perf_counter() - started,
            model.max_seq_length,
        )
        return model

    def warmup(self) -> None:
        self.embed_query("salom")

    # --- public API ----------------------------------------------------------

    def count_tokens(self, text: str) -> int:
        """Number of model tokens in ``text`` (without special tokens or prefix)."""
        tokenizer: Any = self.model.tokenizer
        return len(tokenizer(text, add_special_tokens=False)["input_ids"])

    def prepare(self, text: str) -> str:
        return prepare_for_embedding(text, transliterate=self.transliterate)

    def embed_passages(
        self, texts: Sequence[str], progress: ProgressCallback | None = None
    ) -> np.ndarray:
        """Embed document passages in batches. Returns an (n, dimension) float32 array."""
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        inputs = [self.passage_prefix + self.prepare(text) for text in texts]
        batches: list[np.ndarray] = []
        for start in range(0, len(inputs), self.batch_size):
            batch = inputs[start : start + self.batch_size]
            batches.append(self._encode(batch))
            if progress is not None:
                progress(min(start + len(batch), len(inputs)), len(inputs))
        return np.vstack(batches)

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
        vectors = self.model.encode(
            inputs,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)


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
                    device=settings.EMBEDDING_DEVICE,
                    batch_size=settings.EMBEDDING_BATCH_SIZE,
                    query_prefix=settings.EMBEDDING_QUERY_PREFIX,
                    passage_prefix=settings.EMBEDDING_PASSAGE_PREFIX,
                    transliterate=settings.TRANSLITERATE_CYRILLIC,
                    num_threads=settings.TORCH_NUM_THREADS,
                )
    return _service


def set_embedding_service(service: EmbeddingService | None) -> None:
    """Replace the singleton (used by tests)."""
    global _service
    with _service_lock:
        _service = service
