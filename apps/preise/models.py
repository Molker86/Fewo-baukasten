from django.core.exceptions import ValidationError
from django.db import models

from .format import WOCHENTAGE


class Saison(models.Model):
    """Zeitraum mit eigenem Preis. Überschneiden sich zwei Saisons, gilt die kürzere."""

    wohnung = models.ForeignKey("wohnungen.Wohnung", related_name="saisons", on_delete=models.CASCADE)
    name = models.CharField(max_length=60, help_text="Zum Beispiel Hochsommer oder Weihnachten")
    von = models.DateField()
    bis = models.DateField(help_text="Letzte Nacht der Saison")
    preis_pro_nacht = models.DecimalField(max_digits=8, decimal_places=2)
    mindestnaechte = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Leer lassen, dann gilt der Wert der Wohnung."
    )
    anreisetage = models.CharField(
        max_length=13,
        blank=True,
        help_text="Erlaubte Anreisetage als Ziffern, 0 = Montag bis 6 = Sonntag, zum Beispiel 5 für Samstag. Leer = jeder Tag.",
    )

    class Meta:
        verbose_name = "Saison"
        verbose_name_plural = "Saisons"
        ordering = ["von"]

    def __str__(self):
        return f"{self.name} ({self.von:%d.%m.%Y} bis {self.bis:%d.%m.%Y})"

    def clean(self):
        if self.von and self.bis and self.bis < self.von:
            raise ValidationError({"bis": "Das Ende liegt vor dem Anfang."})
        if any(z not in "0123456," for z in self.anreisetage.replace(" ", "")):
            raise ValidationError({"anreisetage": "Bitte nur Ziffern von 0 bis 6 eintragen."})

    @property
    def anreisetage_liste(self):
        return sorted({int(z) for z in self.anreisetage if z.isdigit() and int(z) < 7})

    @property
    def anreisetage_text(self):
        return ", ".join(WOCHENTAGE[t] for t in self.anreisetage_liste)

    @property
    def dauer(self):
        return (self.bis - self.von).days
