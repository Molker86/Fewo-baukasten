from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from apps.mandanten.models import Domain, Mandant, Mitgliedschaft
from apps.preise.models import Saison
from apps.wohnungen.models import Wohnung

HOST = "alpenblick.test"


@pytest.fixture(autouse=True)
def _umgebung(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "medien"
    settings.PLATTFORM_HOSTS = ["testserver", "localhost"]
    settings.PLATTFORM_URL = "http://testserver"
    settings.WEBSITE_URL_MUSTER = "https://{host}"
    settings.ZWEI_FAKTOR_PFLICHT = False
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def heute():
    return timezone.localdate()


@pytest.fixture
def mandant(db):
    m = Mandant.objects.create(
        name="Ferienwohnung Alpenblick", slug="alpenblick", email="vermieter@example.com", gastgeber="Familie Hartmann",
        iban="DE89370400440532013000", kontoinhaber="Familie Hartmann",
    )
    Domain.objects.create(mandant=m, hostname=HOST)
    return m


@pytest.fixture
def wohnung(mandant):
    return Wohnung.objects.create(
        mandant=mandant, name="Ferienwohnung Grünten", slug="gruenten", max_gaeste=4, grundpreis=Decimal("90"),
        personen_inklusive=2, preis_weitere_person=Decimal("15"), mindestnaechte=3, endreinigung=Decimal("60"),
        kurbeitrag_pro_nacht=Decimal("2.50"), kurbeitrag_gemeinde="Immenstadt", ort="Bühl am Alpsee",
    )


@pytest.fixture
def zweite_wohnung(mandant):
    return Wohnung.objects.create(mandant=mandant, name="Ferienwohnung Nagelfluh", slug="nagelfluh", max_gaeste=6)


@pytest.fixture
def saison(wohnung):
    """Hochsommer im nächsten Jahr: teurer, mindestens 7 Nächte, Anreise nur samstags."""
    jahr = timezone.localdate().year + 1
    return Saison.objects.create(
        wohnung=wohnung, name="Hochsommer", von=date(jahr, 7, 25), bis=date(jahr, 9, 6),
        preis_pro_nacht=Decimal("130"), mindestnaechte=7, anreisetage="5",
    )


@pytest.fixture
def vermieter(mandant):
    benutzer = get_user_model().objects.create_user(
        username="vermieter@example.com", email="vermieter@example.com", password="geheim-12345"
    )
    Mitgliedschaft.objects.create(benutzer=benutzer, mandant=mandant)
    return benutzer


@pytest.fixture
def vermieter_client(client, vermieter):
    client.force_login(vermieter)
    return client

