"""Bulk-import PDF files from the server's file system.

Example:
    docker compose exec web python manage.py import_pdfs /data/pdfs/*.pdf

Files go through exactly the same validation as browser uploads and are queued
for the indexer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from apps.documents.services.upload import UploadRejectedError, create_document


class _NamedFile(File):
    content_type = "application/pdf"


class Command(BaseCommand):
    help = "Import PDF files (or directories with PDF files) and queue them for indexing."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("paths", nargs="+", type=Path)

    def handle(self, *args: Any, paths: list[Path], **options: Any) -> None:
        files: list[Path] = []
        for path in paths:
            if path.is_dir():
                files.extend(sorted(p for p in path.iterdir() if p.suffix.lower() == ".pdf"))
            elif path.is_file():
                files.append(path)
            else:
                raise CommandError(f"Not found: {path}")

        imported = 0
        for path in files:
            with path.open("rb") as handle:
                uploaded = _NamedFile(handle, name=path.name)
                try:
                    document = create_document(uploaded)  # type: ignore[arg-type]
                except UploadRejectedError as exc:
                    self.stdout.write(self.style.WARNING(f"SKIP {path.name}: {exc}"))
                    continue
            imported += 1
            self.stdout.write(f"OK   {path.name} -> document {document.pk}")
        self.stdout.write(self.style.SUCCESS(f"Imported {imported} of {len(files)} file(s)."))
