"""Legt einen neuen Vermieter mit Website, Login und optional Domain an.

    python manage.py vermieter_anlegen "Haus Bergblick" vermieter@example.de --domain www.haus-bergblick.de

Danach im Admin die Wohnung mit Preisen und Fotos anlegen. Der Vermieter meldet sich mit der
E-Mail an. Ohne --passwort wird eins erzeugt und hier angezeigt.
"""

import secrets

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.mandanten.models import Domain, Mandant, Mitgliedschaft


class Command(BaseCommand):
    help = "Neuen Vermieter mit Website und Login anlegen."

    def add_arguments(self, parser):
        parser.add_argument("name", help='Name der Unterkunft, zum Beispiel "Haus Bergblick"')
        parser.add_argument("email", help="E-Mail des Vermieters: Login und Empfänger der Anfragen")
        parser.add_argument("--kurzname", help="Für die Vorschau-Adresse, Standard: aus dem Namen")
        parser.add_argument("--domain", help="Hauptdomain, zum Beispiel www.haus-bergblick.de")
        parser.add_argument("--gastgeber", default="", help='Zum Beispiel "Familie Berger"')
        parser.add_argument("--passwort", help="Startpasswort, sonst wird eins erzeugt")

    def handle(self, *args, name, email, kurzname=None, domain=None, gastgeber="", passwort=None, **optionen):
        kurzname = kurzname or slugify(name.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss"))
        if Mandant.objects.filter(slug=kurzname).exists():
            raise CommandError(f"Den Kurznamen {kurzname} gibt es schon. Bitte mit --kurzname einen anderen wählen.")
        if domain and Domain.objects.filter(hostname=domain.strip().lower()).exists():
            raise CommandError(f"Die Domain {domain} ist schon vergeben.")
        passwort = passwort or secrets.token_urlsafe(9)
        User = get_user_model()
        with transaction.atomic():
            mandant = Mandant.objects.create(name=name, slug=kurzname, email=email, gastgeber=gastgeber)
            if domain:
                Domain.objects.create(mandant=mandant, hostname=domain, primaer=True)
            benutzer = User.objects.filter(email__iexact=email).first()
            neu = benutzer is None
            if neu:
                benutzer = User.objects.create_user(username=email, email=email, password=passwort)
                EmailAddress.objects.create(user=benutzer, email=email, verified=True, primary=True)
            Mitgliedschaft.objects.create(benutzer=benutzer, mandant=mandant)
        self.stdout.write(self.style.SUCCESS(f"„{name}“ ist angelegt."))
        self.stdout.write(f"  Vorschau:  {mandant.vorschau_url}")
        if domain:
            self.stdout.write(f"  Website:   {mandant.website_url}  (DNS einrichten, siehe docs/domains.md)")
        if neu:
            self.stdout.write(f"  Login:     {email} / {passwort}")
        else:
            self.stdout.write(f"  Login:     {email} (bestehendes Konto, Passwort unverändert)")
        self.stdout.write("  Nächster Schritt: im Admin die Wohnung mit Saisons und Fotos anlegen.")
