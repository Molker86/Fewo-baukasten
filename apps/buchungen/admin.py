from django.contrib import admin

from .models import Buchung, Sperre


@admin.register(Buchung)
class BuchungAdmin(admin.ModelAdmin):
    list_display = ["nummer_lesbar", "name", "wohnung", "anreise", "abreise", "status", "gesamtpreis"]
    list_filter = ["status", "wohnung__mandant"]
    search_fields = ["nummer", "name", "email"]
    date_hierarchy = "anreise"
    readonly_fields = ["nummer", "verlauf", "erstellt", "geaendert"]


@admin.register(Sperre)
class SperreAdmin(admin.ModelAdmin):
    list_display = ["wohnung", "von", "bis", "quelle", "grund"]
    list_filter = ["quelle", "wohnung__mandant"]
