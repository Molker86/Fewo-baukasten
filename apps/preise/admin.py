from django.contrib import admin

from .models import Saison


@admin.register(Saison)
class SaisonAdmin(admin.ModelAdmin):
    list_display = ["name", "wohnung", "von", "bis", "preis_pro_nacht", "mindestnaechte", "anreisetage"]
    list_filter = ["wohnung__mandant"]
