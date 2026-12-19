from django.urls import path

from . import views

app_name = "verwaltung"
urlpatterns = [
    path("", views.start, name="start"),
    path("buchungen/", views.buchungen, name="buchungen"),
    path("buchungen/<int:pk>/", views.buchung, name="buchung"),
    path("kalender/", views.kalender, name="kalender"),
    path("website/", views.website, name="website"),
    path("einstellungen/", views.einstellungen, name="einstellungen"),
    path("wechseln/<slug:slug>/", views.wechseln, name="wechseln"),
]
