import pytest

from apps.search.services.text_normalization import (
    collapse_whitespace,
    is_uzbek_cyrillic,
    new_alphabet_to_classic,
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


@pytest.mark.parametrize(
    ("broken", "fixed"),
    [
        ("måhnat unumdorligi", "mehnat unumdorligi"),
        ("shaіobchalari", "shahobchalari"),
        ("ovšatlanish", "ovqatlanish"),
        ("ªanday", "Qanday"),
        ("invеstitsiyalar", "investitsiyalar"),  # Cyrillic "е" inside a Latin word
        ("qanday to'lanadiQ Mehnat", "qanday to'lanadi? Mehnat"),
        ("IQ testi va QQS", "IQ testi va QQS"),
    ],
)
def test_legacy_font_glyphs_in_latin_words_are_repaired(broken, fixed):
    assert normalize_unicode(broken) == fixed


def test_real_cyrillic_words_are_not_touched_by_glyph_repair():
    assert normalize_unicode("Ўзбекистон иқтисодиёти") == "Ўзбекистон иқтисодиёти"
    assert normalize_unicode("заработная плата") == "заработная плата"


def test_garbled_text_detection():
    from apps.search.services.text_normalization import looks_garbled

    assert looks_garbled("аааааааааа аааааааааа ааааа ааааааааааа аааа аааа ааааа ааааааа")
    assert looks_garbled("х х Р мин х R 3) а а у )2 l l )1 мах 1 0 х х 1 x n у")
    assert not looks_garbled(
        "Xodimning oylik ish haqi ishlagan vaqti va tarif stavkasi asosida aniqlanadi."
    )


def test_private_use_symbol_glyphs_are_removed():
    assert normalize_unicode("a  b") == "a  b"


def test_single_repeated_letter_block_is_garbled():
    from apps.search.services.text_normalization import looks_garbled

    assert looks_garbled("ааааааааааа")
    assert not looks_garbled("Jadval")


@pytest.mark.parametrize(
    ("reformed", "classic"),
    [
        ("Özbekiston", "O'zbekiston"),
        ("ğişt", "g'isht"),
        ("Şahar va çoy", "Shahar va choy"),
        ("ŞAHAR ÇOY ÖZBEK", "SHAHAR CHOY O'ZBEK"),
        ("Töğri", "To'g'ri"),
        ("ōzbek", "o'zbek"),  # 2021 draft letter
        ("o\u0308zbek", "o'zbek"),  # o + combining diaeresis
        ("ish haqi", "ish haqi"),
    ],
)
def test_reformed_alphabet_is_mapped_to_classic_spelling_for_embedding(reformed, classic):
    assert prepare_for_embedding(reformed) == classic


def test_russian_and_english_text_is_unchanged_by_alphabet_mapping():
    assert new_alphabet_to_classic("Заработная плата и salary") == "Заработная плата и salary"
