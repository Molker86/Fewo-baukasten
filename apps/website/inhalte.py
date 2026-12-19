"""Inhalte, die sich aus den Angaben des Vermieters ergeben: häufige Fragen und Daten für Google."""

import json

from apps.preise.format import euro


def _uhr(zeit):
    return f"{zeit.hour} Uhr" if not zeit.minute else f"{zeit.hour}:{zeit.minute:02d} Uhr"


def fragen_fuer(wohnung):
    mandant = wohnung.mandant
    fragen = [
        ("Wann kann ich anreisen?", f"Anreise ab {_uhr(wohnung.anreise_ab)}, Abreise bis {_uhr(wohnung.abreise_bis)}."),
    ]
    if wohnung.haustiere_erlaubt:
        gebuehr = f" Für den Aufenthalt berechnen wir {euro(wohnung.haustier_gebuehr)}." if wohnung.haustier_gebuehr else ""
        fragen.append(("Darf mein Hund mit?", "Ja, Hunde sind willkommen." + gebuehr))
    else:
        fragen.append(("Darf mein Hund mit?", "In dieser Wohnung leider nicht."))
    if wohnung.kurbeitrag_pro_nacht:
        gemeinde = f" Er geht an die Gemeinde {wohnung.kurbeitrag_gemeinde}." if wohnung.kurbeitrag_gemeinde else ""
        fragen.append((
            "Was ist der Kurbeitrag?",
            f"Pro Erwachsenem und Nacht fallen {euro(wohnung.kurbeitrag_pro_nacht)} an.{gemeinde} "
            "Im Preisrechner sehen Sie ihn als eigenen Posten.",
        ))
    if mandant.autobuchung:
        zahlung = "Sie buchen direkt verbindlich und bekommen sofort eine Bestätigung mit den Zahlungsdaten."
    else:
        zahlung = "Sie senden eine unverbindliche Anfrage. Nach der Zusage bekommen Sie die Zahlungsdaten per E-Mail."
    fragen.append((
        "Wie läuft die Buchung?",
        f"{zahlung} Die Anzahlung beträgt {mandant.anzahlung_prozent} Prozent, der Rest ist "
        f"{mandant.restzahlung_tage_vor_anreise} Tage vor der Anreise fällig.",
    ))
    if wohnung.hausregeln:
        fragen.append(("Gibt es Hausregeln?", wohnung.hausregeln))
    return fragen


def strukturierte_daten(mandant, wohnung, url, bilder):
    daten = {
        "@context": "https://schema.org",
        "@type": "VacationRental",
        "name": wohnung.name,
        "description": wohnung.kurztext or wohnung.beschreibung[:300],
        "url": url,
        "image": bilder[:5],
        "address": {"@type": "PostalAddress", "addressLocality": wohnung.ort, "addressCountry": "DE"},
        "containsPlace": {
            "@type": "Accommodation",
            "occupancy": {"@type": "QuantitativeValue", "maxValue": wohnung.max_gaeste},
            "numberOfBedrooms": wohnung.schlafzimmer,
            "amenityFeature": [
                {"@type": "LocationFeatureSpecification", "name": name, "value": True}
                for name in wohnung.ausstattung_liste
            ],
        },
    }
    if wohnung.flaeche_m2:
        daten["containsPlace"]["floorSize"] = {"@type": "QuantitativeValue", "value": wohnung.flaeche_m2,
                                               "unitCode": "MTK"}
    return json.dumps(daten, ensure_ascii=False).replace("<", "\\u003c")
