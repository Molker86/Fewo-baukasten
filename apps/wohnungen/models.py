import secrets
from datetime import time
from decimal import Decimal

from django.core.validators import MaxValueValidator
from django.db import models

from apps.mandanten.models import Mandant

from .bilder import FOTO_BREITEN, varianten_aktualisieren
from .katalog import AUSSTATTUNG


def ical_token():
    return secrets.token_urlsafe(24)


def pfad_foto(instanz, dateiname):
    endung = dateiname.rsplit(".", 1)[-1].lower() if "." in dateiname else "jpg"
    return f"originale/{instanz.wohnung.mandant.slug}/{instanz.wohnung.slug}-{secrets.token_hex(4)}.{endung}"


class Wohnung(models.Model):
    mandant = models.ForeignKey(Mandant, related_name="wohnungen", on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    slug = models.SlugField("Kurzname")
    aktiv = models.BooleanField(default=True)
    reihenfolge = models.PositiveSmallIntegerField(default=0)

    kurztext = models.CharField("Unterzeile", max_length=200, blank=True)
    beschreibung = models.TextField(blank=True)
    max_gaeste = models.PositiveSmallIntegerField("Höchstens Gäste", default=4)
    schlafzimmer = models.PositiveSmallIntegerField(default=1)
    flaeche_m2 = models.PositiveSmallIntegerField("Fläche in m²", null=True, blank=True)
    haustiere_erlaubt = models.BooleanField(default=False)
    ausstattung = models.JSONField(default=list, blank=True)
    hausregeln = models.TextField(blank=True)
    anreise_ab = models.TimeField(default=time(15))
    abreise_bis = models.TimeField(default=time(10))

    ort = models.CharField(max_length=120, blank=True, help_text="Zum Beispiel Oberstdorf im Allgäu")
    anschrift = models.TextField(blank=True)
    lage = models.TextField("Lage und Anreise", blank=True)

    grundpreis = models.DecimalField(
        "Preis pro Nacht außerhalb der Saisons", max_digits=8, decimal_places=2, default=Decimal("90")
    )
    personen_inklusive = models.PositiveSmallIntegerField("Personen im Preis", default=2)
    preis_weitere_person = models.DecimalField(
        "Preis je weitere Person und Nacht", max_digits=7, decimal_places=2, default=Decimal("0")
    )
    mindestnaechte = models.PositiveSmallIntegerField(default=3)
    endreinigung = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0"))
    haustier_gebuehr = models.DecimalField(
        "Gebühr Haustier je Aufenthalt", max_digits=7, decimal_places=2, default=Decimal("0")
    )
    kurbeitrag_pro_nacht = models.DecimalField(
        "Kurbeitrag je Erwachsenem und Nacht", max_digits=5, decimal_places=2, default=Decimal("0")
    )
    kurbeitrag_gemeinde = models.CharField(max_length=120, blank=True)

    ical_token = models.CharField(max_length=64, unique=True, default=ical_token, editable=False)

    class Meta:
        verbose_name = "Wohnung"
        verbose_name_plural = "Wohnungen"
        ordering = ["reihenfolge", "id"]
        unique_together = [("mandant", "slug")]

    def __str__(self):
        return self.name

    @property
    def ausstattung_liste(self):
        return [AUSSTATTUNG[k] for k in AUSSTATTUNG if k in (self.ausstattung or [])]

    @property
    def ab_preis(self):
        preise = [s.preis_pro_nacht for s in self.saisons.all()] + [self.grundpreis]
        return min(preise)


class Foto(models.Model):
    wohnung = models.ForeignKey(Wohnung, related_name="fotos", on_delete=models.CASCADE)
    bild = models.ImageField(upload_to=pfad_foto)
    varianten = models.JSONField(default=dict, blank=True, editable=False)
    bildtext = models.CharField(
        max_length=200, blank=True, help_text="Was ist zu sehen? Hilft Gästen mit Vorlesefunktion und Google."
    )
    fokus_x = models.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])
    fokus_y = models.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])
    reihenfolge = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Foto"
        verbose_name_plural = "Fotos"
        ordering = ["reihenfolge", "id"]

    def __str__(self):
        return self.bildtext or self.bild.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        varianten_aktualisieren(self, "bild", "varianten", FOTO_BREITEN)
