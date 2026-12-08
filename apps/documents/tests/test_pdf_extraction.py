import pymupdf
import pytest

from apps.documents.services.pdf_extraction import PdfExtractionError, count_pages, extract_pages


def test_text_is_extracted_per_page_with_original_page_numbers(make_pdf):
    data = make_pdf(
        [
            "Birinchi sahifa: ish haqi tarif stavkasi asosida hisoblanadi.",
            "Ikkinchi sahifa: inflyatsiya narxlarning umumiy o'sishidir.",
            "Uchinchi sahifa: mehnat unumdorligi ishlab chiqarish hajmiga bog'liq.",
        ]
    )
    result = extract_pages(data)
    assert result.page_count == 3
    assert [p.page_number for p in result.text_pages] == [1, 2, 3]
    assert "ish haqi" in result.pages[0].text
    assert "inflyatsiya" in result.pages[1].text
    assert "inflyatsiya" not in result.pages[0].text


def test_empty_pages_are_kept_out_of_text_pages_but_counted(make_pdf):
    data = make_pdf(
        [
            "Birinchi sahifadagi yetarlicha uzun matn.",
            None,
            "Uchinchi sahifadagi yetarlicha uzun matn.",
        ]
    )
    result = extract_pages(data)
    assert result.page_count == 3
    assert [p.page_number for p in result.text_pages] == [1, 3]
    assert result.pages_without_text == 1


def test_scanned_pdf_without_text_is_rejected_with_ocr_hint(make_pdf):
    data = make_pdf([None, None], image_pages=(0, 1))
    with pytest.raises(PdfExtractionError, match="skanerlangan"):
        extract_pages(data)


def test_pdf_with_only_blank_pages_is_rejected(make_pdf):
    with pytest.raises(PdfExtractionError, match="matn topilmadi"):
        extract_pages(make_pdf([None, None]))


def test_partially_scanned_pdf_indexes_text_pages(make_pdf):
    data = make_pdf(["Matnli sahifa: korxona daromadi va xarajatlari.", None], image_pages=(1,))
    result = extract_pages(data)
    assert [p.page_number for p in result.text_pages] == [1]
    assert result.pages[1].has_images


@pytest.mark.parametrize("payload", [b"", b"not a pdf at all", b"%PDF-1.7\n garbage \x00\x01"])
def test_invalid_pdf_is_rejected(payload):
    with pytest.raises(PdfExtractionError):
        count_pages(payload)


def test_running_headers_and_page_numbers_are_removed():
    document = pymupdf.open()
    for i in range(1, 6):
        page = document.new_page(width=595, height=842)
        page.insert_text((50, 40), "IQTISODIYOT ASOSLARI", fontsize=9)
        page.insert_textbox(
            pymupdf.Rect(50, 100, 545, 700),
            f"Sahifa matni {i}: bu yerda mazmunli gap yozilgan. " + "Qo'shimcha jumla. " * i,
            fontsize=11,
        )
        page.insert_text((290, 810), str(i), fontsize=9)
    result = extract_pages(document.tobytes())
    for page in result.pages:
        assert "IQTISODIYOT ASOSLARI" not in page.text
        assert "mazmunli gap" in page.text
        assert page.text.strip().endswith("jumla.")


def test_table_of_contents_dot_leaders_are_removed(make_pdf):
    result = extract_pages(make_pdf(["1.4. Inflyatsion kutilmalar va prognoz ................ 18"]))
    assert result.pages[0].text == "1.4. Inflyatsion kutilmalar va prognoz 18"
