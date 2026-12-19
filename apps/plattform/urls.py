from django.urls import path

from . import views

app_name = "plattform"
urlpatterns = [
    path("gesund/", views.gesund, name="gesund"),
    path("cron/kalender/", views.cron_kalender, name="cron_kalender"),
]
