"""Legt eine vollständige Demo-Unterkunft an: zwei Wohnungen, Saisons, Fotos, Buchungen, Sperren.

    python manage.py demo_daten                 # legt die Demo an, wenn es sie noch nicht gibt
    python manage.py demo_daten --neu           # löscht die Demo und legt sie frisch an
    python manage.py demo_daten --admin du@example.com   # zusätzlich ein Admin-Konto für dich

Die Daten hängen am heutigen Tag: Es gibt immer einen Gast, der gerade da ist, eine Buchung in
den nächsten Wochen und zwei offene Anfragen.
"""

import secrets
from datetime import date, timedelta
from decimal import Decimal

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.buchungen.models import Buchung, Sperre
from apps.kalender.models import Fremdkalender
from apps.mandanten.models import Domain, Mandant, Mitgliedschaft
from apps.plattform import demo_bilder
from apps.preise.models import Saison
from apps.preise.rechner import angebot_berechnen
from apps.wohnungen.models import Foto, Wohnung

VERMIETER_EMAIL = "vermieter@example.com"
VERMIETER_PASSWORT = "alpenblick-demo"

WILLKOMMEN = (
    "Grüß Gott im Alpenblick! Unser Haus steht am Ortsrand von Bühl, fünf Minuten zu Fuß vom Alpsee. "
    "Vom Balkon sehen Sie den Grünten und die Nagelfluhkette. Im Sommer beginnen die Wanderwege am "
    "Gartenzaun, im Winter liegt die Loipe gleich hinter dem Haus."
)

IMPRESSUM = """Dies ist eine Demo-Seite. Hier stehen später die Angaben des Vermieters:

Name und Anschrift
Telefon und E-Mail
gegebenenfalls Umsatzsteuer-Identifikationsnummer"""

DATENSCHUTZ = """Dies ist eine Demo-Seite. Hier steht später die Datenschutzerklärung des Vermieters.

Diese Website setzt keine Cookies zur Analyse und bindet keine Inhalte fremder Anbieter ein. Schriften und Bilder liegen auf dem eigenen Server. Wenn Sie eine Anfrage senden, speichern wir Ihre Angaben, um die Anfrage zu beantworten und die Buchung abzuwickeln."""

STORNO = """Bis 45 Tage vor Anreise: kostenlos, die Anzahlung kommt zurück.
Bis 14 Tage vor Anreise: 50 Prozent des Gesamtpreises.
Danach: 80 Prozent des Gesamtpreises.

Wir empfehlen eine Reiserücktrittsversicherung. Finden wir neue Gäste für Ihren Zeitraum, zahlen Sie nur eine Bearbeitungsgebühr von 30 Euro."""

WOHNUNGEN = [
    {
        "name": "Ferienwohnung Grünten",
        "slug": "gruenten",
        "kurztext": "65 m² mit Balkon und Bergblick, für 2 bis 4 Gäste",
        "beschreibung": (
            "Die Wohnung liegt im ersten Stock und ist ganz in hellem Holz eingerichtet. Im Wohnzimmer "
            "stehen ein großes Sofa und ein Kaminofen, vom Balkon schauen Sie direkt auf den Grünten.\n\n"
            "Das Schlafzimmer hat ein Doppelbett mit 1,80 Meter Breite, im zweiten Zimmer stehen zwei "
            "Einzelbetten. Die Küche hat Spülmaschine, Backofen, Kaffeemaschine und alles, was Sie zum "
            "Kochen brauchen."
        ),
        "max_gaeste": 4, "schlafzimmer": 2, "flaeche_m2": 65, "haustiere_erlaubt": False,
        "ausstattung": ["bergblick", "balkon", "kamin", "wlan", "kueche", "spuelmaschine", "bettwaesche", "parkplatz", "skiraum", "nichtraucher"],
        "hausregeln": "Bitte nicht rauchen, auch nicht auf dem Balkon. Ruhe ab 22 Uhr.",
        "grundpreis": Decimal("95"), "personen_inklusive": 2, "preis_weitere_person": Decimal("15"),
        "mindestnaechte": 3, "endreinigung": Decimal("60"),
        "fotos": [
            ("sommer", 1, "Blick vom Balkon auf die Allgäuer Berge"),
            ("fenster", 2, "Wohnzimmer mit Geranien am Fenster"),
            ("morgen", 3, "Morgens am Alpsee, fünf Minuten zu Fuß"),
            ("winter", 4, "Das Haus im Winter"),
            ("abendrot", 5, "Abendrot über der Nagelfluhkette"),
        ],
    },
    {
        "name": "Ferienwohnung Nagelfluh",
        "slug": "nagelfluh",
        "kurztext": "88 m² mit Garten, für bis zu 6 Gäste, Hunde willkommen",
        "beschreibung": (
            "Die große Wohnung im Erdgeschoss hat einen eigenen Garten mit Liegewiese und Sitzplatz. "
            "Drei Schlafzimmer, zwei Bäder und eine Wohnküche mit langem Esstisch: genug Platz für "
            "Familien oder zwei befreundete Paare.\n\n"
            "Hunde sind willkommen. Für Kinder gibt es Kinderbett, Hochstuhl und eine Kiste mit Spielen."
        ),
        "max_gaeste": 6, "schlafzimmer": 3, "flaeche_m2": 88, "haustiere_erlaubt": True,
        "ausstattung": ["bergblick", "garten", "wlan", "kueche", "spuelmaschine", "waschmaschine", "bettwaesche", "parkplatz", "ladestation", "radraum", "kinderbett", "haustiere"],
        "hausregeln": "Hunde bitte nicht aufs Sofa und nicht in die Betten. Ruhe ab 22 Uhr.",
        "grundpreis": Decimal("125"), "personen_inklusive": 4, "preis_weitere_person": Decimal("15"),
        "mindestnaechte": 3, "endreinigung": Decimal("80"), "haustier_gebuehr": Decimal("40"),
        "fotos": [
            ("herbst", 1, "Herbst auf der Wiese hinter dem Haus"),
            ("sommer", 6, "Garten mit Blick in die Berge"),
            ("winter", 7, "Verschneite Fichten am Waldrand"),
            ("morgen", 8, "Der Alpsee am frühen Morgen"),
        ],
    },
]


def saisons_fuer(jahr):
    """Saisons eines Jahres. Bei Überschneidungen gilt die kürzere, so liegt der Hochsommer im Sommer."""
    return [
        ("Winter", date(jahr, 1, 7), date(jahr, 3, 31), 0, None, ""),
        ("Sommer", date(jahr, 6, 1), date(jahr, 9, 15), 20, 4, ""),
        ("Hochsommer", date(jahr, 7, 25), date(jahr, 9, 6), 35, 7, "5"),
        ("Weihnachten und Silvester", date(jahr, 12, 20), date(jahr + 1, 1, 6), 45, 7, ""),
    ]


class Command(BaseCommand):
    help = "Legt die Demo-Unterkunft Alpenblick mit Wohnungen, Fotos, Buchungen und einem Vermieter-Login an."

    def add_arguments(self, parser):
        parser.add_argument("--neu", action="store_true", help="Vorhandene Demo löschen und neu anlegen")
        parser.add_argument("--admin", metavar="EMAIL", help="Zusätzlich ein Admin-Konto mit dieser E-Mail anlegen")
        parser.add_argument("--passwort", help="Passwort für das Admin-Konto (sonst wird eins erzeugt)")
        parser.add_argument("--ohne-bilder", action="store_true", help="Keine Bilder erzeugen (schneller, für Tests)")

    def handle(self, *args, **optionen):
        slug = settings.DEMO_SLUG
        vorhanden = Mandant.objects.filter(slug=slug).first()
        if vorhanden and not optionen["neu"]:
            self.stdout.write(f"Die Demo „{vorhanden.name}“ gibt es schon. Mit --neu wird sie neu angelegt.")
        else:
            if vorhanden:
                vorhanden.delete()
            with transaction.atomic():
                mandant = self.mandant_anlegen(slug, bilder=not optionen["ohne_bilder"])
            self.stdout.write(self.style.SUCCESS(f"Demo „{mandant.name}“ angelegt."))
            self.stdout.write(f"  Website:    {mandant.website_url}")
            self.stdout.write(f"  Vorschau:   {mandant.vorschau_url}")
            self.stdout.write(f"  Verwaltung: {settings.PLATTFORM_URL}/verwaltung/")
            self.stdout.write(f"  Anmeldung:  {VERMIETER_EMAIL} / {VERMIETER_PASSWORT}")
        if optionen["admin"]:
            self.admin_anlegen(optionen["admin"], optionen["passwort"])

    # ------------------------------------------------------------------
    def mandant_anlegen(self, slug, bilder=True):
        mandant = Mandant.objects.create(
            name="Ferienwohnungen Alpenblick",
            slug=slug,
            gastgeber="Familie Hartmann",
            gastgeber_satz="Wir wohnen im Erdgeschoss und geben Ihnen gern Tipps für Touren, Hütten und Regentage.",
            email=VERMIETER_EMAIL,
            anschrift="Beispielweg 1\n87509 Immenstadt im Allgäu",
            autobuchung=False,
            kontoinhaber="Familie Hartmann",
            iban="DE89370400440532013000",
            bic="COBADEFFXXX",
            bank="Demo-Bank",
            stimmung="bergsee",
            aufbau="gipfelblick",
            bilder_stil="raster",
            folge="bild-zuerst",
            willkommen=WILLKOMMEN,
            stil_wunsch="Hell und freundlich, mit viel Bergblick und See.",
            impressum=IMPRESSUM,
            datenschutz=DATENSCHUTZ,
            stornobedingungen=STORNO,
            fokus_x=50,
            fokus_y=55,
        )
        Domain.objects.create(mandant=mandant, hostname=f"{slug}.localhost", primaer=True)
        if bilder:
            self.stdout.write("Zeichne Bilder, das dauert etwa eine halbe Minute …")
            hintergrund = demo_bilder.szene("morgen", 3200, 1900, saat=11)
            mandant.hintergrund.save("hintergrund.jpg", ContentFile(demo_bilder.als_jpeg(hintergrund)), save=True)

        heute = timezone.localdate()
        wohnungen = []
        for nr, daten in enumerate(WOHNUNGEN):
            daten = dict(daten)
            fotos = daten.pop("fotos")
            wohnung = Wohnung.objects.create(
                mandant=mandant,
                reihenfolge=nr,
                ort="Bühl am Alpsee, Immenstadt im Allgäu",
                anschrift="Beispielweg 1\n87509 Immenstadt im Allgäu",
                lage=(
                    "Mit dem Auto über die A7 und die B19 bis Immenstadt, dann Richtung Bühl. Mit der Bahn bis "
                    "Immenstadt, von dort fährt der Bus in zehn Minuten nach Bühl. Auf Wunsch holen wir Sie am "
                    "Bahnhof ab. Bäcker und Dorfladen sind 400 Meter entfernt."
                ),
                kurbeitrag_pro_nacht=Decimal("2.40"),
                kurbeitrag_gemeinde="Immenstadt",
                **daten,
            )
            for jahr in (heute.year - 1, heute.year, heute.year + 1, heute.year + 2):
                for name, von, bis, aufschlag, mindest, tage in saisons_fuer(jahr):
                    Saison.objects.create(
                        wohnung=wohnung, name=name, von=von, bis=bis,
                        preis_pro_nacht=wohnung.grundpreis + aufschlag, mindestnaechte=mindest, anreisetage=tage,
                    )
            if bilder:
                for reihe, (motiv, saat, text) in enumerate(fotos):
                    if motiv == "fenster":
                        bild = demo_bilder.fenster_szene(2400, 1600, saat)
                    else:
                        bild = demo_bilder.szene(motiv, 2400, 1600, saat)
                    foto = Foto(wohnung=wohnung, bildtext=text, reihenfolge=reihe)
                    foto.bild.save(f"{motiv}.jpg", ContentFile(demo_bilder.als_jpeg(bild)), save=True)
            wohnungen.append(wohnung)

        self.buchungen_anlegen(wohnungen, heute)
        self.vermieter_anlegen(mandant)
        return mandant

    def buchungen_anlegen(self, wohnungen, heute):
        gruenten, nagelfluh = wohnungen
        tag = lambda n: heute + timedelta(days=n)  # noqa: E731
        eintraege = [
            (gruenten, tag(-3), tag(4), "Familie Brenner", "brenner@example.com", 2, 1, False, "bestaetigt", True, True, ""),
            (gruenten, tag(9), tag(16), "Jana Köhler", "jana.koehler@example.com", 2, 0, False, "bestaetigt", True, False,
             "Wir freuen uns sehr! Gibt es einen Platz für zwei Paar Langlaufski?"),
            (gruenten, tag(31), tag(36), "Markus Weber", "m.weber@example.com", 2, 2, False, "angefragt", False, False,
             "Hallo, wir kommen mit zwei Kindern, 6 und 9 Jahre alt. Gibt es in der Nähe einen Skiverleih?"),
            (gruenten, tag(58), tag(62), "Sophie Lang", "sophie.lang@example.com", 2, 0, False, "angefragt", False, False, ""),
            (nagelfluh, tag(2), tag(12), "Familie Albrecht", "albrecht@example.com", 2, 2, True, "bestaetigt", True, False,
             "Wir bringen unseren Labrador Bruno mit."),
            (nagelfluh, tag(-40), tag(-33), "Peter und Anna Sommer", "sommer@example.com", 4, 0, False, "bestaetigt", True, True, ""),
        ]
        for wohnung, anreise, abreise, name, email, erw, kinder, hund, status, anz, rest, nachricht in eintraege:
            angebot = angebot_berechnen(wohnung, anreise, abreise, erw, kinder, hund, heute=min(anreise, heute))
            buchung = Buchung(
                wohnung=wohnung, status=status, anreise=anreise, abreise=abreise, erwachsene=erw, kinder=kinder,
                haustier=hund, name=name, email=email, nachricht=nachricht,
                gesamtpreis=angebot.gesamtpreis, kurbeitrag=angebot.kurbeitrag,
                preis_posten=[{"text": p["text"], "betrag": str(p["betrag"])} for p in angebot.posten],
                anzahlung_erhalten=anz, restzahlung_erhalten=rest,
            )
            buchung.eintragen("Anfrage über die Website")
            if status == "bestaetigt":
                buchung.anzahlung = buchung.anzahlung_berechnen()
                buchung.eintragen("Angenommen von Familie Hartmann")
            if anz:
                buchung.eintragen("Anzahlung erhalten")
            if rest:
                buchung.eintragen("Restzahlung erhalten")
            buchung.save()

        Sperre.objects.create(wohnung=nagelfluh, von=tag(40), bis=tag(47), grund="Neue Küche wird eingebaut")
        airbnb = Fremdkalender.objects.create(
            wohnung=gruenten, name="Airbnb", aktiv=False,
            url="https://www.airbnb.de/calendar/ical/1234567.ics?s=demo",
            letzter_abgleich=timezone.now(),
        )
        for von, bis in ((tag(20), tag(25)), (tag(70), tag(77))):
            Sperre.objects.create(
                wohnung=gruenten, von=von, bis=bis, quelle=Sperre.Quelle.PORTAL, fremdkalender=airbnb,
                uid=f"demo-{secrets.token_hex(4)}@airbnb.com", grund="Airbnb (nicht verfügbar)",
            )

    def vermieter_anlegen(self, mandant):
        User = get_user_model()
        benutzer = User.objects.filter(email__iexact=VERMIETER_EMAIL).first()
        if benutzer is None:
            benutzer = User.objects.create_user(
                username=VERMIETER_EMAIL, email=VERMIETER_EMAIL, password=VERMIETER_PASSWORT,
                first_name="Andrea", last_name="Hartmann",
            )
        else:
            benutzer.set_password(VERMIETER_PASSWORT)
            benutzer.save()
        EmailAddress.objects.update_or_create(
            user=benutzer, email=VERMIETER_EMAIL, defaults={"verified": True, "primary": True}
        )
        Mitgliedschaft.objects.get_or_create(benutzer=benutzer, mandant=mandant)

    def admin_anlegen(self, email, passwort):
        User = get_user_model()
        passwort = passwort or secrets.token_urlsafe(12)
        benutzer = User.objects.filter(email__iexact=email).first()
        if benutzer is None:
            benutzer = User.objects.create_superuser(username=email, email=email, password=passwort)
        else:
            benutzer.is_staff = benutzer.is_superuser = True
            benutzer.set_password(passwort)
            benutzer.save()
        EmailAddress.objects.update_or_create(user=benutzer, email=email, defaults={"verified": True, "primary": True})
        self.stdout.write(self.style.SUCCESS(f"Admin-Konto: {email} / {passwort}"))
