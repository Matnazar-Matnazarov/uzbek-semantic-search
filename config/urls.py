from django.urls import include, path

from apps.documents.views import healthz

urlpatterns = [
    path("", include("apps.search.urls")),
    path("hujjatlar/", include("apps.documents.urls")),
    path("healthz/", healthz, name="healthz"),
]
