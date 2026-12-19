# Betrieb auf Scaleway

```
Gäste und Vermieter
        │ HTTPS (Zertifikate von Scaleway, je Domain)
        ▼
Serverless Container „fewo-baukasten“  ── skaliert auf null, startet bei Bedarf
  gunicorn + Django, ein Image für alle Domains
        │                    │                      │
        ▼                    ▼                      ▼
PostgreSQL            Object Storage           Transactional Email
(Managed Database)    (Bildvarianten)          (Anfragen, Bestätigungen)

CRON-Trigger stündlich ──► POST /plattform/cron/kalender/  (Abgleich mit Airbnb, Booking.com, …)
```

Alles liegt in der Region Paris (`fr-par`). Die Befehle unten nutzen die
[Scaleway CLI](https://github.com/scaleway/scaleway-cli) `scw`. Alles geht genauso in der Console.

## Einmal einrichten

### 1. Container Registry

```bash
scw registry namespace create name=fewo region=fr-par is-public=false
docker login rg.fr-par.scw.cloud/fewo -u nologin --password-stdin <<< "$SCW_SECRET_KEY"
```

### 2. Datenbank

Managed Database for PostgreSQL, kleinste Größe (DB-DEV-S) reicht für viele Vermieter.
Datenbank `fewo` und Benutzer `fewo` anlegen, dann:

```
DATABASE_URL=postgres://fewo:PASSWORT@<IP>:<PORT>/fewo?sslmode=require
```

Automatische Backups in der Console einschalten (täglich, 7 Tage).

### 3. Object Storage für Bilder

Bucket anlegen, zum Beispiel `fewo-bilder`. Die App legt Originale unter `originale/` ab und die
fertigen Varianten unter `varianten/`. Nur die Varianten dürfen öffentlich sein, die Originale können
GPS-Daten aus dem Handy enthalten. Bucket-Policy:

```json
{
  "Version": "2023-04-17",
  "Id": "fewo-bilder",
  "Statement": [
    {
      "Sid": "VariantenOeffentlich",
      "Effect": "Allow",
      "Principal": "*",
      "Action": ["s3:GetObject"],
      "Resource": ["fewo-bilder/varianten/*"]
    },
    {
      "Sid": "AppDarfAlles",
      "Effect": "Allow",
      "Principal": {"SCW": "application_id:<ID DER IAM-ANWENDUNG>"},
      "Action": ["*"],
      "Resource": ["fewo-bilder", "fewo-bilder/*"]
    }
  ]
}
```

Achtung: Sobald eine Policy gesetzt ist, gilt nur noch, was darin steht. Die IAM-Anwendung, deren
API-Schlüssel die App nutzt, muss deshalb drinstehen. Den eigenen Benutzer für die Console am besten
gleich mit aufnehmen (`"user_id:<ID>"`).

```
S3_BUCKET=fewo-bilder
S3_ACCESS_KEY=…   # API-Schlüssel der IAM-Anwendung
S3_SECRET_KEY=…
```

### 4. E-Mail

Transactional Email: eigene Absender-Domain hinzufügen (zum Beispiel `fewo-baukasten.de`) und die
angezeigten SPF-, DKIM- und MX-Einträge beim Domain-Anbieter setzen. Die Mails gehen dann von
`buchung@fewo-baukasten.de` raus, als Absendername steht die Unterkunft, Antworten gehen über
Reply-To direkt an Gast oder Vermieter.

```
EMAIL_HOST=smtp.tem.scw.cloud
EMAIL_PORT=587
EMAIL_HOST_USER=<Projekt-ID>
EMAIL_HOST_PASSWORD=<API-Schlüssel>
DEFAULT_FROM_EMAIL=FeWo-Baukasten <buchung@fewo-baukasten.de>
```

### 5. Image bauen

Scaleway braucht `linux/amd64`, auch wenn du auf einem Mac mit Apple-Chip baust:

```bash
TAG=$(date +%Y-%m-%d)-$(git rev-parse --short HEAD)
docker buildx build --platform linux/amd64 -t rg.fr-par.scw.cloud/fewo/fewo-baukasten:$TAG --push .
```

### 6. Container anlegen

Serverless Containers → Namespace `fewo` → Container `fewo-baukasten`:

- Image: das gerade gebaute
- Port: `8080`
- Speicher: 1 GB (die Bildumrechnung großer Handyfotos braucht etwas Luft)
- Skalierung: mindestens 0, höchstens 2
- Umgebungsvariablen aus [.env.example](../.env.example), geheime Werte (`SECRET_KEY`,
  `DATABASE_URL`, `S3_SECRET_KEY`, `EMAIL_HOST_PASSWORD`, `CRON_TOKEN`) als Secrets
- `MIGRATE_ON_START=1`: Beim Start werden fehlende Datenbank-Migrationen ausgeführt

Für die Plattform selbst eine eigene Adresse nehmen, zum Beispiel `app.fewo-baukasten.de`
(CNAME auf den Container, siehe [domains.md](domains.md)):

```
PLATTFORM_HOSTS=app.fewo-baukasten.de
PLATTFORM_URL=https://app.fewo-baukasten.de
```

### 7. Kalender-Abgleich

Am Container einen CRON-Trigger anlegen:

- Zeitplan: `7 * * * *` (jede Stunde um sieben nach)
- Methode: `POST`, Pfad: `/plattform/cron/kalender/`
- Header: `X-Cron-Token: <CRON_TOKEN>` (oder als JSON-Argument `{"token": "<CRON_TOKEN>"}`)

Die Antwort zeigt, wie viele Kalender geklappt haben: `{"ok": 12, "fehler": 0}`. Fehler sieht der
Vermieter auf seiner Startseite, mit einem Hinweis, was zu tun ist.

### 8. Erstes Admin-Konto

Von deinem Rechner aus, mit der Datenbank-Adresse (in den Netzwerkeinstellungen der Datenbank deine
IP freigeben):

```bash
DATABASE_URL=… SECRET_KEY=egal python manage.py createsuperuser
```

Danach `/admin/` auf der Plattform-Adresse öffnen und Vermieter anlegen, oder mit
`python manage.py vermieter_anlegen …` (siehe README).

## Neue Version ausrollen

```bash
pytest
TAG=$(date +%Y-%m-%d)-$(git rev-parse --short HEAD)
docker buildx build --platform linux/amd64 -t rg.fr-par.scw.cloud/fewo/fewo-baukasten:$TAG --push .
scw container container update <CONTAINER-ID> registry-image=rg.fr-par.scw.cloud/fewo/fewo-baukasten:$TAG
```

Scaleway startet die neue Version, Migrationen laufen beim Start. Zurück geht es genauso mit dem
vorherigen Tag.

## Im Blick behalten

- **Logs:** Cockpit → Logs des Containers. Zugriffe, Fehler und fehlgeschlagene E-Mails stehen dort.
- **Gesundheit:** `/plattform/gesund/` antwortet mit `ok`, wenn App und Datenbank laufen.
- **Kaltstart:** Nach einer ruhigen Phase dauert der erste Aufruf ein paar Sekunden. Wer das nicht
  will, setzt „mindestens 1“, das kostet dann aber rund um die Uhr Rechenzeit.
- **Speicher im Container ist flüchtig:** Ohne `S3_BUCKET` gehen hochgeladene Bilder beim nächsten
  Neustart verloren. Im Betrieb immer mit Bucket.

## Kosten (Stand der Planung, ohne Gewähr)

| Posten | ungefähr im Monat |
| --- | --- |
| Serverless Container (auf null skalierend, viel im Freikontingent) | 0 bis wenige € |
| PostgreSQL DB-DEV-S (0,0156 € pro Stunde) | rund 11 € |
| Object Storage (ein paar GB Bilder) | unter 1 € |
| Transactional Email (300 Mails frei, danach 0,25 € je 1.000) | 0 bis 1 € |
| Domain je Kunde (.de) | 0,50 bis 1,50 € |

Aktuelle Preise: [scaleway.com/en/pricing](https://www.scaleway.com/en/pricing/)
