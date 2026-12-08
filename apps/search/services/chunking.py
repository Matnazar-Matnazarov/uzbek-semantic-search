"""Tokenizer-aware, sentence-based chunking with overlap.

Each chunk belongs to exactly one PDF page, so every search hit maps to a single
page number. Chunks are packed from whole sentences up to ``max_tokens`` and the
last sentences of a chunk (up to ``overlap_tokens``) are repeated at the start
of the next one, so a thought that crosses a chunk boundary is still embedded
together with its context.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

TokenCounter = Callable[[str], int]

# Sentence end followed by whitespace and an upper-case letter (classic or reformed
# Uzbek Latin, Cyrillic), digit or opening quote.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+(?=[\"'«“(\-–—\dA-ZÖĞŞÇА-ЯЁЎҚҒҲ])")
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
# Fragments shorter than this many words are glued to the next sentence.
_MIN_SENTENCE_WORDS = 3
# A fragment ending in a common abbreviation ("2024 y.", "va h.k.", "5 mln.") is not a
# sentence end either. Ordinary short words such as "bu." or "edi." are not listed.
_ABBREVIATION_END_RE = re.compile(
    r"(?:^|\s)(?:[a-zöğşçа-я]\.|yy\.|h\.k\.|sh\.|ş\.|mln\.|mlrd\.|bet\.|ming\.)$", re.IGNORECASE
)
# Hard ceiling: multilingual-e5 truncates input after 512 tokens (incl. prefix).
_HARD_MAX_TOKENS = 480


class PageLike(Protocol):
    page_number: int
    text: str


@dataclass(frozen=True)
class Chunk:
    page_number: int
    text: str
    token_count: int


@dataclass(frozen=True)
class _Unit:
    text: str
    tokens: int


def split_sentences(text: str) -> list[str]:
    """Split a paragraph into sentences; very short fragments are merged forward."""
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text) if part.strip()]
    sentences: list[str] = []
    buffer = ""
    for part in parts:
        buffer = f"{buffer} {part}".strip() if buffer else part
        if len(buffer.split()) >= _MIN_SENTENCE_WORDS and not _ABBREVIATION_END_RE.search(buffer):
            sentences.append(buffer)
            buffer = ""
    if buffer:
        if sentences:
            sentences[-1] = f"{sentences[-1]} {buffer}"
        else:
            sentences.append(buffer)
    return sentences


class TextChunker:
    def __init__(
        self,
        count_tokens: TokenCounter,
        max_tokens: int = 256,
        overlap_tokens: int = 50,
        min_tokens: int = 25,
    ) -> None:
        if max_tokens <= 0 or max_tokens > _HARD_MAX_TOKENS:
            raise ValueError(f"max_tokens must be in 1..{_HARD_MAX_TOKENS}")
        if not 0 <= overlap_tokens < max_tokens:
            raise ValueError("overlap_tokens must be >= 0 and smaller than max_tokens")
        self.count_tokens = count_tokens
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.min_tokens = min_tokens

    def split_pages(self, pages: Iterable[PageLike]) -> list[Chunk]:
        chunks: list[Chunk] = []
        for page in pages:
            chunks.extend(self.split_page(page.page_number, page.text))
        return chunks

    def split_page(self, page_number: int, text: str) -> list[Chunk]:
        units = self._units(text)
        if not units:
            return []

        # Each group is (units, number of leading units repeated from the previous group).
        groups: list[tuple[list[_Unit], int]] = []
        current: list[_Unit] = []
        current_tokens = 0
        overlap_count = 0
        for unit in units:
            if current and current_tokens + unit.tokens > self.max_tokens:
                groups.append((current, overlap_count))
                current, current_tokens = self._overlap_tail(current, unit.tokens)
                overlap_count = len(current)
            current.append(unit)
            current_tokens += unit.tokens
        groups.append((current, overlap_count))

        # A tiny trailing group would add a near-duplicate vector: merge it backwards if it fits.
        if len(groups) > 1:
            last_units, last_overlap = groups[-1]
            new_units = last_units[last_overlap:]
            new_tokens = sum(unit.tokens for unit in new_units)
            previous_units, previous_overlap = groups[-2]
            previous_tokens = sum(unit.tokens for unit in previous_units)
            if new_tokens < self.min_tokens and previous_tokens + new_tokens <= _HARD_MAX_TOKENS:
                groups[-2] = (previous_units + new_units, previous_overlap)
                groups.pop()

        chunks: list[Chunk] = []
        for group, _ in groups:
            chunk_text = " ".join(unit.text for unit in group)
            chunks.append(
                Chunk(
                    page_number=page_number,
                    text=chunk_text,
                    token_count=self.count_tokens(chunk_text),
                )
            )
        return chunks

    def _overlap_tail(self, group: list[_Unit], next_tokens: int) -> tuple[list[_Unit], int]:
        """Trailing sentences of ``group`` repeated at the start of the next chunk."""
        budget = min(self.overlap_tokens, self.max_tokens - next_tokens)
        tail: list[_Unit] = []
        total = 0
        for unit in reversed(group):
            if total + unit.tokens > budget:
                break
            tail.insert(0, unit)
            total += unit.tokens
        if len(tail) == len(group):  # never repeat a whole chunk
            return [], 0
        return tail, total

    def _units(self, text: str) -> list[_Unit]:
        units: list[_Unit] = []
        for paragraph in _PARAGRAPH_SPLIT_RE.split(text):
            paragraph = " ".join(paragraph.split())
            if not paragraph:
                continue
            for sentence in split_sentences(paragraph):
                tokens = self.count_tokens(sentence)
                if tokens <= self.max_tokens:
                    units.append(_Unit(sentence, tokens))
                else:
                    units.extend(self._split_long_sentence(sentence))
        return units

    def _split_long_sentence(self, sentence: str) -> list[_Unit]:
        """Split a sentence longer than ``max_tokens`` into word windows."""
        units: list[_Unit] = []
        words: list[str] = []
        tokens = 0
        for word in sentence.split():
            word_tokens = self.count_tokens(word)
            if words and tokens + word_tokens > self.max_tokens:
                units.append(_Unit(" ".join(words), tokens))
                words, tokens = [], 0
            words.append(word)
            tokens += word_tokens
        if words:
            units.append(_Unit(" ".join(words), tokens))
        return units
