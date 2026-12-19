# Kundendomain verbinden

Jede Website läuft im selben Container. Damit `www.haus-bergblick.de` die Seite von Haus Bergblick
zeigt, braucht es drei Dinge: einen DNS-Eintrag beim Domain-Anbieter, die Domain am Container in
Scaleway und den Eintrag beim Vermieter im Admin. Die Reihenfolge ist wichtig.

## Vorher klären

- **Wem gehört die Domain?** Am besten dem Vermieter, mit seinem Login beim Anbieter
  (IONOS, Strato, United Domains, …). Du bekommst Zugang zur DNS-Verwaltung oder machst es gemeinsam.
- **Mit oder ohne www?** Hauptadresse ist `www.…`. Die Domain ohne www (`haus-bergblick.de`)
  leitet darauf weiter. Viele deutsche Anbieter erlauben auf der Hauptdomain keinen CNAME, mit
  www gibt es keine Sonderfälle.
- **Läuft dort schon eine alte Website?** Dann einen ruhigen Zeitpunkt wählen. Zwischen DNS-Umstellung
  und fertigem Zertifikat können ein paar Minuten lang Fehlerseiten kommen.

## 1. Adresse des Containers nachsehen

Scaleway Console → Serverless Containers → `fewo-baukasten`: In der Übersicht steht als Endpunkt
eine Adresse wie

```
fewobaukastenxyz-fewo-baukasten.functions.fnc.fr-par.scw.cloud
```

## 2. DNS beim Domain-Anbieter

| Name | Typ | Ziel |
| --- | --- | --- |
| `www` | CNAME | die Container-Adresse aus Schritt 1, mit Punkt am Ende, falls der Anbieter das verlangt |

Für die Domain ohne www gibt es zwei Wege:

- **Weiterleitung beim Anbieter** (fast überall möglich): `haus-bergblick.de` per HTTP-Weiterleitung
  (301) auf `https://www.haus-bergblick.de` schicken.
- **ALIAS oder CNAME-Flattening** (nur manche Anbieter, zum Beispiel Cloudflare): Dann kann auch die
  Hauptdomain direkt auf den Container zeigen. Scaleway verlangt hier Flattening, wenn es angeboten
  wird. Dann beide Domains in Schritt 3 und 4 eintragen.

Vorhandene A- oder AAAA-Einträge für `www` vorher löschen, sonst greift der CNAME nicht.
E-Mail-Einträge (MX, SPF, DKIM) bleiben unverändert.

Prüfen, ob der Eintrag schon weltweit sichtbar ist:

```bash
dig +short www.haus-bergblick.de CNAME @1.1.1.1
dig +short www.haus-bergblick.de CNAME @8.8.8.8
```

Beide Male muss die Container-Adresse erscheinen. Erst dann weiter, sonst landet die Domain bei
Scaleway im Status „error“.

## 3. Domain am Container hinzufügen

Scaleway Console → Container `fewo-baukasten` → Bereich für eigene Domains („Endpoints“ bzw.
„Custom domains“) → Domain hinzufügen → `www.haus-bergblick.de`.

Scaleway prüft den CNAME und holt ein Zertifikat von Let's Encrypt. Das dauert meist eine bis drei
Minuten. Solange die Domain „pending“ ist, kommen Fehlerseiten, das ist normal. Klappt die Prüfung nicht
innerhalb von drei Minuten, geht die Domain auf „error“: DNS prüfen, Domain entfernen und neu
hinzufügen.

Mit der CLI geht es auch:

```bash
scw container domain create container-id=<ID> hostname=www.haus-bergblick.de
scw container domain list container-id=<ID>
```

**Grenze:** Ein Container nimmt eine begrenzte Zahl eigener Domains an (Stand der Planung: 50).
Bei mehr Kunden einfach einen zweiten Container mit demselben Image und derselben Datenbank anlegen
und die neuen Domains dort eintragen. Die App selbst kennt keine Grenze.

## 4. Domain beim Vermieter eintragen

Admin → Mandanten → Haus Bergblick → unten bei „Domains“:

- Hostname: `www.haus-bergblick.de` (ohne `https://` und ohne Pfad, Groß- und Kleinschreibung egal)
- Hauptadresse: angehakt

Ohne diesen Eintrag antwortet die App auf die Domain mit „Diese Domain ist hier nicht eingerichtet“.
Wer `vermieter_anlegen --domain …` benutzt hat, hat das schon erledigt.

Die Hauptadresse taucht danach überall auf: in den E-Mails an Gäste, im Link „Website ansehen“ der
Verwaltung, in der Sitemap und als Canonical-Adresse für Google.

## 5. Kontrolle

- `https://www.haus-bergblick.de` zeigt die Website mit Schloss im Browser.
- `https://haus-bergblick.de` landet auf der www-Adresse.
- `https://www.haus-bergblick.de/robots.txt` erlaubt das Crawlen und nennt die Sitemap.
- Eine Testanfrage kommt beim Vermieter an, die Antwort geht an den Gast.

## 6. Google

1. [Google Search Console](https://search.google.com/search-console): Property vom Typ „Domain“
   anlegen, den TXT-Eintrag beim Domain-Anbieter setzen. Am besten im Konto des Vermieters,
   du bekommst Zugriff als Nutzer.
2. Sitemap einreichen: `https://www.haus-bergblick.de/sitemap.xml`
3. Ein Google-Unternehmensprofil gibt es für Ferienwohnungen in der Regel nicht. Sichtbarkeit kommt
   über die eigene Seite, die strukturierten Daten und Einträge bei Gemeinde und Tourismusverband.

## Wenn etwas nicht geht

| Was du siehst | Woran es liegt |
| --- | --- |
| „Diese Domain ist hier nicht eingerichtet“ | Schritt 4 fehlt oder der Hostname ist vertippt. |
| Fehlerseite von Scaleway, kein Zertifikat | Domain in Scaleway „pending“ oder „error“: DNS prüfen (Schritt 2), neu hinzufügen. |
| Alte Website erscheint noch | DNS-Cache. Bis zu einige Stunden, je nach TTL des alten Eintrags. |
| Seite lädt, aber Hauptdomain ohne www nicht | Weiterleitung beim Anbieter fehlt. |
