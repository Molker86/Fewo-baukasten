from django.core.management.base import BaseCommand

from apps.kalender.abgleich import alle_abgleichen


class Command(BaseCommand):
    help = "Gleicht alle aktiven Portal-Kalender ab."

    def handle(self, *args, **optionen):
        ergebnis = alle_abgleichen()
        self.stdout.write(f"Abgeglichen: {ergebnis['ok']}, mit Fehler: {ergebnis['fehler']}")
