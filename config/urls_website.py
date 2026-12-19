"""URLs der Vermieter-Websites. Aktiv, sobald die Middleware einen Mandanten erkannt hat."""

from django.urls import include, path

from config.medien import medien_urls

urlpatterns = [path("", include("apps.website.urls")), *medien_urls()]
