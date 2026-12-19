from django.urls import path

from . import views

app_name = "website"
urlpatterns = [
    path("", views.start, name="start"),
    path("wohnung/<slug:slug>/", views.wohnung, name="wohnung"),
    path("wohnung/<slug:slug>/verfuegbarkeit.json", views.verfuegbarkeit, name="verfuegbarkeit"),
    path("wohnung/<slug:slug>/preis.json", views.preis, name="preis"),
    path("wohnung/<slug:slug>/anfrage/", views.anfrage, name="anfrage"),
    path("danke/<str:nummer>/", views.danke, name="danke"),
    path("impressum/", views.rechtstext, {"art": "impressum"}, name="impressum"),
    path("datenschutz/", views.rechtstext, {"art": "datenschutz"}, name="datenschutz"),
    path("stornobedingungen/", views.rechtstext, {"art": "stornobedingungen"}, name="stornobedingungen"),
    path("robots.txt", views.robots, name="robots"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
]
