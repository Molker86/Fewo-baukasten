from django.urls import get_script_prefix

from apps.mandanten.models import Domain

from .conftest import HOST


def test_domain_wird_aufgeraeumt(mandant):
    d = Domain.objects.create(mandant=mandant, hostname="https://WWW.Alpenblick.DE/start", primaer=False)
    assert d.hostname == "www.alpenblick.de"


def test_website_url_nutzt_die_hauptdomain(mandant):
    assert mandant.website_url == f"https://{HOST}/"


def test_ohne_domain_gilt_die_vorschau(mandant):
    mandant.domains.all().delete()
    assert mandant.website_url == "http://testserver/vorschau/alpenblick/"


def test_vorschau_setzt_den_praefix_in_alle_links(client, wohnung):
    antwort = client.get("/vorschau/alpenblick/")
    inhalt = antwort.content.decode()
    assert antwort.status_code == 200
    assert 'href="/vorschau/alpenblick/impressum/"' in inhalt
    assert '<meta name="robots" content="noindex">' in inhalt


def test_vorschau_praefix_bleibt_nicht_haengen(client, wohnung, vermieter):
    client.get("/vorschau/alpenblick/")
    assert get_script_prefix() == "/"
    antwort = client.get("/verwaltung/")
    assert antwort["Location"].startswith("/konto/login/")


def test_vorschau_kann_jedes_layout_zeigen(client, wohnung):
    inhalt = client.get("/vorschau/alpenblick/?layout=47").content.decode()
    assert 'data-aufbau="almbrief"' in inhalt
    # Auf der echten Domain zählt nur das gespeicherte Layout
    inhalt = client.get("/?layout=47", HTTP_HOST=HOST).content.decode()
    assert 'data-aufbau="almbrief"' not in inhalt


def test_vorschau_unbekannt(client, db):
    assert client.get("/vorschau/gibtsnicht/").status_code == 404


def test_robots_sperrt_die_vorschau(client, wohnung):
    assert "Disallow: /" in client.get("/vorschau/alpenblick/robots.txt").content.decode()
    assert "Allow: /" in client.get("/robots.txt", HTTP_HOST=HOST).content.decode()
