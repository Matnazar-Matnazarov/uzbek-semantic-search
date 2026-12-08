from django.urls import path

from apps.documents import views

app_name = "documents"

urlpatterns = [
    path("", views.document_list, name="list"),
    path("jadval/", views.document_table, name="table"),
    path("<int:pk>/ochirish/", views.document_delete, name="delete"),
    path("<int:pk>/qayta-indekslash/", views.document_reindex, name="reindex"),
    path("<int:pk>/pdf/", views.document_pdf, name="pdf"),
]
