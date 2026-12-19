"""Belegung als iCal-Datei. Enthält keine Gastdaten, nur 'Belegt' oder 'Gesperrt'."""

from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.utils import timezone
from icalendar import Calendar, Event

from apps.buchungen.models import Buchung


def uid_host():
    return urlparse(settings.PLATTFORM_URL).hostname or "localhost"


def ical_fuer_wohnung(wohnung, ohne_fremdkalender=None):
    cal = Calendar()
    cal.add("prodid", f"-//{settings.PLATTFORM_NAME}//Belegung//DE")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("x-wr-calname", f"{wohnung.name}: Belegung")
    jetzt = timezone.now()
    ab = timezone.localdate() - timedelta(days=30)
    host = uid_host()

    for b in wohnung.buchungen.filter(status=Buchung.Status.BESTAETIGT, abreise__gte=ab):
        ereignis = Event()
        ereignis.add("uid", f"buchung-{b.pk}@{host}")
        ereignis.add("dtstamp", jetzt)
        ereignis.add("dtstart", b.anreise)
        ereignis.add("dtend", b.abreise)
        ereignis.add("summary", f"Belegt ({b.nummer_lesbar})")
        cal.add_component(ereignis)

    sperren = wohnung.sperren.filter(bis__gte=ab).select_related("fremdkalender")
    if ohne_fremdkalender:
        sperren = sperren.exclude(fremdkalender_id=ohne_fremdkalender)
    for s in sperren:
        ereignis = Event()
        ereignis.add("uid", f"sperre-{s.pk}@{host}")
        ereignis.add("dtstamp", jetzt)
        ereignis.add("dtstart", s.von)
        ereignis.add("dtend", s.bis)
        ereignis.add("summary", f"Belegt ({s.fremdkalender.name})" if s.fremdkalender else "Gesperrt")
        cal.add_component(ereignis)
    return cal.to_ical()
