"""Liest die Kalender der Portale ein und macht daraus Sperren.

Der Kalender des Portals ist die Wahrheit: Bei jedem Abgleich werden seine Sperren neu angelegt.
Eigene Ereignisse (erkennbar an der UID) werden übersprungen, falls jemand unseren Link zurück einträgt.
"""

import ipaddress
import logging
import socket
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from icalendar import Calendar

from apps.buchungen.models import Sperre

from .export import uid_host
from .models import Fremdkalender

log = logging.getLogger(__name__)
MAX_BYTES = 2_000_000


class AbrufFehler(Exception):
    pass


def adresse_pruefen(url):
    teile = urlparse(url)
    if teile.scheme not in ("http", "https"):
        raise AbrufFehler("Der Link muss mit https:// beginnen.")
    if not teile.hostname:
        raise AbrufFehler("Der Link ist unvollständig.")
    try:
        infos = socket.getaddrinfo(teile.hostname, teile.port or (443 if teile.scheme == "https" else 80))
    except socket.gaierror as fehler:
        raise AbrufFehler("Der Server hinter dem Link ist nicht erreichbar.") from fehler
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise AbrufFehler("Dieser Link zeigt auf eine interne Adresse und ist nicht erlaubt.")


class _SichereWeiterleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        adresse_pruefen(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def kalender_laden(url, timeout=20):
    adresse_pruefen(url)
    oeffner = urllib.request.build_opener(_SichereWeiterleitung)
    anfrage = urllib.request.Request(url, headers={"User-Agent": f"{settings.PLATTFORM_NAME} Kalenderabgleich"})
    try:
        with oeffner.open(anfrage, timeout=timeout) as antwort:
            daten = antwort.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as fehler:
        raise AbrufFehler(f"Der Kalender konnte nicht geladen werden (Fehler {fehler.code}).") from fehler
    except (urllib.error.URLError, TimeoutError, OSError) as fehler:
        raise AbrufFehler("Der Kalender war nicht erreichbar. Wir versuchen es beim nächsten Abgleich erneut.") from fehler
    if len(daten) > MAX_BYTES:
        raise AbrufFehler("Der Kalender ist ungewöhnlich groß und wurde nicht übernommen.")
    return daten


def _als_datum(wert):
    if isinstance(wert, datetime):
        if timezone.is_aware(wert):
            return timezone.localtime(wert).date()
        return wert.date()
    if isinstance(wert, date):
        return wert
    raise ValueError("Unbekanntes Datumsformat")


def ereignisse_lesen(daten):
    try:
        kalender = Calendar.from_ical(daten)
    except ValueError as fehler:
        raise AbrufFehler("Der Link liefert keinen gültigen Kalender.") from fehler
    eigene = "@" + uid_host()
    ergebnis = []
    for ereignis in kalender.walk("VEVENT"):
        if str(ereignis.get("STATUS", "")).upper() == "CANCELLED":
            continue
        uid = str(ereignis.get("UID", ""))
        if uid.endswith(eigene):
            continue
        if ereignis.get("DTSTART") is None:
            continue
        start = _als_datum(ereignis.decoded("DTSTART"))
        ende = _als_datum(ereignis.decoded("DTEND")) if ereignis.get("DTEND") is not None else start
        if ende <= start:
            ende = start + timedelta(days=1)
        ergebnis.append((start, ende, uid or f"{start}-{ende}", str(ereignis.get("SUMMARY", ""))[:120]))
    return ergebnis


def abgleichen(fremdkalender, daten=None):
    """Gibt die Zahl der übernommenen Sperren zurück, bei einem Fehler -1."""
    try:
        if daten is None:
            daten = kalender_laden(fremdkalender.url)
        ereignisse = ereignisse_lesen(daten)
    except AbrufFehler as fehler:
        fremdkalender.letzter_fehler = str(fehler)
        fremdkalender.save(update_fields=["letzter_fehler"])
        return -1
    heute = timezone.localdate()
    with transaction.atomic():
        fremdkalender.sperren.all().delete()
        Sperre.objects.bulk_create(
            Sperre(
                wohnung=fremdkalender.wohnung,
                fremdkalender=fremdkalender,
                von=start,
                bis=ende,
                quelle=Sperre.Quelle.PORTAL,
                uid=uid[:255],
                grund=titel,
            )
            for start, ende, uid, titel in ereignisse
            if ende >= heute
        )
        fremdkalender.letzter_abgleich = timezone.now()
        fremdkalender.letzter_fehler = ""
        fremdkalender.save(update_fields=["letzter_abgleich", "letzter_fehler"])
    return fremdkalender.sperren.count()


def alle_abgleichen():
    ergebnis = {"ok": 0, "fehler": 0}
    for fk in Fremdkalender.objects.filter(aktiv=True, wohnung__aktiv=True, wohnung__mandant__aktiv=True):
        if abgleichen(fk) >= 0:
            ergebnis["ok"] += 1
        else:
            ergebnis["fehler"] += 1
            log.warning("Abgleich fehlgeschlagen: %s: %s", fk, fk.letzter_fehler)
    return ergebnis
