from datetime import date, timedelta
from decimal import Decimal

from apps.preise.format import euro, zeitraum
from apps.preise.models import Saison
from apps.preise.rechner import angebot_berechnen, preisliste

from .helfer import naechster_wochentag


def test_euro_mit_tausenderpunkt_und_geschuetztem_leerzeichen():
    assert euro(Decimal("95")) == "95\u00a0€"
    assert euro(Decimal("1234.5")) == "1.234,50\u00a0€"
    assert euro(None) == ""


def test_zeitraum_lesbar():
    assert zeitraum(date(2027, 7, 12), date(2027, 7, 19)) == "12. bis 19. Juli 2027"
    assert zeitraum(date(2027, 6, 28), date(2027, 7, 5)) == "28. Juni bis 5. Juli 2027"
    assert zeitraum(date(2026, 12, 28), date(2027, 1, 4)) == "28. Dezember 2026 bis 4. Januar 2027"


def test_gesamtpreis_enthaelt_endreinigung_kurbeitrag_getrennt(wohnung, heute):
    anreise = heute + timedelta(days=30)
    angebot = angebot_berechnen(wohnung, anreise, anreise + timedelta(days=4), erwachsene=2, kinder=1)
    assert angebot.ok, angebot.fehler
    # 4 Nächte × (90 € + 15 € für die dritte Person) + 60 € Endreinigung
    assert angebot.gesamtpreis == Decimal("480.00")
    # Kurbeitrag nur für Erwachsene: 2 × 4 × 2,50 €
    assert angebot.kurbeitrag == Decimal("20.00")
    assert angebot.zu_zahlen == Decimal("500.00")
    assert [p["text"] for p in angebot.posten] == ["4 Nächte × 105\u00a0€", "Endreinigung"]


def test_naechte_ueber_saisongrenze_werden_getrennt_berechnet(wohnung, saison):
    anreise = saison.von - timedelta(days=2)
    angebot = angebot_berechnen(wohnung, anreise, anreise + timedelta(days=5), heute=anreise - timedelta(days=60))
    texte = [p["text"] for p in angebot.posten]
    assert "2 Nächte × 90\u00a0€" in texte
    assert "3 Nächte × 130\u00a0€" in texte


def test_regeln_der_saison(wohnung, saison):
    heute = saison.von - timedelta(days=90)
    freitag = naechster_wochentag(saison.von, 4)
    angebot = angebot_berechnen(wohnung, freitag, freitag + timedelta(days=3), heute=heute)
    assert any("mindestens 7 Nächte" in f for f in angebot.fehler)
    assert any("nur samstags" in f for f in angebot.fehler)

    samstag = naechster_wochentag(saison.von, 5)
    angebot = angebot_berechnen(wohnung, samstag, samstag + timedelta(days=7), heute=heute)
    assert angebot.ok, angebot.fehler


def test_fehler_bei_unsinnigen_angaben(wohnung, heute):
    assert not angebot_berechnen(wohnung, heute - timedelta(days=3), heute + timedelta(days=3)).ok
    assert not angebot_berechnen(wohnung, heute + timedelta(days=9), heute + timedelta(days=5)).ok
    zu_viele = angebot_berechnen(wohnung, heute + timedelta(days=9), heute + timedelta(days=13), erwachsene=4, kinder=2)
    assert any("höchstens 4 Gäste" in f for f in zu_viele.fehler)
    hund = angebot_berechnen(wohnung, heute + timedelta(days=9), heute + timedelta(days=13), haustier=True)
    assert any("Haustiere" in f for f in hund.fehler)


def test_preisliste_zeigt_jaehrliche_saison_nur_einmal(wohnung, heute):
    for jahr in (heute.year, heute.year + 1, heute.year + 2):
        Saison.objects.create(wohnung=wohnung, name="Winter", von=date(jahr, 1, 7), bis=date(jahr, 3, 31),
                              preis_pro_nacht=Decimal("100"))
    Saison.objects.create(wohnung=wohnung, name="Vorbei", von=heute - timedelta(days=40), bis=heute - timedelta(days=10),
                          preis_pro_nacht=Decimal("80"))
    zeilen = preisliste(wohnung, heute=heute)
    namen = [z["name"] for z in zeilen]
    assert namen.count("Winter") == 1
    assert "Vorbei" not in namen
    assert zeilen[0]["zeitraum"] == "7. Januar bis 31. März"
