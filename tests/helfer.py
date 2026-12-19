"""Kleine Helfer für die Tests."""

from datetime import timedelta
from decimal import Decimal

from apps.buchungen.models import Buchung, Sperre


def buchung_anlegen(wohnung, anreise, naechte, status=Buchung.Status.BESTAETIGT, name="Gast", **mehr):
    return Buchung.objects.create(
        wohnung=wohnung, anreise=anreise, abreise=anreise + timedelta(days=naechte), status=status, name=name,
        email="gast@example.com", gesamtpreis=Decimal("500"), **mehr,
    )


def sperre_anlegen(wohnung, von, naechte, **mehr):
    return Sperre.objects.create(wohnung=wohnung, von=von, bis=von + timedelta(days=naechte), **mehr)


def naechster_wochentag(ab, wochentag):
    """Nächster Tag mit diesem Wochentag (0 = Montag) ab dem Tag nach ab."""
    tag = ab + timedelta(days=1)
    while tag.weekday() != wochentag:
        tag += timedelta(days=1)
    return tag
