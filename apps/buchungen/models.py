import secrets
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.utils import timezone

from apps.preise.format import zeitraum

ZEICHEN = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class Buchung(models.Model):
    class Status(models.TextChoices):
        ANGEFRAGT = "angefragt", "Angefragt"
        BESTAETIGT = "bestaetigt", "Bestätigt"
        ABGESAGT = "abgesagt", "Abgesagt"
        STORNIERT = "storniert", "Storniert"

    wohnung = models.ForeignKey("wohnungen.Wohnung", related_name="buchungen", on_delete=models.CASCADE)
    nummer = models.CharField(max_length=8, unique=True, editable=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ANGEFRAGT)
    anreise = models.DateField()
    abreise = models.DateField()
    erwachsene = models.PositiveSmallIntegerField(default=2)
    kinder = models.PositiveSmallIntegerField(default=0)
    haustier = models.BooleanField(default=False)

    name = models.CharField(max_length=120)
    email = models.EmailField()
    telefon = models.CharField(max_length=40, blank=True)
    nachricht = models.TextField(blank=True)

    gesamtpreis = models.DecimalField(max_digits=9, decimal_places=2, default=Decimal("0"))
    kurbeitrag = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0"))
    preis_posten = models.JSONField(default=list, blank=True)
    anzahlung = models.DecimalField(max_digits=9, decimal_places=2, default=Decimal("0"))
    anzahlung_erhalten = models.BooleanField(default=False)
    restzahlung_erhalten = models.BooleanField(default=False)

    quelle = models.CharField(max_length=20, default="website")
    verlauf = models.JSONField(default=list, blank=True)
    erstellt = models.DateTimeField(auto_now_add=True)
    geaendert = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Buchung"
        verbose_name_plural = "Buchungen"
        ordering = ["anreise", "id"]
        indexes = [models.Index(fields=["wohnung", "anreise", "abreise"])]

    def __str__(self):
        return f"{self.nummer_lesbar} {self.name}"

    def save(self, *args, **kwargs):
        if not self.nummer:
            self.nummer = self._neue_nummer()
        super().save(*args, **kwargs)

    @staticmethod
    def _neue_nummer():
        while True:
            nummer = "".join(secrets.choice(ZEICHEN) for _ in range(8))
            if not Buchung.objects.filter(nummer=nummer).exists():
                return nummer

    @property
    def nummer_lesbar(self):
        return f"{self.nummer[:4]}-{self.nummer[4:]}"

    @property
    def naechte(self):
        return (self.abreise - self.anreise).days

    @property
    def gaeste(self):
        return self.erwachsene + self.kinder

    @property
    def zu_zahlen(self):
        return self.gesamtpreis + self.kurbeitrag

    @property
    def restzahlung(self):
        return self.zu_zahlen - self.anzahlung

    @property
    def zeitraum_text(self):
        return zeitraum(self.anreise, self.abreise)

    @property
    def offen(self):
        return self.status == self.Status.ANGEFRAGT

    def anzahlung_berechnen(self):
        prozent = Decimal(self.wohnung.mandant.anzahlung_prozent)
        return (self.zu_zahlen * prozent / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    def eintragen(self, text):
        self.verlauf = [*self.verlauf, {"zeit": timezone.now().isoformat(timespec="minutes"), "text": text}]


class Sperre(models.Model):
    """Gesperrte Nächte: vom Vermieter oder aus einem Portal-Kalender. bis ist der erste freie Tag."""

    class Quelle(models.TextChoices):
        VERMIETER = "vermieter", "Vermieter"
        PORTAL = "portal", "Portal"

    wohnung = models.ForeignKey("wohnungen.Wohnung", related_name="sperren", on_delete=models.CASCADE)
    von = models.DateField()
    bis = models.DateField()
    grund = models.CharField(max_length=120, blank=True)
    quelle = models.CharField(max_length=10, choices=Quelle.choices, default=Quelle.VERMIETER)
    fremdkalender = models.ForeignKey(
        "kalender.Fremdkalender", related_name="sperren", null=True, blank=True, on_delete=models.CASCADE
    )
    uid = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Sperre"
        verbose_name_plural = "Sperren"
        ordering = ["von"]
        indexes = [models.Index(fields=["wohnung", "von", "bis"])]

    def __str__(self):
        return f"{self.wohnung}: {zeitraum(self.von, self.letzter_tag)}"

    @property
    def letzter_tag(self):
        return self.bis - timedelta(days=1)
