"""Semantic highlighting: mark the sentence of a passage that is closest to the query.

This uses the same embedding model as the search itself (not keyword matching),
so the highlighted sentence can contain none of the query words.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from apps.search.services.chunking import split_sentences

if TYPE_CHECKING:
    from apps.search.services.embedding import EmbeddingService

MAX_SENTENCES_PER_PASSAGE = 40


@dataclass(frozen=True)
class Segment:
    text: str
    highlighted: bool


@dataclass(frozen=True)
class HighlightedText:
    segments: tuple[Segment, ...]
    best_sentence_similarity: float | None


def highlight_best_sentence(
    passages: Sequence[str], query_vector: np.ndarray, embedder: EmbeddingService
) -> list[HighlightedText]:
    sentence_lists = [
        split_sentences(" ".join(p.split()))[:MAX_SENTENCES_PER_PASSAGE] for p in passages
    ]
    flat = [sentence for sentences in sentence_lists for sentence in sentences]
    vectors = embedder.embed_passages(flat) if flat else np.zeros((0, len(query_vector)))
    scores = vectors @ query_vector if len(flat) else np.zeros(0)

    highlighted: list[HighlightedText] = []
    offset = 0
    for passage, sentences in zip(passages, sentence_lists, strict=True):
        passage_scores = scores[offset : offset + len(sentences)]
        offset += len(sentences)
        if len(sentences) < 2:
            # Highlighting the only sentence carries no information.
            highlighted.append(HighlightedText((Segment(passage, False),), None))
            continue
        best = int(np.argmax(passage_scores))
        segments = tuple(
            Segment(sentence, index == best) for index, sentence in enumerate(sentences)
        )
        highlighted.append(HighlightedText(segments, float(passage_scores[best])))
    return highlighted
