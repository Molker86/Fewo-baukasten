from datetime import date, timedelta

import pytest
from icalendar import Calendar

from apps.buchungen.models import Buchung, Sperre
from apps.kalender.abgleich import AbrufFehler, abgleichen, adresse_pruefen, ereignisse_lesen
from apps.kalender.models import Fremdkalender

from .helfer import buchung_anlegen, sperre_anlegen

PORTAL_ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Airbnb Inc//Hosting Calendar//EN
BEGIN:VEVENT
DTSTART;VALUE=DATE:{start}
DTEND;VALUE=DATE:{ende}
UID:1418fb94e984-abc@airbnb.com
SUMMARY:Reserved
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:{start2}
DTEND;VALUE=DATE:{ende2}
UID:abgesagt@airbnb.com
STATUS:CANCELLED
SUMMARY:Reserved
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:{start2}
DTEND;VALUE=DATE:{ende2}
UID:buchung-1@testserver
SUMMARY:Unser eigener Termin, zurück importiert
END:VEVENT
END:VCALENDAR
"""


def ics(start, naechte=3):
    f = "%Y%m%d"
    return PORTAL_ICS.format(
        start=start.strftime(f), ende=(start + timedelta(days=naechte)).strftime(f),
        start2=(start + timedelta(days=20)).strftime(f), ende2=(start + timedelta(days=22)).strftime(f),
    ).encode()


def termine(inhalt):
    return [(e.decoded("DTSTART"), e.decoded("DTEND"), str(e.get("SUMMARY"))) for e in Calendar.from_ical(inhalt).walk("VEVENT")]


def test_export_zeigt_buchungen_und_sperren_ohne_namen(client, wohnung, heute):
    b = buchung_anlegen(wohnung, heute + timedelta(days=5), 3, name="Familie Brenner")
    buchung_anlegen(wohnung, heute + timedelta(days=15), 3, status=Buchung.Status.ANGEFRAGT)
    sperre_anlegen(wohnung, heute + timedelta(days=30), 2)
    antwort = client.get(f"/kalender/{wohnung.ical_token}.ics")
    assert antwort["Content-Type"].startswith("text/calendar")
    eintraege = termine(antwort.content)
    assert (b.anreise, b.abreise, f"Belegt ({b.nummer_lesbar})") in eintraege
    assert len(eintraege) == 2
    assert "Brenner" not in antwort.content.decode()


def test_export_ohne_den_eigenen_portal_kalender(client, wohnung, heute):
    airbnb = Fremdkalender.objects.create(wohnung=wohnung, name="Airbnb", url="https://www.airbnb.de/calendar/ical/1.ics")
    sperre_anlegen(wohnung, heute + timedelta(days=5), 3, fremdkalender=airbnb, quelle=Sperre.Quelle.PORTAL)
    assert len(termine(client.get(f"/kalender/{wohnung.ical_token}.ics").content)) == 1
    assert termine(client.get(f"/kalender/{wohnung.ical_token}.ics?ohne={airbnb.pk}").content) == []


def test_falscher_kalender_link(client, wohnung):
    assert client.get("/kalender/falsch.ics").status_code == 404


def test_import_liest_nur_echte_portal_termine(wohnung):
    start = date(2031, 3, 2)
    ereignisse = ereignisse_lesen(ics(start))
    assert ereignisse == [(start, start + timedelta(days=3), "1418fb94e984-abc@airbnb.com", "Reserved")]


def test_abgleich_ersetzt_die_alten_sperren(wohnung, heute):
    airbnb = Fremdkalender.objects.create(wohnung=wohnung, name="Airbnb", url="https://www.airbnb.de/calendar/ical/1.ics")
    sperre_anlegen(wohnung, heute + timedelta(days=50), 3, fremdkalender=airbnb, quelle=Sperre.Quelle.PORTAL)
    start = heute + timedelta(days=10)
    assert abgleichen(airbnb, daten=ics(start)) == 1
    sperre = airbnb.sperren.get()
    assert (sperre.von, sperre.bis) == (start, start + timedelta(days=3))
    airbnb.refresh_from_db()
    assert airbnb.letzter_fehler == "" and airbnb.letzter_abgleich


def test_kaputter_kalender_wird_gemeldet(wohnung):
    airbnb = Fremdkalender.objects.create(wohnung=wohnung, name="Airbnb", url="https://www.airbnb.de/calendar/ical/1.ics")
    assert abgleichen(airbnb, daten=b"<html>Kein Kalender</html>") == -1
    airbnb.refresh_from_db()
    assert airbnb.letzter_fehler


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/a.ics", "http://127.0.0.1/a.ics", "http://10.1.2.3/a.ics", "http://localhost:8000/a.ics", "http://[::1]/a.ics"])
def test_interne_adressen_sind_verboten(url):
    with pytest.raises(AbrufFehler):
        adresse_pruefen(url)


def test_cron_braucht_das_token(client, settings, db):
    settings.CRON_TOKEN = "richtig"
    assert client.post("/plattform/cron/kalender/").status_code == 403
    assert client.post("/plattform/cron/kalender/", HTTP_X_CRON_TOKEN="falsch").status_code == 403
    antwort = client.post("/plattform/cron/kalender/", HTTP_X_CRON_TOKEN="richtig")
    assert antwort.status_code == 200
    assert antwort.json() == {"ok": 0, "fehler": 0}
