"""Erkennt an Hostname oder Vorschau-Pfad, welcher Vermieter gemeint ist.

- Plattform-Hostnamen (PLATTFORM_HOSTS) bekommen die Plattform-URLs.
- /vorschau/<kurzname>/... auf der Plattform zeigt die Website eines Vermieters ohne eigene Domain.
- Jeder andere Hostname wird in der Domain-Tabelle gesucht. Unbekannte Hostnamen bekommen sofort 404.
"""

import re

from django.conf import settings
from django.http import HttpResponseNotFound, HttpResponsePermanentRedirect
from django.http.request import split_domain_port
from django.urls import get_script_prefix, set_script_prefix

from .models import Mandant

VORSCHAU = re.compile(r"^/vorschau/(?P<slug>[-a-z0-9_]+)(?P<rest>/.*)?$")
WEBSITE_URLCONF = "config.urls_website"
TECHNIK = "/plattform/"


class MandantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.mandant = None
        request.ist_vorschau = False
        if request.path_info.startswith(TECHNIK):
            # Gesundheitscheck und CRON-Aufrufe des Hosters kommen über dessen eigenen Hostnamen
            return self.get_response(request)
        host, _port = split_domain_port(request.get_host())
        host = host.lower().rstrip(".")

        if host in settings.PLATTFORM_HOSTS:
            treffer = VORSCHAU.match(request.path_info)
            if treffer:
                return self._vorschau(request, treffer)
            return self.get_response(request)

        mandant = Mandant.objects.filter(domains__hostname=host, aktiv=True).first()
        if mandant is None:
            return HttpResponseNotFound("Diese Domain ist hier nicht eingerichtet.", content_type="text/plain")
        request.mandant = mandant
        request.urlconf = WEBSITE_URLCONF
        return self.get_response(request)

    def _vorschau(self, request, treffer):
        slug = treffer["slug"]
        if treffer["rest"] is None:
            return HttpResponsePermanentRedirect(f"/vorschau/{slug}/")
        mandant = Mandant.objects.filter(slug=slug).first()
        if mandant is None:
            return HttpResponseNotFound("Diese Vorschau gibt es nicht.", content_type="text/plain")
        request.mandant = mandant
        request.ist_vorschau = True
        request.urlconf = WEBSITE_URLCONF
        request.path_info = treffer["rest"]
        # reverse() hängt den Präfix an alle Links der Website. Danach zurücksetzen, sonst erbt die
        # nächste Anfrage im selben Thread den Präfix.
        vorher = get_script_prefix()
        set_script_prefix(f"{vorher.rstrip('/')}/vorschau/{slug}/")
        try:
            return self.get_response(request)
        finally:
            set_script_prefix(vorher)
