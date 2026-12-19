from datetime import timedelta

import pytest
from django.core import mail

from apps.buchungen.models import Buchung

from .conftest import HOST
from .helfer import buchung_anlegen


def daten(anreise, naechte=4, **mehr):
    return {
        "anreise": anreise.isoformat(), "abreise": (anreise + timedelta(days=naechte)).isoformat(),
        "erwachsene": "2", "kinder": "0", "name": "Lisa Test", "email": "lisa@example.com", "webseite": "", **mehr,
    }


def test_eine_wohnung_ist_die_startseite(client, wohnung):
    antwort = client.get("/", HTTP_HOST=HOST)
    assert antwort.status_code == 200
    assert "Ferienwohnung Grünten" in antwort.content.decode()
    assert f'<link rel="canonical" href="http://{HOST}/">' in antwort.content.decode()
    weiter = client.get("/wohnung/gruenten/?anreise=2030-01-01", HTTP_HOST=HOST)
    assert weiter.status_code == 301
    assert weiter["Location"] == "/?anreise=2030-01-01"


def test_mehrere_wohnungen_bekommen_eine_uebersicht(client, wohnung, zweite_wohnung):
    antwort = client.get("/", HTTP_HOST=HOST)
    inhalt = antwort.content.decode()
    assert "Unsere Wohnungen" in inhalt
    assert "/wohnung/nagelfluh/" in inhalt
    assert client.get("/wohnung/nagelfluh/", HTTP_HOST=HOST).status_code == 200


def test_unbekannte_domain_bekommt_404(client, wohnung):
    assert client.get("/", HTTP_HOST="fremd.example").status_code == 404


def test_verfuegbarkeit_als_json(client, wohnung, heute):
    anreise = heute + timedelta(days=5)
    buchung_anlegen(wohnung, anreise, 2)
    buchung_anlegen(wohnung, anreise + timedelta(days=10), 2, status=Buchung.Status.ANGEFRAGT)
    antwort = client.get("/wohnung/gruenten/verfuegbarkeit.json", HTTP_HOST=HOST).json()
    assert antwort["belegt"] == [anreise.isoformat(), (anreise + timedelta(days=1)).isoformat()]
    assert antwort["min"] == 3


def test_preis_json_meldet_belegte_tage(client, wohnung, heute):
    anreise = heute + timedelta(days=5)
    buchung_anlegen(wohnung, anreise, 3)
    antwort = client.get(
        "/wohnung/gruenten/preis.json",
        {"anreise": anreise.isoformat(), "abreise": (anreise + timedelta(days=4)).isoformat()},
        HTTP_HOST=HOST,
    ).json()
    assert not antwort["ok"]
    assert "belegt" in antwort["fehler"][0]


def test_anfrage_wird_angelegt_und_beide_bekommen_post(client, wohnung, heute, django_capture_on_commit_callbacks):
    anreise = heute + timedelta(days=40)
    with django_capture_on_commit_callbacks(execute=True):
        antwort = client.post("/wohnung/gruenten/anfrage/", daten(anreise, nachricht="Wir freuen uns!"), HTTP_HOST=HOST)
    buchung = Buchung.objects.get()
    assert antwort.status_code == 302
    assert antwort["Location"] == f"/danke/{buchung.nummer}/"
    assert buchung.status == Buchung.Status.ANGEFRAGT
    assert buchung.gesamtpreis > 0
    assert sorted(m.to[0] for m in mail.outbox) == ["lisa@example.com", "vermieter@example.com"]
    an_vermieter = next(m for m in mail.outbox if m.to == ["vermieter@example.com"])
    assert an_vermieter.reply_to == ["lisa@example.com"]
    assert "Ferienwohnung Alpenblick" in an_vermieter.from_email
    danke = client.get(antwort["Location"], HTTP_HOST=HOST)
    assert buchung.nummer_lesbar in danke.content.decode()


def test_danke_seite_zeigt_fremden_keine_daten(client, wohnung, heute):
    buchung = buchung_anlegen(wohnung, heute + timedelta(days=40), 4, name="Geheim Gast")
    antwort = client.get(f"/danke/{buchung.nummer}/", HTTP_HOST=HOST)
    assert "Geheim Gast" not in antwort.content.decode()
    assert buchung.nummer_lesbar not in antwort.content.decode()


def test_autobuchung_bestaetigt_sofort(client, wohnung, mandant, heute):
    mandant.autobuchung = True
    mandant.save()
    seite = client.get("/", HTTP_HOST=HOST).content.decode()
    assert "Zahlungspflichtig buchen" in seite
    client.post("/wohnung/gruenten/anfrage/", daten(heute + timedelta(days=40)), HTTP_HOST=HOST)
    buchung = Buchung.objects.get()
    assert buchung.status == Buchung.Status.BESTAETIGT
    assert buchung.anzahlung > 0


def test_ohne_autobuchung_heisst_der_knopf_unverbindlich(client, wohnung):
    assert "Unverbindlich anfragen" in client.get("/", HTTP_HOST=HOST).content.decode()


def test_belegter_zeitraum_wird_abgelehnt(client, wohnung, heute):
    anreise = heute + timedelta(days=40)
    buchung_anlegen(wohnung, anreise, 5)
    antwort = client.post("/wohnung/gruenten/anfrage/", daten(anreise + timedelta(days=2)), HTTP_HOST=HOST)
    assert antwort.status_code == 400
    assert "nicht mehr frei" in antwort.content.decode()
    assert Buchung.objects.count() == 1


def test_honigtopf_faengt_bots(client, wohnung, heute, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        antwort = client.post("/wohnung/gruenten/anfrage/", daten(heute + timedelta(days=40), webseite="http://spam"), HTTP_HOST=HOST)
    assert antwort.status_code == 302
    assert not Buchung.objects.exists()
    assert not mail.outbox


@pytest.mark.parametrize("pfad", ["/impressum/", "/datenschutz/", "/stornobedingungen/", "/robots.txt", "/sitemap.xml"])
def test_weitere_seiten(client, wohnung, pfad):
    assert client.get(pfad, HTTP_HOST=HOST).status_code == 200


def test_strukturierte_daten_fuer_google(client, wohnung):
    inhalt = client.get("/", HTTP_HOST=HOST).content.decode()
    assert '"@type": "VacationRental"' in inhalt or '"@type":"VacationRental"' in inhalt
