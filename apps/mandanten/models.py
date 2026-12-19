import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models

from . import design

HINTERGRUND_BREITEN = (640, 1280, 1920, 2560, 3200)


def pfad_hintergrund(instanz, dateiname):
    endung = dateiname.rsplit(".", 1)[-1].lower() if "." in dateiname else "jpg"
    return f"originale/{instanz.slug}/hintergrund-{secrets.token_hex(4)}.{endung}"


class Mandant(models.Model):
    """Ein Vermieter mit seiner Website. Alle Daten der Website hängen an genau einem Mandanten."""

    name = models.CharField("Name der Unterkunft", max_length=120)
    slug = models.SlugField(
        "Kurzname", unique=True, help_text="Für Vorschau-Adresse und Dateiablage, zum Beispiel alpenblick."
    )
    aktiv = models.BooleanField(default=True)

    gastgeber = models.CharField("Name des Gastgebers", max_length=120, blank=True)
    gastgeber_satz = models.CharField("Persönlicher Satz", max_length=240, blank=True)
    email = models.EmailField("E-Mail für Anfragen")
    telefon = models.CharField(max_length=40, blank=True)
    anschrift = models.TextField("Anschrift des Gastgebers", blank=True)

    autobuchung = models.BooleanField(
        "Autobuchung",
        default=False,
        help_text="Aus: Jede Buchung kommt als Anfrage zu Ihnen. An: Gäste buchen sofort verbindlich.",
    )
    anzahlung_prozent = models.PositiveSmallIntegerField(
        "Anzahlung in Prozent", default=30, validators=[MaxValueValidator(100)]
    )
    anzahlung_frist_tage = models.PositiveSmallIntegerField("Anzahlung fällig nach Tagen", default=7)
    restzahlung_tage_vor_anreise = models.PositiveSmallIntegerField("Restzahlung Tage vor Anreise", default=14)
    kontoinhaber = models.CharField(max_length=120, blank=True)
    iban = models.CharField("IBAN", max_length=34, blank=True)
    bic = models.CharField("BIC", max_length=11, blank=True)
    bank = models.CharField(max_length=120, blank=True)

    stimmung = models.CharField(max_length=20, choices=design.auswahl(design.STIMMUNGEN), default="bergsee")
    aufbau = models.CharField(max_length=20, choices=design.auswahl(design.AUFBAUTEN), default="gipfelblick")
    bilder_stil = models.CharField(
        "Bilder-Stil", max_length=20, choices=design.auswahl(design.BILDER_STILE), default="raster"
    )
    folge = models.CharField(
        "Abschnittsfolge", max_length=20, choices=design.auswahl(design.FOLGEN), default="bild-zuerst"
    )
    hintergrund = models.ImageField("Hintergrundbild", upload_to=pfad_hintergrund, blank=True)
    hintergrund_varianten = models.JSONField(default=dict, blank=True, editable=False)
    fokus_x = models.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])
    fokus_y = models.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])
    stil_wunsch = models.TextField("Wunsch zum Stil", blank=True)
    willkommen = models.TextField("Begrüßung", blank=True)

    impressum = models.TextField(blank=True)
    datenschutz = models.TextField("Datenschutzerklärung", blank=True)
    stornobedingungen = models.TextField(blank=True)
    registrierungsnummer = models.CharField(max_length=60, blank=True)

    erstellt = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mandant"
        verbose_name_plural = "Mandanten"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from apps.wohnungen.bilder import varianten_aktualisieren

        varianten_aktualisieren(self, "hintergrund", "hintergrund_varianten", HINTERGRUND_BREITEN)

    @property
    def layout(self):
        return design.layout_fuer(self.aufbau, self.stimmung)

    @property
    def primaere_domain(self):
        return self.domains.order_by("-primaer", "id").first()

    @property
    def vorschau_url(self):
        return f"{settings.PLATTFORM_URL}/vorschau/{self.slug}/"

    @property
    def website_url(self):
        domain = self.primaere_domain
        if domain:
            return settings.WEBSITE_URL_MUSTER.format(host=domain.hostname).rstrip("/") + "/"
        return self.vorschau_url

    @property
    def iban_lesbar(self):
        return " ".join(self.iban[i : i + 4] for i in range(0, len(self.iban), 4))


class Domain(models.Model):
    class Status(models.TextChoices):
        WARTET = "wartet", "Wartet auf DNS"
        AKTIV = "aktiv", "Aktiv"
        FEHLER = "fehler", "Fehler"

    mandant = models.ForeignKey(Mandant, related_name="domains", on_delete=models.CASCADE)
    hostname = models.CharField(max_length=253, unique=True, help_text="Ohne https://, zum Beispiel www.alpenblick.de")
    primaer = models.BooleanField("Hauptadresse", default=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.AKTIV)
    geprueft = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Domain"
        verbose_name_plural = "Domains"

    def __str__(self):
        return self.hostname

    def save(self, *args, **kwargs):
        self.hostname = self.hostname.strip().lower().rstrip(".")
        for vorsatz in ("https://", "http://"):
            if self.hostname.startswith(vorsatz):
                self.hostname = self.hostname[len(vorsatz) :]
        self.hostname = self.hostname.split("/")[0]
        super().save(*args, **kwargs)


class Mitgliedschaft(models.Model):
    class Rolle(models.TextChoices):
        INHABER = "inhaber", "Inhaber"
        TEAM = "team", "Team"

    benutzer = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="mitgliedschaften", on_delete=models.CASCADE)
    mandant = models.ForeignKey(Mandant, related_name="mitgliedschaften", on_delete=models.CASCADE)
    rolle = models.CharField(max_length=10, choices=Rolle.choices, default=Rolle.INHABER)

    class Meta:
        verbose_name = "Mitgliedschaft"
        verbose_name_plural = "Mitgliedschaften"
        unique_together = [("benutzer", "mandant")]

    def __str__(self):
        return f"{self.benutzer} bei {self.mandant}"
