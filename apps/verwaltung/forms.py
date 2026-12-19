import re

from django import forms
from django.core.exceptions import ValidationError

from apps.kalender.models import Fremdkalender
from apps.mandanten.models import Mandant


def iban_pruefen(wert):
    iban = re.sub(r"\s+", "", wert or "").upper()
    if not iban:
        return ""
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", iban):
        raise ValidationError("Diese IBAN sieht nicht vollständig aus. Bitte prüfen Sie die Eingabe.")
    zahl = "".join(str(int(zeichen, 36)) for zeichen in iban[4:] + iban[:4])
    if int(zahl) % 97 != 1:
        raise ValidationError("Die Prüfziffer der IBAN stimmt nicht. Vermutlich ist eine Stelle vertauscht.")
    return iban


class BuchungsEinstellungenForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["autobuchung", "anzahlung_prozent", "anzahlung_frist_tage", "restzahlung_tage_vor_anreise"]
        labels = {
            "autobuchung": "Gäste dürfen sofort verbindlich buchen",
            "anzahlung_frist_tage": "Anzahlung fällig nach",
            "restzahlung_tage_vor_anreise": "Restzahlung fällig vor Anreise",
        }
        help_texts = {
            "autobuchung": "Aus: Jede Buchung kommt als Anfrage zu Ihnen, Sie sagen zu oder ab. "
                           "An: Gäste buchen sofort. Ihr Kalender muss dann immer stimmen.",
            "anzahlung_frist_tage": "Tage nach der Buchung",
            "restzahlung_tage_vor_anreise": "Tage",
        }


class BankForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["kontoinhaber", "iban", "bic", "bank"]

    def clean_iban(self):
        return iban_pruefen(self.cleaned_data.get("iban"))

    def clean_bic(self):
        return (self.cleaned_data.get("bic") or "").replace(" ", "").upper()


class KontaktForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["gastgeber", "email", "telefon", "gastgeber_satz"]
        labels = {"email": "E-Mail für Anfragen", "gastgeber_satz": "Ein persönlicher Satz für Ihre Gäste"}


class FremdkalenderForm(forms.ModelForm):
    PORTALE = ["Airbnb", "Booking.com", "FeWo-direkt", "Google Kalender", "Anderer Kalender"]
    name = forms.ChoiceField(label="Woher kommt der Kalender?", choices=[(p, p) for p in PORTALE])
    url = forms.URLField(label="Kalender-Link (iCal)", max_length=1000, assume_scheme="https")

    class Meta:
        model = Fremdkalender
        fields = ["wohnung", "name", "url"]

    def clean_url(self):
        from apps.kalender.abgleich import AbrufFehler, adresse_pruefen

        url = self.cleaned_data["url"]
        try:
            adresse_pruefen(url)
        except AbrufFehler as fehler:
            raise ValidationError(str(fehler)) from fehler
        return url

    def __init__(self, *args, mandant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["wohnung"].queryset = mandant.wohnungen.all()
        self.fields["wohnung"].empty_label = None
        if mandant.wohnungen.count() == 1:
            self.fields["wohnung"].widget = forms.HiddenInput()
            self.fields["wohnung"].initial = mandant.wohnungen.first().pk


class SperreForm(forms.Form):
    erster_tag = forms.DateField(label="Erster gesperrter Tag", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    letzter_tag = forms.DateField(label="Letzter gesperrter Tag", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    grund = forms.CharField(label="Grund, nur für Sie sichtbar", required=False, max_length=120)

    def clean(self):
        daten = super().clean()
        von, bis = daten.get("erster_tag"), daten.get("letzter_tag")
        if von and bis and bis < von:
            self.add_error("letzter_tag", "Der letzte Tag liegt vor dem ersten.")
        return daten


class HintergrundForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["hintergrund"]
        widgets = {"hintergrund": forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp,image/heic,image/heif"})}

    def clean_hintergrund(self):
        datei = self.cleaned_data.get("hintergrund")
        if datei and hasattr(datei, "size") and datei.size > 30 * 1024 * 1024:
            raise ValidationError("Das Bild ist größer als 30 MB. Bitte wählen Sie eine kleinere Datei.")
        return datei


class FokusForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["fokus_x", "fokus_y"]
        widgets = {"fokus_x": forms.HiddenInput(), "fokus_y": forms.HiddenInput()}


class WillkommenForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["willkommen"]
        labels = {"willkommen": "Begrüßung auf Ihrer Seite"}
        widgets = {"willkommen": forms.Textarea(attrs={"rows": 5})}


class FeinschliffForm(forms.ModelForm):
    class Meta:
        model = Mandant
        fields = ["bilder_stil", "folge"]
        labels = {"bilder_stil": "Bilder zeigen als", "folge": "Reihenfolge der Abschnitte"}


class StilFinderForm(forms.Form):
    wunsch = forms.CharField(
        label="Wie soll Ihre Seite wirken?",
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Zum Beispiel: gemütlich, viel Holz, für Familien mit Kindern"}),
        max_length=1000,
    )
