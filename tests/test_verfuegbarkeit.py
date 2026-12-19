from datetime import timedelta

from apps.buchungen.models import Buchung
from apps.buchungen.verfuegbarkeit import belegte_naechte, ist_frei, ueberschneidungen

from .helfer import buchung_anlegen, sperre_anlegen


def test_abreisetag_ist_wieder_frei(wohnung, heute):
    anreise = heute + timedelta(days=10)
    buchung_anlegen(wohnung, anreise, 4)
    belegt = belegte_naechte(wohnung, heute, heute + timedelta(days=60))
    assert belegt == {anreise + timedelta(days=i) for i in range(4)}
    # Wer am Abreisetag kommt, passt genau dahinter
    assert ist_frei(wohnung, anreise + timedelta(days=4), anreise + timedelta(days=8))
    assert not ist_frei(wohnung, anreise + timedelta(days=3), anreise + timedelta(days=6))


def test_offene_anfragen_blockieren_nicht(wohnung, heute):
    anreise = heute + timedelta(days=10)
    buchung_anlegen(wohnung, anreise, 4, status=Buchung.Status.ANGEFRAGT)
    buchung_anlegen(wohnung, anreise, 4, status=Buchung.Status.ABGESAGT)
    assert ist_frei(wohnung, anreise, anreise + timedelta(days=4))


def test_sperre_endet_vor_ihrem_bis_tag(wohnung, heute):
    von = heute + timedelta(days=20)
    sperre = sperre_anlegen(wohnung, von, 3, grund="Renovierung")
    assert sperre.letzter_tag == von + timedelta(days=2)
    assert not ist_frei(wohnung, von + timedelta(days=2), von + timedelta(days=5))
    assert ist_frei(wohnung, von + timedelta(days=3), von + timedelta(days=6))


def test_ueberschneidungen_lesbar_fuer_den_vermieter(wohnung, heute):
    von = heute + timedelta(days=20)
    buchung_anlegen(wohnung, von, 3, name="Familie Brenner")
    sperre_anlegen(wohnung, von + timedelta(days=3), 2)
    treffer = ueberschneidungen(wohnung, von, von + timedelta(days=7))
    assert len(treffer) == 2
    assert treffer[0].startswith("Buchung von Familie Brenner")
    assert treffer[1].startswith("Sperre (")
