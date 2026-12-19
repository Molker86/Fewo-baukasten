"""Was mit Buchungen passiert: anlegen, annehmen, absagen, stornieren, Zahlungen abhaken."""

from functools import partial

from django.db import transaction

from apps.preise.rechner import angebot_berechnen
from apps.wohnungen.models import Wohnung

from . import mails
from .models import Buchung
from .verfuegbarkeit import ist_frei, ueberschneidungen


class BuchungsFehler(Exception):
    def __init__(self, meldungen):
        self.meldungen = [meldungen] if isinstance(meldungen, str) else list(meldungen)
        super().__init__(" ".join(self.meldungen))


def _wer(benutzer):
    if benutzer is None:
        return "System"
    return benutzer.get_full_name() or benutzer.email or str(benutzer)


def anfrage_anlegen(wohnung, *, anreise, abreise, erwachsene, kinder=0, haustier=False, name, email,
                    telefon="", nachricht=""):
    with transaction.atomic():
        # Sperrt die Wohnung für die Dauer der Prüfung, damit zwei Gäste nicht gleichzeitig buchen.
        Wohnung.objects.select_for_update().filter(pk=wohnung.pk).exists()
        angebot = angebot_berechnen(wohnung, anreise, abreise, erwachsene, kinder, haustier)
        if not angebot.ok:
            raise BuchungsFehler(angebot.fehler)
        if not ist_frei(wohnung, anreise, abreise):
            raise BuchungsFehler("Dieser Zeitraum ist leider nicht mehr frei. Bitte wählen Sie andere Tage.")
        sofort = wohnung.mandant.autobuchung
        buchung = Buchung(
            wohnung=wohnung,
            status=Buchung.Status.BESTAETIGT if sofort else Buchung.Status.ANGEFRAGT,
            anreise=anreise,
            abreise=abreise,
            erwachsene=erwachsene,
            kinder=kinder,
            haustier=haustier,
            name=name,
            email=email,
            telefon=telefon,
            nachricht=nachricht,
            gesamtpreis=angebot.gesamtpreis,
            kurbeitrag=angebot.kurbeitrag,
            preis_posten=[{"text": p["text"], "betrag": str(p["betrag"])} for p in angebot.posten],
        )
        if sofort:
            buchung.anzahlung = buchung.anzahlung_berechnen()
            buchung.eintragen("Über die Website gebucht und automatisch bestätigt (Autobuchung)")
        else:
            buchung.eintragen("Anfrage über die Website")
        buchung.save()
    transaction.on_commit(partial(mails.nach_neuer_buchung, buchung.pk))
    return buchung


def annehmen(buchung, benutzer=None):
    with transaction.atomic():
        b = Buchung.objects.select_for_update().select_related("wohnung__mandant").get(pk=buchung.pk)
        if b.status != Buchung.Status.ANGEFRAGT:
            raise BuchungsFehler("Diese Anfrage wurde schon bearbeitet.")
        konflikte = ueberschneidungen(b.wohnung, b.anreise, b.abreise, ausser_buchung=b.pk)
        if konflikte:
            raise BuchungsFehler("Der Zeitraum überschneidet sich mit: " + "; ".join(konflikte) + ".")
        b.status = Buchung.Status.BESTAETIGT
        b.anzahlung = b.anzahlung_berechnen()
        b.eintragen(f"Angenommen von {_wer(benutzer)}")
        b.save()
    transaction.on_commit(partial(mails.nach_bestaetigung, b.pk))
    return b


def absagen(buchung, benutzer=None, nachricht=""):
    with transaction.atomic():
        b = Buchung.objects.select_for_update().get(pk=buchung.pk)
        if b.status != Buchung.Status.ANGEFRAGT:
            raise BuchungsFehler("Diese Anfrage wurde schon bearbeitet.")
        b.status = Buchung.Status.ABGESAGT
        b.eintragen(f"Abgesagt von {_wer(benutzer)}")
        b.save()
    transaction.on_commit(partial(mails.nach_absage, b.pk, nachricht))
    return b


def stornieren(buchung, benutzer=None, nachricht=""):
    with transaction.atomic():
        b = Buchung.objects.select_for_update().get(pk=buchung.pk)
        if b.status != Buchung.Status.BESTAETIGT:
            raise BuchungsFehler("Nur bestätigte Buchungen lassen sich stornieren.")
        b.status = Buchung.Status.STORNIERT
        b.eintragen(f"Storniert von {_wer(benutzer)}")
        b.save()
    transaction.on_commit(partial(mails.nach_storno, b.pk, nachricht))
    return b


def zahlung_setzen(buchung, art, erhalten, benutzer=None):
    feld = {"anzahlung": "anzahlung_erhalten", "rest": "restzahlung_erhalten"}[art]
    setattr(buchung, feld, erhalten)
    text = "Anzahlung" if art == "anzahlung" else "Restzahlung"
    buchung.eintragen(f"{text} {'erhalten' if erhalten else 'als offen markiert'} ({_wer(benutzer)})")
    buchung.save(update_fields=[feld, "verlauf", "geaendert"])
    return buchung
