"""Übersetzt locale/*/LC_MESSAGES/django.po in django.mo, ohne gettext installieren zu müssen.

    python scripts/mo_bauen.py

Kann nur das, was diese Datei braucht: einfache msgid/msgstr-Paare ohne Pluralformen.
"""

import ast
import struct
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


def lesen(datei):
    paare, msgid, msgstr, feld = {}, None, None, None

    def ablegen():
        if msgid is not None and msgstr is not None:
            paare[msgid] = msgstr

    for zeile in datei.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        if zeile.startswith("msgid "):
            ablegen()
            msgid, msgstr, feld = ast.literal_eval(zeile[6:]), None, "id"
        elif zeile.startswith("msgstr "):
            msgstr, feld = ast.literal_eval(zeile[7:]), "str"
        elif zeile.startswith('"'):
            teil = ast.literal_eval(zeile)
            if feld == "id":
                msgid += teil
            else:
                msgstr += teil
        else:
            sys.exit(f"{datei}: Zeile nicht verstanden: {zeile}")
    ablegen()
    return paare


def schreiben(paare, ziel):
    """GNU-MO-Format: Kopf, zwei Tabellen mit Länge und Position, dann die Texte."""
    schluessel = sorted(paare)
    ids = [s.encode("utf-8") for s in schluessel]
    strs = [paare[s].encode("utf-8") for s in schluessel]
    anzahl = len(ids)
    kopf_groesse = 7 * 4
    tabelle_ids = kopf_groesse
    tabelle_strs = tabelle_ids + anzahl * 8
    daten_start = tabelle_strs + anzahl * 8
    daten = b""
    eintraege_ids, eintraege_strs = [], []
    for text in ids:
        eintraege_ids.append((len(text), daten_start + len(daten)))
        daten += text + b"\0"
    for text in strs:
        eintraege_strs.append((len(text), daten_start + len(daten)))
        daten += text + b"\0"
    ausgabe = struct.pack("<7I", 0x950412DE, 0, anzahl, tabelle_ids, tabelle_strs, 0, 0)
    for laenge, position in eintraege_ids + eintraege_strs:
        ausgabe += struct.pack("<2I", laenge, position)
    ziel.write_bytes(ausgabe + daten)


def main():
    for po in sorted(WURZEL.glob("locale/*/LC_MESSAGES/*.po")):
        paare = lesen(po)
        schreiben(paare, po.with_suffix(".mo"))
        print(f"{po.relative_to(WURZEL)}: {len(paare) - ('' in paare)} Texte")


if __name__ == "__main__":
    main()
