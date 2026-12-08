from __future__ import annotations

import logging

from django.contrib import messages
from django.db import connection
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.documents.forms import DocumentUploadForm
from apps.documents.models import Document
from apps.documents.selectors import library_stats, list_documents
from apps.documents.services.lifecycle import delete_document, request_reindex
from apps.documents.services.upload import UploadRejectedError, create_document

logger = logging.getLogger(__name__)


def _is_htmx(request: HttpRequest) -> bool:
    return request.headers.get("HX-Request") == "true"


def _table_context() -> dict[str, object]:
    return {"documents": list_documents(), "stats": library_stats()}


@require_http_methods(["GET", "HEAD", "POST"])
def document_list(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            for uploaded in form.cleaned_data["files"]:
                try:
                    document = create_document(uploaded)
                except UploadRejectedError as exc:
                    messages.error(request, f"{uploaded.name}: {exc}")
                else:
                    messages.success(
                        request,
                        f"«{document.original_filename}» yuklandi va "
                        "indekslash navbatiga qo'yildi.",
                    )
            return redirect("documents:list")
    else:
        form = DocumentUploadForm()
    return render(request, "documents/list.html", {"form": form, **_table_context()})


@require_safe
def document_table(request: HttpRequest) -> HttpResponse:
    """HTMX fragment polled while documents are being processed."""
    return render(request, "documents/_table.html", _table_context())


@require_POST
def document_delete(request: HttpRequest, pk: int) -> HttpResponse:
    document = get_object_or_404(Document, pk=pk)
    name = document.original_filename
    delete_document(document)
    messages.success(request, f"«{name}» hujjati o'chirildi.")
    if _is_htmx(request):
        return render(request, "documents/_table.html", _table_context())
    return redirect("documents:list")


@require_POST
def document_reindex(request: HttpRequest, pk: int) -> HttpResponse:
    document = get_object_or_404(Document, pk=pk)
    if request_reindex(document):
        messages.info(
            request, f"«{document.original_filename}» qayta indekslash navbatiga qo'yildi."
        )
    else:
        messages.warning(request, "Hujjat hozir qayta ishlanmoqda, keyinroq urinib ko'ring.")
    if _is_htmx(request):
        return render(request, "documents/_table.html", _table_context())
    return redirect("documents:list")


@require_safe
def document_pdf(request: HttpRequest, pk: int) -> FileResponse:
    """Stream the stored PDF. Files are looked up only by primary key, never by path."""
    document = get_object_or_404(Document, pk=pk)
    try:
        handle = document.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404("PDF fayl topilmadi") from exc
    response = FileResponse(
        handle,
        content_type="application/pdf",
        as_attachment=False,
        filename=document.original_filename,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=3600"
    return response


@require_safe
def healthz(request: HttpRequest) -> JsonResponse:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        logger.exception("Health check failed")
        return JsonResponse({"status": "error"}, status=503)
    return JsonResponse({"status": "ok"})
