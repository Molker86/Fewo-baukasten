"""URLs der Plattform: Vermieterbereich, Anmeldung, Admin, Kalender-Links, Styleguide.

Die Websites der Vermieter laufen über config/urls_website.py, siehe MandantMiddleware.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.kalender import views as kalender_views
from apps.plattform import views as plattform_views
from apps.website import views as website_views
from config.medien import medien_urls

admin.site.site_header = f"{settings.PLATTFORM_NAME}: Plattform"
admin.site.site_title = settings.PLATTFORM_NAME

urlpatterns = [
    path("", plattform_views.startseite, name="startseite"),
    path("admin/", admin.site.urls),
    path("konto/", include("allauth.urls")),
    path("verwaltung/", include("apps.verwaltung.urls")),
    path("kalender/<str:token>.ics", kalender_views.export, name="ical_export"),
    path("plattform/", include("apps.plattform.urls")),
    path("styleguide/", website_views.styleguide, name="styleguide"),
]

urlpatterns += medien_urls()
