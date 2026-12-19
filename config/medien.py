"""Bilder ausliefern, wenn kein Object Storage (S3) eingerichtet ist.

Ausgeliefert werden nur die Varianten unter varianten/, nie die Originale: Die können GPS-Daten
aus dem Handy enthalten. Mit S3 kommen die Bilder direkt aus dem Bucket, dann ist das hier aus.
"""

from django.conf import settings
from django.urls import re_path
from django.views.static import serve


def medien_urls():
    lokal = settings.STORAGES["default"]["BACKEND"] == "django.core.files.storage.FileSystemStorage"
    if not lokal or not (settings.DEBUG or settings.MEDIEN_AUSLIEFERN):
        return []
    praefix = settings.MEDIA_URL.strip("/")
    return [re_path(rf"^{praefix}/(?P<path>varianten/.+)$", serve, {"document_root": settings.MEDIA_ROOT})]
