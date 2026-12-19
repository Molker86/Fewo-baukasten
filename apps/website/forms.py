from django import forms


class AnfrageForm(forms.Form):
    anreise = forms.DateField(label="Anreise", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    abreise = forms.DateField(label="Abreise", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    erwachsene = forms.TypedChoiceField(label="Erwachsene", coerce=int)
    kinder = forms.TypedChoiceField(label="Kinder", coerce=int, initial=0)
    haustier = forms.BooleanField(label="Wir bringen einen Hund mit", required=False)
    name = forms.CharField(
        label="Vor- und Nachname", max_length=120, widget=forms.TextInput(attrs={"autocomplete": "name"})
    )
    email = forms.EmailField(label="E-Mail", widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    telefon = forms.CharField(
        label="Telefon", required=False, max_length=40,
        widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
    )
    nachricht = forms.CharField(
        label="Nachricht an den Gastgeber", required=False, max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    # Für Menschen unsichtbar. Wer es ausfüllt, ist ein Bot.
    webseite = forms.CharField(label="Bitte leer lassen", required=False)

    def __init__(self, *args, wohnung, **kwargs):
        super().__init__(*args, **kwargs)
        self.wohnung = wohnung
        self.fields["erwachsene"].choices = [(n, str(n)) for n in range(1, wohnung.max_gaeste + 1)]
        self.fields["erwachsene"].initial = min(2, wohnung.max_gaeste)
        self.fields["kinder"].choices = [(n, str(n)) for n in range(0, wohnung.max_gaeste)]
        if not wohnung.haustiere_erlaubt:
            del self.fields["haustier"]

    def clean(self):
        daten = super().clean()
        anreise, abreise = daten.get("anreise"), daten.get("abreise")
        if anreise and abreise and abreise <= anreise:
            self.add_error("abreise", "Die Abreise muss nach der Anreise liegen.")
        return daten

    def buchungsdaten(self):
        d = self.cleaned_data
        return {
            "anreise": d["anreise"],
            "abreise": d["abreise"],
            "erwachsene": d["erwachsene"],
            "kinder": d.get("kinder") or 0,
            "haustier": bool(d.get("haustier")),
            "name": d["name"].strip(),
            "email": d["email"],
            "telefon": d.get("telefon", "").strip(),
            "nachricht": d.get("nachricht", "").strip(),
        }
