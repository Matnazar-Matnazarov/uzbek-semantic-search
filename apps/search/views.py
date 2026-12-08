from __future__ import annotations

import logging

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from apps.documents.selectors import library_stats
from apps.search.services.semantic_search import InvalidQueryError, semantic_search

logger = logging.getLogger(__name__)


@require_safe
def search(request: HttpRequest) -> HttpResponse:
    """Search page. HTMX requests receive only the results fragment."""
    query = request.GET.get("q", "").strip()
    context: dict[str, object] = {"query": query, "stats": library_stats()}
    if query:
        try:
            context["response"] = semantic_search(query)
        except InvalidQueryError as exc:
            context["error"] = str(exc)
        except Exception:
            logger.exception("Search failed for query %r", query)
            context["error"] = (
                "Qidiruvda kutilmagan xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring."
            )

    template = (
        "search/_results.html"
        if request.headers.get("HX-Request") == "true"
        else "search/index.html"
    )
    return render(request, template, context)
