from django.db import models


class Fremdkalender(models.Model):
    """Kalender-Link eines Portals (Airbnb, Booking.com, FeWo-direkt) oder eines eigenen Google Kalenders."""

    wohnung = models.ForeignKey("wohnungen.Wohnung", related_name="fremdkalender", on_delete=models.CASCADE)
    name = models.CharField(max_length=60, help_text="Zum Beispiel Airbnb")
    url = models.URLField("Kalender-Link", max_length=1000)
    aktiv = models.BooleanField(default=True)
    letzter_abgleich = models.DateTimeField(null=True, blank=True)
    letzter_fehler = models.TextField(blank=True)

    class Meta:
        verbose_name = "Fremdkalender"
        verbose_name_plural = "Fremdkalender"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} für {self.wohnung}"
