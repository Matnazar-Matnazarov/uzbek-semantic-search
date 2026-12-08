from pathlib import Path

import pytest
from django.urls import reverse

from apps.documents.models import Document
from apps.documents.services.upload import (
    DuplicateDocumentError,
    UploadRejectedError,
    create_document,
    display_filename,
)

pytestmark = pytest.mark.django_db


def test_valid_pdf_is_stored_and_queued(make_upload):
    document = create_document(
        make_upload("Mehnat kodeksi.pdf", pages=["Birinchi sahifa matni.", "Ikkinchi."])
    )
    assert document.status == Document.Status.PENDING
    assert document.original_filename == "Mehnat kodeksi.pdf"
    assert document.page_count == 2
    assert len(document.sha256) == 64
    stored = Path(document.file.path)
    assert stored.exists()
    # The user-provided name is never used on disk.
    assert stored.name != "Mehnat kodeksi.pdf"
    assert stored.suffix == ".pdf"


def test_upload_view_accepts_multiple_files(client, make_upload):
    response = client.post(
        reverse("documents:list"),
        {
            "files": [
                make_upload("a.pdf", pages=["Birinchi hujjat."]),
                make_upload("b.pdf", pages=["Ikkinchi hujjat."]),
            ]
        },
        follow=True,
    )
    assert response.status_code == 200
    assert Document.objects.count() == 2
    assert "navbatiga qo&#x27;yildi" in response.content.decode()


@pytest.mark.parametrize(
    ("name", "content", "content_type", "message"),
    [
        ("notes.txt", b"%PDF-1.4 fake", "text/plain", "Faqat PDF"),
        ("hujjat.pdf", b"", "application/pdf", "bo'sh"),
        ("hujjat.pdf", b"<html>not a pdf</html>", "application/pdf", "PDF formatiga mos emas"),
        ("hujjat.pdf", b"%PDF-1.7\n\x00\x01 corrupted", "application/pdf", "buzilgan"),
        ("hujjat.pdf", None, "image/png", "PDF emas"),
    ],
)
def test_invalid_files_are_rejected(make_upload, name, content, content_type, message):
    upload = make_upload(name, content=content, content_type=content_type)
    with pytest.raises(UploadRejectedError, match=message):
        create_document(upload)
    assert Document.objects.count() == 0


def test_too_large_file_is_rejected(make_upload, settings):
    settings.MAX_UPLOAD_SIZE = 100
    with pytest.raises(UploadRejectedError, match="MB dan oshmasligi"):
        create_document(make_upload())


def test_too_many_pages_is_rejected(make_upload, settings):
    settings.MAX_PDF_PAGES = 2
    with pytest.raises(UploadRejectedError, match="Sahifalar soni"):
        create_document(make_upload(pages=["a", "b", "c"]))


def test_duplicate_is_detected_by_checksum_even_with_another_name(make_upload, make_pdf):
    content = make_pdf(["Bir xil mazmunli hujjat."])
    first = create_document(make_upload("asl.pdf", content=content))
    with pytest.raises(DuplicateDocumentError) as excinfo:
        create_document(make_upload("nusxa.pdf", content=content))
    assert excinfo.value.existing == first
    assert Document.objects.count() == 1


def test_rejected_upload_shows_error_in_uzbek(client, make_upload, make_pdf):
    content = make_pdf(["Bir xil mazmunli hujjat."])
    create_document(make_upload("asl.pdf", content=content))
    response = client.post(
        reverse("documents:list"),
        {"files": [make_upload("nusxa.pdf", content=content)]},
        follow=True,
    )
    assert "avval yuklangan" in response.content.decode()
    assert Document.objects.count() == 1


def test_upload_view_without_file_shows_form_error(client):
    response = client.post(reverse("documents:list"), {})
    assert response.status_code == 200
    assert "Kamida bitta PDF" in response.content.decode()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Users\\me\\Hisobot.pdf", "Hisobot.pdf"),
        ("ok\x00name.pdf", "okname.pdf"),
        ("", "hujjat.pdf"),
    ],
)
def test_display_filename_strips_paths_and_control_characters(raw, expected):
    assert display_filename(raw) == expected
