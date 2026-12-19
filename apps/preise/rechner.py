"""Preisrechner: Gesamtpreis inklusive Endreinigung (§ 3 PAngV), Kurbeitrag getrennt ausgewiesen."""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from .format import WOCHENTAGE_ADVERB, datum_kurz, euro, runden, zeitraum


def naechte(anreise, abreise):
    tag = anreise
    while tag < abreise:
        yield tag
        tag += timedelta(days=1)


def saison_fuer(tag, saisons):
    passende = [s for s in saisons if s.von <= tag <= s.bis]
    if not passende:
        return None
    return min(passende, key=lambda s: (s.dauer, -(s.pk or 0)))


def regeln_fuer_anreise(wohnung, anreise, saisons):
    saison = saison_fuer(anreise, saisons)
    mindest = saison.mindestnaechte if saison and saison.mindestnaechte else wohnung.mindestnaechte
    tage = saison.anreisetage_liste if saison else []
    return mindest, tage


@dataclass
class Angebot:
    naechte: int = 0
    posten: list = field(default_factory=list)
    gesamtpreis: Decimal = Decimal("0")
    kurbeitrag: Decimal = Decimal("0")
    kurbeitrag_text: str = ""
    fehler: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.fehler

    @property
    def zu_zahlen(self):
        return self.gesamtpreis + self.kurbeitrag

    def als_dict(self):
        return {
            "ok": self.ok,
            "naechte": self.naechte,
            "posten": [{"text": p["text"], "betrag": euro(p["betrag"])} for p in self.posten],
            "gesamtpreis": euro(self.gesamtpreis),
            "kurbeitrag": euro(self.kurbeitrag) if self.kurbeitrag else "",
            "kurbeitrag_text": self.kurbeitrag_text,
            "zu_zahlen": euro(self.zu_zahlen),
            "fehler": self.fehler,
        }


def angebot_berechnen(wohnung, anreise, abreise, erwachsene=2, kinder=0, haustier=False, heute=None):
    heute = heute or timezone.localdate()
    angebot = Angebot()
    if not anreise or not abreise:
        angebot.fehler.append("Bitte wählen Sie An- und Abreise.")
        return angebot
    if abreise <= anreise:
        angebot.fehler.append("Die Abreise muss nach der Anreise liegen.")
        return angebot
    if anreise < heute:
        angebot.fehler.append("Die Anreise liegt in der Vergangenheit.")
    if anreise > heute + timedelta(days=settings.BUCHUNGSHORIZONT_TAGE):
        angebot.fehler.append("So weit im Voraus ist noch keine Buchung möglich.")
    if erwachsene < 1:
        angebot.fehler.append("Bitte geben Sie mindestens eine erwachsene Person an.")
    if erwachsene + kinder > wohnung.max_gaeste:
        angebot.fehler.append(f"Die Wohnung ist für höchstens {wohnung.max_gaeste} Gäste.")
    if haustier and not wohnung.haustiere_erlaubt:
        angebot.fehler.append("Haustiere sind in dieser Wohnung leider nicht erlaubt.")

    saisons = list(wohnung.saisons.all())
    mindest, anreisetage = regeln_fuer_anreise(wohnung, anreise, saisons)
    angebot.naechte = (abreise - anreise).days
    if angebot.naechte < mindest:
        angebot.fehler.append(f"In dieser Zeit bleiben Gäste mindestens {mindest} Nächte.")
    if anreisetage and anreise.weekday() not in anreisetage:
        tage = " oder ".join(WOCHENTAGE_ADVERB[t] for t in anreisetage)
        angebot.fehler.append(f"In dieser Zeit ist die Anreise nur {tage} möglich.")

    weitere = max(0, erwachsene + kinder - wohnung.personen_inklusive)
    gruppen = {}
    for nacht in naechte(anreise, abreise):
        saison = saison_fuer(nacht, saisons)
        preis = (saison.preis_pro_nacht if saison else wohnung.grundpreis) + weitere * wohnung.preis_weitere_person
        gruppen[preis] = gruppen.get(preis, 0) + 1
    for preis, anzahl in gruppen.items():
        wort = "Nacht" if anzahl == 1 else "Nächte"
        angebot.posten.append({"text": f"{anzahl} {wort} × {euro(preis)}", "betrag": runden(preis * anzahl)})
    if wohnung.endreinigung:
        angebot.posten.append({"text": "Endreinigung", "betrag": runden(wohnung.endreinigung)})
    if haustier and wohnung.haustier_gebuehr:
        angebot.posten.append({"text": "Haustier", "betrag": runden(wohnung.haustier_gebuehr)})
    angebot.gesamtpreis = runden(sum((p["betrag"] for p in angebot.posten), Decimal("0")))

    if wohnung.kurbeitrag_pro_nacht and erwachsene:
        angebot.kurbeitrag = runden(erwachsene * angebot.naechte * wohnung.kurbeitrag_pro_nacht)
        gemeinde = f" an die Gemeinde {wohnung.kurbeitrag_gemeinde}" if wohnung.kurbeitrag_gemeinde else ""
        angebot.kurbeitrag_text = (
            f"Kurbeitrag {euro(wohnung.kurbeitrag_pro_nacht)} je Erwachsenem und Nacht{gemeinde}"
        )
    return angebot


def preisliste(wohnung, heute=None):
    """Zeilen für die Preistabelle auf der Website.

    Nur Saisons, die noch kommen und im Buchungszeitraum liegen. Wiederholt sich eine Saison jedes Jahr
    mit gleichem Datum, Preis und gleichen Regeln, steht sie nur einmal da, ohne Jahreszahl.
    """
    heute = heute or timezone.localdate()
    grenze = heute + timedelta(days=settings.BUCHUNGSHORIZONT_TAGE)
    gruppen = {}
    for s in sorted(wohnung.saisons.all(), key=lambda s: s.von):
        if s.bis < heute or s.von > grenze:
            continue
        schluessel = (s.name, s.von.month, s.von.day, s.bis.month, s.bis.day, s.preis_pro_nacht,
                      s.mindestnaechte, tuple(s.anreisetage_liste))
        gruppen.setdefault(schluessel, []).append(s)
    zeilen = []
    for gruppe in gruppen.values():
        s = gruppe[0]
        jahr_noetig = len(gruppe) == 1 and s.von > heute + timedelta(days=365)
        zeilen.append({
            "name": s.name,
            "zeitraum": zeitraum(s.von, s.bis) if jahr_noetig else f"{datum_kurz(s.von)} bis {datum_kurz(s.bis)}",
            "preis": s.preis_pro_nacht,
            "mindestnaechte": s.mindestnaechte or wohnung.mindestnaechte,
            "anreisetage": s.anreisetage_text,
        })
    return zeilen
