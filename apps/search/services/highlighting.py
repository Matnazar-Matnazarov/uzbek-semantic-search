"""Semantic highlighting: mark the sentence of a passage that is closest to the query.

This uses the same embedding model as the search itself (not keyword matching),
so the highlighted sentence can contain none of the query words.

The sentence vectors are computed once, at indexing time (``sentence_texts`` and
``pack_vectors``), and stored next to the chunk. At query time highlighting is a
dot product over at most a few hundred numbers per result: no model call.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from apps.search.services.chunking import split_sentences

_STORAGE_DTYPE = np.float16  # half the size of float32; plenty for picking the best sentence


@dataclass(frozen=True)
class Segment:
    text: str
    highlighted: bool


@dataclass(frozen=True)
class HighlightedText:
    segments: tuple[Segment, ...]
    best_sentence_similarity: float | None


def sentence_texts(passage: str) -> list[str]:
    """Sentences of a passage, in the form that is embedded and later highlighted.

    Passages with fewer than two sentences return an empty list: highlighting the
    only sentence would carry no information.
    """
    sentences = split_sentences(" ".join(passage.split()))
    return sentences if len(sentences) >= 2 else []


def pack_vectors(vectors: np.ndarray) -> bytes:
    return np.ascontiguousarray(vectors, dtype=_STORAGE_DTYPE).tobytes()


def unpack_vectors(data: bytes | memoryview | None, dimension: int) -> np.ndarray | None:
    if not data:
        return None
    return np.frombuffer(bytes(data), dtype=_STORAGE_DTYPE).reshape(-1, dimension)


def highlight_best_sentence(
    passage: str, sentence_vectors: np.ndarray | None, query_vector: np.ndarray
) -> HighlightedText | None:
    """Mark the sentence whose stored vector is closest to the query vector.

    Returns None (plain text) when the passage has no stored sentence vectors or when
    they do not match its sentences any more (e.g. indexed by an older version).
    """
    sentences = sentence_texts(passage)
    if sentence_vectors is None or not sentences or len(sentences) != len(sentence_vectors):
        return None
    scores = sentence_vectors.astype(np.float32) @ query_vector
    best = int(np.argmax(scores))
    segments = tuple(Segment(sentence, index == best) for index, sentence in enumerate(sentences))
    return HighlightedText(segments, float(scores[best]))
