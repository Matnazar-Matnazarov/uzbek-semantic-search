import pytest

from apps.search.services.text_normalization import (
    collapse_whitespace,
    is_uzbek_cyrillic,
    normalize_unicode,
    prepare_for_embedding,
    transliterate_uzbek_cyrillic,
)


@pytest.mark.parametrize(
    "raw",
    ["oʻzbek gʻalla", "o‘zbek g‘alla", "o’zbek g’alla", "o`zbek g`alla"],
)
def test_apostrophe_variants_are_unified(raw):
    assert normalize_unicode(raw) == "o'zbek g'alla"


def test_soft_hyphen_and_control_characters_are_removed():
    assert normalize_unicode("ish­haqi\x00") == "ishhaqi"


def test_collapse_whitespace_handles_nbsp():
    assert collapse_whitespace("  ish   haqi\t ") == "ish haqi"


@pytest.mark.parametrize(
    ("cyrillic", "latin"),
    [
        ("Ўзбекистон", "O'zbekiston"),
        ("иш ҳақи", "ish haqi"),
        ("Ер ва сув", "Yer va suv"),
        ("шаҳар", "shahar"),
        ("ғалла", "g'alla"),
        ("меҳнат унумдорлиги", "mehnat unumdorligi"),
        ("ЎЗБЕКИСТОН", "O'ZBEKISTON"),
        ("Шаҳар", "Shahar"),
        ("мъёр", "m'yor"),
        ("иқтисодиёт", "iqtisodiyot"),
    ],
)
def test_transliteration(cyrillic, latin):
    assert transliterate_uzbek_cyrillic(cyrillic) == latin


def test_russian_text_is_not_detected_as_uzbek():
    assert not is_uzbek_cyrillic("заработная плата работника")
    assert is_uzbek_cyrillic("ходимнинг ойлик иш ҳақи")


def test_prepare_for_embedding_transliterates_only_uzbek_cyrillic():
    assert prepare_for_embedding("Иш ҳақи\nқандай") == "Ish haqi qanday"
    assert prepare_for_embedding("заработная плата") == "заработная плата"
    assert prepare_for_embedding("Иш ҳақи", transliterate=False) == "Иш ҳақи"
