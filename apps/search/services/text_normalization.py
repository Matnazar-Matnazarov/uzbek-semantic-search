"""Text normalisation shared by indexing and querying.

The same transformation must be applied to passages and queries, otherwise
trivially equivalent spellings (``o‘``, ``oʻ`` and ``o'``) would be embedded
differently.
"""

from __future__ import annotations

import re
import unicodedata

# All apostrophe-like characters used in Uzbek Latin texts are mapped to ASCII "'".
_APOSTROPHES = str.maketrans(
    {
        "\u02bb": "'",  # modifier letter turned comma (official o\u02bb / g\u02bb sign)
        "\u02bc": "'",  # modifier letter apostrophe (tutuq belgisi)
        "\u2018": "'",  # left single quotation mark
        "\u2019": "'",  # right single quotation mark
        "\u0060": "'",  # grave accent
        "\u00b4": "'",  # acute accent
        "\u02b9": "'",  # modifier letter prime
    }
)

# Horizontal whitespace including NBSP, the U+2000..U+200B block, narrow NBSP and ideographic space.
_WHITESPACE_RE = re.compile(r"[ \t\u00a0\u2000-\u200b\u202f\u205f\u3000]+")
# Control characters, BOM, soft hyphen and Private Use Area glyphs (symbol fonts).
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff\u00ad\ue000-\uf8ff]")

# Letters that exist in Uzbek Cyrillic but not in Russian.
_UZBEK_ONLY_CYRILLIC = set("ўқғҳЎҚҒҲ")
_CYRILLIC_VOWELS = set("аеёиоуэюяўАЕЁИОУЭЮЯЎ")

_CYRILLIC_TO_LATIN: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ё": "yo", "ж": "j",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "'", "ь": "",
    "ы": "i", "э": "e", "ю": "yu", "я": "ya", "ў": "o'", "қ": "q", "ғ": "g'",
    "ҳ": "h",
}  # fmt: skip


# Glyphs that legacy (pre-Unicode) Uzbek fonts and careless typing put inside Latin words.
# Observed in real PDFs: "måhnat" (mehnat), "shaіobcha" (shahobcha), "chišarish" (chiqarish),
# "ªanday" (Qanday) and Cyrillic look-alikes such as "invеstitsiya" with a Cyrillic "е".
_LEGACY_LATIN_GLYPHS = str.maketrans(
    {
        "\u00e5": "e",  # å
        "\u0456": "h",  # Cyrillic і used for h
        "\u0161": "q",  # š
        "\u00aa": "Q",  # ª
        "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
        "\u0445": "x", "\u0443": "y", "\u0410": "A", "\u0415": "E", "\u041e": "O",
        "\u0420": "P", "\u0421": "C", "\u0425": "X", "\u041c": "M", "\u0422": "T",
        "\u041a": "K", "\u0412": "B", "\u041d": "H",
    }
)  # fmt: skip
_WORD_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def _repair_word(match: re.Match[str]) -> str:
    word = match.group(0)
    ascii_letters = sum(1 for char in word if char.isascii() and char.isalpha())
    if ascii_letters == 0 or ascii_letters == len(word.replace("'", "")):
        return word
    # Only words that are mostly Latin are repaired; real Cyrillic words stay intact.
    if ascii_letters * 2 < len(word):
        return word
    return word.translate(_LEGACY_LATIN_GLYPHS)


# The same legacy fonts render "?" as "Q": "to'lanadiQ", "tushuntiringQ". Uzbek words never
# end in a capital Q after lower-case letters, so this is safe to restore.
_LEGACY_QUESTION_MARK_RE = re.compile(r"(?<=[a-z'])Q(?=\s|$|[\d)])")


def repair_mixed_script(text: str) -> str:
    """Fix Latin words that contain legacy-font or Cyrillic look-alike characters."""
    text = _WORD_RE.sub(_repair_word, text)
    return _LEGACY_QUESTION_MARK_RE.sub("?", text)


def looks_garbled(text: str) -> bool:
    """Heuristic for text extracted from fonts without a Unicode mapping.

    Typical symptoms: words made of one or two repeated letters ("аааааа аааа") or
    long runs of single-character tokens produced by formulas.
    """
    words = re.findall(r"[^\W\d_]{4,}", text)
    repetitive = sum(1 for word in words if len(set(word.lower())) <= 2)
    if words and repetitive / len(words) > 0.5 and (len(words) >= 3 or repetitive == len(words)):
        return True
    tokens = text.split()
    single = sum(1 for token in tokens if len(token) == 1)
    return len(tokens) >= 8 and single / len(tokens) > 0.45


def normalize_unicode(text: str) -> str:
    """NFC-normalise, unify apostrophes, drop control characters and soft hyphens."""
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_APOSTROPHES)
    text = _CONTROL_RE.sub("", text)
    return repair_mixed_script(text)


def collapse_whitespace(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", text).strip()


def is_uzbek_cyrillic(text: str) -> bool:
    """True when the text contains letters that only Uzbek Cyrillic uses (ў, қ, ғ, ҳ).

    Russian passages do not contain these letters, so they are left untouched.
    """
    return any(char in _UZBEK_ONLY_CYRILLIC for char in text)


def transliterate_uzbek_cyrillic(text: str) -> str:
    """Transliterate Uzbek Cyrillic to the official Latin alphabet."""
    result: list[str] = []
    length = len(text)
    for index, char in enumerate(text):
        lower = char.lower()
        if lower not in _CYRILLIC_TO_LATIN and lower != "е":
            result.append(char)
            continue

        previous = text[index - 1] if index > 0 else ""
        if lower == "е":
            # "е" is "ye" at the start of a word and after a vowel or ъ/ь.
            word_start = not previous.isalpha()
            after_vowel = previous in _CYRILLIC_VOWELS or previous.lower() in {"ъ", "ь"}
            latin = "ye" if (word_start or after_vowel) else "e"
        else:
            latin = _CYRILLIC_TO_LATIN[lower]

        if char.isupper() and latin:
            following = text[index + 1] if index + 1 < length else ""
            if len(latin) > 1 and following.isupper():
                latin = latin.upper()
            else:
                latin = latin[0].upper() + latin[1:]
        result.append(latin)
    return "".join(result)


# Letters of the reformed Uzbek Latin alphabet (law O'RQ-1184 of 21 October 2026, in force
# from 22 April 2027) and the classic spelling they replace. The 2021 draft used "ō" for
# o', and "ș" (comma below) is a frequent typo for "ş"; both are accepted as well.
_NEW_ALPHABET_LETTERS = {
    "ö": "o'", "ō": "o'", "ğ": "g'", "ş": "sh", "ș": "sh", "ç": "ch",
}  # fmt: skip
_NEW_ALPHABET_RE = re.compile("[" + "".join(_NEW_ALPHABET_LETTERS) + "]", re.IGNORECASE)


def _classic_letter(match: re.Match[str]) -> str:
    char = match.group(0)
    classic = _NEW_ALPHABET_LETTERS[char.lower()]
    if char.islower():
        return classic
    text, end = match.string, match.end()
    next_is_upper = end < len(text) and text[end].isupper()
    previous_is_upper = match.start() > 0 and text[match.start() - 1].isupper()
    if len(classic) == 2 and classic[1].isalpha() and (next_is_upper or previous_is_upper):
        return classic.upper()  # "ŞAHAR" -> "SHAHAR"
    return classic[0].upper() + classic[1:]  # "Şahar" -> "Shahar", "Özbek" -> "O'zbek"


def new_alphabet_to_classic(text: str) -> str:
    """Rewrite the reformed alphabet (ö, ğ, ş, ç) in the classic spelling (o', g', sh, ch).

    PDFs and queries may use the classic Latin alphabet, the reformed one or Cyrillic.
    The embedding model has seen almost only the classic spelling, so all three are
    brought to it before embedding: "özbek", "o'zbek" and "ўзбек" get the same vector.
    """
    if not _NEW_ALPHABET_RE.search(text):
        return text
    return _NEW_ALPHABET_RE.sub(_classic_letter, text)


def prepare_for_embedding(text: str, transliterate: bool = True) -> str:
    """Canonical form of a passage or query that is fed into the embedding model.

    Classic Latin, reformed Latin and (optionally) Uzbek Cyrillic are all mapped to
    classic Latin; the stored and displayed text keeps its original spelling.
    """
    text = normalize_unicode(text)
    if transliterate and is_uzbek_cyrillic(text):
        text = transliterate_uzbek_cyrillic(text)
    text = new_alphabet_to_classic(text)
    return collapse_whitespace(text.replace("\n", " "))
