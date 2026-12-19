"""E-Mails an Gäste und Vermieter. Bewusst als reiner Text: kommt zuverlässig an und liest sich überall."""

import logging
from datetime import timedelta
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.utils import timezone

from apps.preise.format import euro

from .models import Buchung

log = logging.getLogger(__name__)


def _laden(pk):
    return Buchung.objects.select_related("wohnung__mandant").get(pk=pk)


def _kontext(b, **mehr):
    mandant = b.wohnung.mandant
    frist = timezone.localdate() + timedelta(days=mandant.anzahlung_frist_tage)
    rest_bis = b.anreise - timedelta(days=mandant.restzahlung_tage_vor_anreise)
    alles_sofort = rest_bis <= frist
    return {
        "b": b,
        "wohnung": b.wohnung,
        "mandant": mandant,
        "posten": [{"text": p["text"], "betrag": euro(p["betrag"])} for p in b.preis_posten],
        "gesamtpreis": euro(b.gesamtpreis),
        "kurbeitrag": euro(b.kurbeitrag) if b.kurbeitrag else "",
        "zu_zahlen": euro(b.zu_zahlen),
        "anzahlung": euro(b.anzahlung),
        "restzahlung": euro(b.restzahlung),
        "anzahlung_bis": frist,
        "rest_bis": rest_bis,
        "alles_sofort": alles_sofort,
        "verwaltung_url": f"{settings.PLATTFORM_URL}/verwaltung/buchungen/{b.pk}/",
        "storno_url": mandant.website_url + "stornobedingungen/",
        **mehr,
    }


def _absender(mandant):
    """Absender mit dem Namen der Unterkunft, die Adresse bleibt die der Plattform (SPF und DKIM passen)."""
    _name, adresse = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return formataddr((mandant.name, adresse)) if adresse else settings.DEFAULT_FROM_EMAIL


def _senden(betreff, an, vorlage, kontext, antwort_an=None):
    text = render_to_string(f"mails/{vorlage}.txt", kontext)
    nachricht = EmailMessage(
        subject=betreff,
        body=text,
        from_email=_absender(kontext["mandant"]),
        to=[an],
        reply_to=[antwort_an] if antwort_an else None,
    )
    try:
        nachricht.send()
    except Exception:
        log.exception("E-Mail %s an %s konnte nicht gesendet werden", vorlage, an)


def nach_neuer_buchung(pk):
    b = _laden(pk)
    k = _kontext(b)
    mandant = b.wohnung.mandant
    if b.status == Buchung.Status.BESTAETIGT:
        _senden(f"Neue Buchung: {b.zeitraum_text}", mandant.email, "vermieter_neue_buchung", k, b.email)
        _senden(f"Ihre Buchung bei {mandant.name}", b.email, "gast_bestaetigt", k, mandant.email)
    else:
        _senden(f"Neue Anfrage: {b.zeitraum_text}", mandant.email, "vermieter_neue_anfrage", k, b.email)
        _senden(f"Ihre Anfrage bei {mandant.name}", b.email, "gast_anfrage", k, mandant.email)


def nach_bestaetigung(pk):
    b = _laden(pk)
    _senden(f"Ihre Buchung bei {b.wohnung.mandant.name} ist bestätigt", b.email, "gast_bestaetigt", _kontext(b),
            b.wohnung.mandant.email)


def nach_absage(pk, nachricht=""):
    b = _laden(pk)
    _senden(f"Ihre Anfrage bei {b.wohnung.mandant.name}", b.email, "gast_abgesagt", _kontext(b, nachricht=nachricht),
            b.wohnung.mandant.email)


def nach_storno(pk, nachricht=""):
    b = _laden(pk)
    _senden(f"Stornierung Ihrer Buchung bei {b.wohnung.mandant.name}", b.email, "gast_storniert",
            _kontext(b, nachricht=nachricht), b.wohnung.mandant.email)
