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
# Control characters, BOM and soft hyphen.
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff\u00ad]")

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


def normalize_unicode(text: str) -> str:
    """NFC-normalise, unify apostrophes, drop control characters and soft hyphens."""
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_APOSTROPHES)
    return _CONTROL_RE.sub("", text)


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


def prepare_for_embedding(text: str, transliterate: bool = True) -> str:
    """Canonical form of a passage or query that is fed into the embedding model."""
    text = normalize_unicode(text)
    if transliterate and is_uzbek_cyrillic(text):
        text = transliterate_uzbek_cyrillic(text)
    return collapse_whitespace(text.replace("\n", " "))
