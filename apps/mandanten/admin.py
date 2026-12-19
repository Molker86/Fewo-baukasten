from django.contrib import admin

from .models import Domain, Mandant, Mitgliedschaft


class DomainInline(admin.TabularInline):
    model = Domain
    extra = 0


class MitgliedschaftInline(admin.TabularInline):
    model = Mitgliedschaft
    extra = 0
    autocomplete_fields = ["benutzer"]


@admin.register(Mandant)
class MandantAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "gastgeber", "email", "autobuchung", "aktiv"]
    list_filter = ["aktiv", "autobuchung", "stimmung", "aufbau"]
    search_fields = ["name", "slug", "gastgeber", "email"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [DomainInline, MitgliedschaftInline]
    fieldsets = [
        (None, {"fields": ["name", "slug", "aktiv"]}),
        ("Gastgeber", {"fields": ["gastgeber", "gastgeber_satz", "email", "telefon", "anschrift"]}),
        ("Buchung und Zahlung", {"fields": [
            "autobuchung", "anzahlung_prozent", "anzahlung_frist_tage", "restzahlung_tage_vor_anreise",
            "kontoinhaber", "iban", "bic", "bank",
        ]}),
        ("Website", {"fields": [
            "stimmung", "aufbau", "bilder_stil", "folge", "hintergrund", "fokus_x", "fokus_y", "willkommen",
            "stil_wunsch",
        ]}),
        ("Rechtliches", {"fields": ["impressum", "datenschutz", "stornobedingungen", "registrierungsnummer"]}),
    ]


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ["hostname", "mandant", "primaer", "status", "geprueft"]
    list_filter = ["status"]
    search_fields = ["hostname", "mandant__name"]
