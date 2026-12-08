from __future__ import annotations

from typing import Any

from django import forms
from django.conf import settings


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultiplePdfField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data: Any, initial: Any = None) -> list[Any]:
        files = data if isinstance(data, list | tuple) else [data]
        files = [f for f in files if f]
        if not files:
            raise forms.ValidationError("Kamida bitta PDF faylni tanlang.", code="required")
        if len(files) > settings.MAX_FILES_PER_UPLOAD:
            raise forms.ValidationError(
                f"Bir martada {settings.MAX_FILES_PER_UPLOAD} tadan ko'p fayl yuklab bo'lmaydi.",
                code="too_many",
            )
        return [super(MultiplePdfField, self).clean(f, initial) for f in files]


class DocumentUploadForm(forms.Form):
    files = MultiplePdfField(
        label="PDF fayllar",
        widget=MultipleFileInput(attrs={"accept": "application/pdf,.pdf"}),
        error_messages={"required": "Kamida bitta PDF faylni tanlang."},
    )
