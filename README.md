# FeWo-Baukasten

Websites für Ferienwohnungen im Allgäu: eigene Domain, Belegungskalender, Gesamtpreis auf einen Blick,
Anfrage oder Direktbuchung, und eine Verwaltung, die auch ohne Computerkenntnisse funktioniert.
Ein Container bedient alle Vermieter. Welche Website gemeint ist, erkennt die App am Hostnamen.

## Was Version 1 kann

**Für Gäste**

- Belegungskalender: freie Tage sehen, An- und Abreise antippen, sofort den Gesamtpreis sehen.
  Der Abreisetag ist für den nächsten Gast wieder frei.
- Saisonpreise mit Mindestnächten und festen Anreisetagen (zum Beispiel samstags im Hochsommer).
- Gesamtpreis inklusive Endreinigung nach § 3 PAngV, der Kurbeitrag steht getrennt daneben.
- Anfrage mit Bestätigung per E-Mail. Mit eingeschalteter Autobuchung bucht der Gast direkt,
  der Knopf heißt dann „Zahlungspflichtig buchen“ (§ 312j BGB). Standard: aus.
- Schnell und schlicht: keine Cookies zur Analyse, keine fremden Schriften, Bilder als WebP in
  passender Größe, funktioniert auch ohne JavaScript.

**Für Vermieter**

- Start: offene Anfragen mit einem Tipp zusagen oder absagen, wer heute kommt, geht und im Haus ist.
- Buchungen mit Preisaufstellung, Zahlungen abhaken (Anzahlung, Rest), Stornieren.
- Kalender: Tage sperren durch zweimal Antippen, Sperren wieder freigeben.
- Website: Hintergrundbild hochladen (auch HEIC vom iPhone) und den wichtigsten Bildpunkt antippen,
  eins von 50 Layouts wählen, mit Stil-Finder („hell, modern, viel Bergblick“).
- Einstellungen: Autobuchung, Anzahlung, Bankverbindung, Kontakt, Kalender-Links für Google Kalender,
  Airbnb, Booking.com und FeWo-direkt (iCal hin und zurück).
- Anmeldung mit E-Mail und Passwort, dazu ein zweiter Faktor: Passkey oder Code aus einer App.
  Im Betrieb Pflicht.

**Für Google**

- Strukturierte Daten (`VacationRental`), Sitemap, robots.txt, Canonical-Adressen, Open Graph.
- Vorschau-Adressen sind für Suchmaschinen gesperrt.

**Design**

- 5 Stimmungen (Alpenglühen, Bergsee, Almwiese, Neuschnee, Stube) mal 10 Grundaufbauten
  ergeben 50 benannte Layouts. Alle Schriften liegen auf dem eigenen Server (OFL-Lizenz).
- Styleguide mit allen Stimmungen und Layouts: `/styleguide/`

## Was noch fehlt

- Online-Zahlung mit PayPal oder Karte. Heute: Überweisung, die Bankdaten stehen in der Bestätigung.
- Gästemappe und Bergbahnen-Block.
- Wohnungen, Preise, Fotos und Texte pflegt der Vermieter noch nicht selbst, das geht über `/admin/`.
- Domains bei Scaleway automatisch anlegen, Infrastruktur als Code.
- Rechnungen als PDF.

## Schnell ausprobieren

Python 3.12 oder neuer:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export DEBUG=1
python manage.py migrate
python manage.py demo_daten --admin du@example.com --passwort admin-demo
python manage.py runserver
```

| Was | Adresse | Login |
| --- | --- | --- |
| Demo-Website | http://alpenblick.localhost:8000 | |
| Vorschau ohne Domain | http://localhost:8000/vorschau/alpenblick/ | |
| Jedes der 50 Layouts | http://localhost:8000/vorschau/alpenblick/?layout=17 | |
| Verwaltung | http://localhost:8000/verwaltung/ | vermieter@example.com / alpenblick-demo |
| Admin | http://localhost:8000/admin/ | du@example.com / admin-demo |
| Styleguide | http://localhost:8000/styleguide/ | |

Chrome und Firefox finden `*.localhost` von selbst. Safari braucht einen Eintrag in `/etc/hosts`
oder du nimmst die Vorschau-Adresse. E-Mails erscheinen in der Konsole.

Die Demo hängt am heutigen Tag: Es gibt immer einen Gast im Haus, Buchungen in den nächsten Wochen,
zwei offene Anfragen und Sperren aus einem Portal. `demo_daten --neu` setzt alles zurück.

## Mit Docker

```bash
docker compose up --build
docker compose exec web python manage.py demo_daten --admin du@example.com
```

Dann http://localhost:8080 und http://alpenblick.localhost:8080. Die Datenbank ist hier PostgreSQL,
wie im Betrieb.

## Einen Vermieter anlegen

```bash
python manage.py vermieter_anlegen "Haus Bergblick" berger@example.de \
  --gastgeber "Familie Berger" --domain www.haus-bergblick.de
```

Das zeigt Vorschau-Adresse und Startpasswort. Danach im Admin unter „Wohnungen“ die Wohnung mit
Preisen, Saisons und Fotos anlegen. Der Vermieter meldet sich an, richtet seinen Passkey ein und
wählt sein Layout. Die Website ist sofort unter der Vorschau-Adresse zu sehen.

## Domain verbinden

Kurz: Beim Domain-Anbieter einen CNAME von `www` auf den Container zeigen lassen, die Domain in
Scaleway am Container hinzufügen und beim Vermieter im Admin eintragen. Schritt für Schritt,
mit der Hauptdomain ohne `www` und typischen Fehlern: [docs/domains.md](docs/domains.md).

## Betrieb

Scaleway Serverless Container (skaliert auf null), PostgreSQL, Object Storage für Bilder,
Transactional Email, ein stündlicher CRON-Trigger für den Kalenderabgleich:
[docs/betrieb.md](docs/betrieb.md). Alle Einstellungen stehen in [.env.example](.env.example).

## Tests

```bash
pytest
```

Die Tests decken Preise, Verfügbarkeit, Anfrage und Autobuchung, Mandanten-Erkennung und Vorschau,
iCal in beide Richtungen, die Verwaltung und die Bildaufbereitung ab. GitHub Actions führt sie bei
jedem Push aus und baut das Docker-Image.

## Aufbau

```
config/            Einstellungen, URLs für Plattform und Websites
apps/mandanten/    Vermieter, Domains, Hostname-Erkennung (Middleware), Katalog der 50 Layouts
apps/wohnungen/    Wohnungen, Fotos, Bildaufbereitung (WebP-Varianten, Vorschaubild)
apps/preise/       Saisons, Preisrechner, Formatierung
apps/buchungen/    Buchungen, Sperren, Verfügbarkeit, E-Mails
apps/kalender/     iCal-Export und Abgleich mit den Portalen
apps/website/      Öffentliche Website der Vermieter
apps/verwaltung/   Vermieterbereich
apps/plattform/    Startseite, Gesundheitscheck, CRON, Demo-Daten, Befehle
templates/         Seiten und E-Mails
static/            CSS, JavaScript, Schriften
locale/            Eigene Übersetzungen (Anmeldung in der Sie-Form), nach Änderung: python scripts/mo_bauen.py
```

Regeln, die überall gelten:

- Eine Nacht gehört zu ihrem Anreisetag. Belegt machen nur bestätigte Buchungen und Sperren,
  offene Anfragen nicht. Beim Zusagen prüft die App auf Überschneidungen.
- `Sperre.bis` ist der erste freie Tag, wie die Abreise einer Buchung.
- Originalfotos bleiben privat (`originale/`), ausgeliefert werden nur Varianten (`varianten/`)
  ohne Kamera- und GPS-Daten.
