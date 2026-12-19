from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from apps.wohnungen.models import Wohnung

from .export import ical_fuer_wohnung


def export(request, token):
    wohnung = get_object_or_404(Wohnung, ical_token=token, mandant__aktiv=True)
    ohne = request.GET.get("ohne", "")
    inhalt = ical_fuer_wohnung(wohnung, ohne_fremdkalender=int(ohne) if ohne.isdigit() else None)
    antwort = HttpResponse(inhalt, content_type="text/calendar; charset=utf-8")
    antwort["Content-Disposition"] = f'inline; filename="{wohnung.slug}.ics"'
    antwort["Cache-Control"] = "no-cache"
    return antwort
