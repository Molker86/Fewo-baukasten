from django.contrib import admin
from django.db import models

from .models import Fremdkalender


@admin.register(Fremdkalender)
class FremdkalenderAdmin(admin.ModelAdmin):
    list_display = ["name", "wohnung", "aktiv", "letzter_abgleich", "letzter_fehler"]
    list_filter = ["aktiv", "name"]
    formfield_overrides = {models.URLField: {"assume_scheme": "https"}}
