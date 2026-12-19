from django import forms
from django.contrib import admin

from apps.preise.models import Saison

from .katalog import AUSSTATTUNG
from .models import Foto, Wohnung


class WohnungForm(forms.ModelForm):
    ausstattung = forms.MultipleChoiceField(
        choices=list(AUSSTATTUNG.items()), widget=forms.CheckboxSelectMultiple, required=False
    )

    class Meta:
        model = Wohnung
        fields = "__all__"


class FotoInline(admin.TabularInline):
    model = Foto
    extra = 1
    fields = ["bild", "bildtext", "reihenfolge", "fokus_x", "fokus_y"]


class SaisonInline(admin.TabularInline):
    model = Saison
    extra = 1


@admin.register(Wohnung)
class WohnungAdmin(admin.ModelAdmin):
    form = WohnungForm
    list_display = ["name", "mandant", "ort", "max_gaeste", "grundpreis", "aktiv"]
    list_filter = ["aktiv", "mandant"]
    search_fields = ["name", "mandant__name", "ort"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [SaisonInline, FotoInline]
    readonly_fields = ["ical_token"]
