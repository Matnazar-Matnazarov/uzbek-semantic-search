import itertools

import pytest

from apps.search.services.chunking import TextChunker, split_sentences


def words(n: int, prefix: str = "so'z") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


def count(text: str) -> int:
    return len(text.split())


def sentence(i: int, length: int = 10) -> str:
    return f"Gap{i} " + " ".join(f"w{i}_{j}" for j in range(length - 1)) + "."


def test_split_sentences_keeps_short_fragments_attached():
    text = "Mehnat haqi 2024 y. 1-yanvardan oshirildi. Bu qaror barcha xodimlarga taalluqli."
    assert split_sentences(text) == [
        "Mehnat haqi 2024 y. 1-yanvardan oshirildi.",
        "Bu qaror barcha xodimlarga taalluqli.",
    ]


def test_sentences_starting_with_reformed_alphabet_letters_are_split():
    text = (
        "Ish haqi oyiga bir marta to'lanadi. Şahar korxonalarida ham shunday. "
        "Özbekiston qonuni bor."
    )
    assert split_sentences(text) == [
        "Ish haqi oyiga bir marta to'lanadi.",
        "Şahar korxonalarida ham shunday.",
        "Özbekiston qonuni bor.",
    ]


def test_short_page_becomes_single_chunk_with_page_number():
    chunker = TextChunker(count, max_tokens=50, overlap_tokens=10, min_tokens=5)
    chunks = chunker.split_page(7, "Ish haqi tarif stavkasi asosida hisoblanadi. Mukofot alohida.")
    assert len(chunks) == 1
    assert chunks[0].page_number == 7
    assert chunks[0].token_count == count(chunks[0].text)


def test_chunks_respect_max_tokens_and_overlap():
    text = " ".join(sentence(i) for i in range(20))  # 20 sentences x 10 tokens
    chunker = TextChunker(count, max_tokens=50, overlap_tokens=20, min_tokens=5)
    chunks = chunker.split_page(1, text)

    assert len(chunks) > 1
    assert all(chunk.token_count <= 50 for chunk in chunks)
    for previous, current in itertools.pairwise(chunks):
        # The last two sentences (20 tokens) of a chunk open the next one.
        tail = previous.text.split(". ")[-2:]
        assert current.text.startswith(tail[0])
    # Every sentence is present in at least one chunk.
    joined = " ".join(chunk.text for chunk in chunks)
    for i in range(20):
        assert f"Gap{i} " in joined


def test_zero_overlap_produces_disjoint_chunks():
    text = " ".join(sentence(i) for i in range(10))
    chunker = TextChunker(count, max_tokens=30, overlap_tokens=0, min_tokens=1)
    chunks = chunker.split_page(1, text)
    assert sum(chunk.token_count for chunk in chunks) == 100


def test_tiny_trailing_chunk_is_merged_into_previous():
    text = " ".join(sentence(i) for i in range(5)) + " Oxirgi qisqa gap bu."
    chunker = TextChunker(count, max_tokens=50, overlap_tokens=0, min_tokens=8)
    chunks = chunker.split_page(1, text)
    assert len(chunks) == 1
    assert chunks[0].text.endswith("Oxirgi qisqa gap bu.")


def test_long_sentence_is_split_into_word_windows():
    chunker = TextChunker(count, max_tokens=40, overlap_tokens=5, min_tokens=1)
    chunks = chunker.split_page(3, words(130))
    assert len(chunks) >= 4
    assert all(chunk.token_count <= 40 for chunk in chunks)
    assert all(chunk.page_number == 3 for chunk in chunks)


def test_split_pages_never_mixes_pages():
    class Page:
        def __init__(self, number, text):
            self.page_number, self.text = number, text

    chunker = TextChunker(count, max_tokens=30, overlap_tokens=5, min_tokens=1)
    chunks = chunker.split_pages([Page(1, sentence(1)), Page(2, sentence(2)), Page(4, sentence(4))])
    assert [(c.page_number, c.text.split()[0]) for c in chunks] == [
        (1, "Gap1"),
        (2, "Gap2"),
        (4, "Gap4"),
    ]


def test_empty_text_gives_no_chunks():
    assert TextChunker(count).split_page(1, "  \n\n ") == []


@pytest.mark.parametrize(("max_tokens", "overlap"), [(0, 0), (600, 10), (50, 50), (50, -1)])
def test_invalid_configuration_is_rejected(max_tokens, overlap):
    with pytest.raises(ValueError, match="must be"):
        TextChunker(count, max_tokens=max_tokens, overlap_tokens=overlap)
