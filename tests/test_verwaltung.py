from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError

from apps.buchungen.models import Buchung, Sperre
from apps.mandanten.models import Mandant
from apps.verwaltung.forms import iban_pruefen
from apps.wohnungen.models import Wohnung

from .helfer import buchung_anlegen


def test_ohne_anmeldung_geht_es_zur_anmeldung(client, db):
    antwort = client.get("/verwaltung/")
    assert antwort.status_code == 302
    assert antwort["Location"].startswith("/konto/login/")


def test_registrieren_ist_geschlossen(client, db):
    antwort = client.post("/konto/signup/", {"email": "neu@example.com", "password1": "sehr-geheim-123", "password2": "sehr-geheim-123"})
    assert not get_user_model().objects.filter(email="neu@example.com").exists()
    assert antwort.status_code in (200, 302)


def test_startseite_zeigt_offene_anfragen(vermieter_client, wohnung, heute):
    buchung_anlegen(wohnung, heute + timedelta(days=30), 4, status=Buchung.Status.ANGEFRAGT, name="Markus Weber")
    inhalt = vermieter_client.get("/verwaltung/").content.decode()
    assert "Markus Weber" in inhalt
    assert "Zusagen" in inhalt


def test_anfrage_annehmen(vermieter_client, wohnung, heute, django_capture_on_commit_callbacks):
    b = buchung_anlegen(wohnung, heute + timedelta(days=30), 4, status=Buchung.Status.ANGEFRAGT)
    with django_capture_on_commit_callbacks(execute=True):
        antwort = vermieter_client.post(f"/verwaltung/buchungen/{b.pk}/", {"aktion": "annehmen"})
    assert antwort.status_code == 302
    b.refresh_from_db()
    assert b.status == Buchung.Status.BESTAETIGT
    assert b.anzahlung == 150  # 30 Prozent von 500 €
    assert mail.outbox[0].to == ["gast@example.com"]
    assert "DE89" in mail.outbox[0].body.replace(" ", "")


def test_annehmen_scheitert_bei_ueberschneidung(vermieter_client, wohnung, heute):
    anreise = heute + timedelta(days=30)
    buchung_anlegen(wohnung, anreise, 4, name="Schon gebucht")
    b = buchung_anlegen(wohnung, anreise + timedelta(days=2), 4, status=Buchung.Status.ANGEFRAGT)
    antwort = vermieter_client.post(f"/verwaltung/buchungen/{b.pk}/", {"aktion": "annehmen"}, follow=True)
    b.refresh_from_db()
    assert b.status == Buchung.Status.ANGEFRAGT
    assert "Schon gebucht" in antwort.content.decode()


def test_absagen_mit_nachricht(vermieter_client, wohnung, heute, django_capture_on_commit_callbacks):
    b = buchung_anlegen(wohnung, heute + timedelta(days=30), 4, status=Buchung.Status.ANGEFRAGT)
    with django_capture_on_commit_callbacks(execute=True):
        vermieter_client.post(f"/verwaltung/buchungen/{b.pk}/", {"aktion": "absagen", "nachricht": "Leider schon vergeben."})
    b.refresh_from_db()
    assert b.status == Buchung.Status.ABGESAGT
    assert "Leider schon vergeben." in mail.outbox[0].body


def test_fremde_buchungen_sind_tabu(vermieter_client, heute):
    anderer = Mandant.objects.create(name="Nachbar", slug="nachbar", email="nachbar@example.com")
    fremde_wohnung = Wohnung.objects.create(mandant=anderer, name="Fremd", slug="fremd")
    b = buchung_anlegen(fremde_wohnung, heute + timedelta(days=30), 4, status=Buchung.Status.ANGEFRAGT)
    assert vermieter_client.get(f"/verwaltung/buchungen/{b.pk}/").status_code == 404
    assert vermieter_client.post(f"/verwaltung/buchungen/{b.pk}/", {"aktion": "annehmen"}).status_code == 404
    b.refresh_from_db()
    assert b.status == Buchung.Status.ANGEFRAGT


def test_weiterleitung_bleibt_in_der_verwaltung(vermieter_client, wohnung, heute):
    b = buchung_anlegen(wohnung, heute + timedelta(days=30), 4)
    antwort = vermieter_client.post(f"/verwaltung/buchungen/{b.pk}/", {"aktion": "anzahlung", "erhalten": "1", "weiter": "https://boese.example/"})
    assert antwort["Location"] == f"/verwaltung/buchungen/{b.pk}/"
    b.refresh_from_db()
    assert b.anzahlung_erhalten


def test_tage_sperren_und_freigeben(vermieter_client, wohnung, heute):
    erster = heute + timedelta(days=10)
    antwort = vermieter_client.post("/verwaltung/kalender/", {
        "wohnung": wohnung.pk, "erster_tag": erster.isoformat(), "letzter_tag": (erster + timedelta(days=2)).isoformat(),
        "grund": "Familienbesuch",
    })
    assert antwort.status_code == 302
    sperre = Sperre.objects.get()
    assert (sperre.von, sperre.bis) == (erster, erster + timedelta(days=3))
    vermieter_client.post("/verwaltung/kalender/", {"wohnung": wohnung.pk, "aktion": "freigeben", "sperre": sperre.pk})
    assert not Sperre.objects.exists()


def test_layout_wechseln(vermieter_client, mandant):
    vermieter_client.post("/verwaltung/website/", {"formular": "layout", "nr": "47"})
    mandant.refresh_from_db()
    assert (mandant.aufbau, mandant.stimmung) == ("almbrief", "bergsee")


@pytest.mark.parametrize("seite", ["", "buchungen/", "kalender/", "website/", "einstellungen/"])
def test_alle_seiten_laden(vermieter_client, wohnung, seite):
    assert vermieter_client.get(f"/verwaltung/{seite}").status_code == 200


def test_zweiter_faktor_ist_pflicht_wenn_eingeschaltet(vermieter_client, settings, wohnung):
    settings.ZWEI_FAKTOR_PFLICHT = True
    antwort = vermieter_client.get("/verwaltung/")
    assert antwort.status_code == 302
    assert antwort["Location"] == "/konto/2fa/"


def test_iban_pruefung():
    assert iban_pruefen("de89 3704 0044 0532 0130 00") == "DE89370400440532013000"
    with pytest.raises(ValidationError):
        iban_pruefen("DE89370400440532013001")
    assert iban_pruefen("") == ""
