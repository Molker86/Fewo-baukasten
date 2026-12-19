import io

from django.core.files.base import ContentFile
from django.core.management import call_command
from PIL import Image

from apps.mandanten import design
from apps.mandanten.models import Mandant
from apps.wohnungen.models import Foto


def test_fuenfzig_layouts_alle_verschieden():
    assert len(design.LAYOUTS) == 50
    assert len({eintrag["name"] for eintrag in design.LAYOUTS}) == 50
    assert len({(eintrag["aufbau"], eintrag["stimmung"]) for eintrag in design.LAYOUTS}) == 50
    assert design.layout(1)["nr"] == 1 and design.layout(51) is None


def test_almbrief_hat_die_begruessung_schon_oben():
    assert "willkommen" not in design.abschnitte("bild-zuerst", "almbrief")
    assert "willkommen" in design.abschnitte("bild-zuerst", "gipfelblick")


def test_stil_finder_versteht_einfache_wuensche():
    vorschlaege = design.stil_finden("gemütlich, Holz, warm wie eine alte Stube")
    assert vorschlaege
    assert vorschlaege[0]["stimmung"] == "stube"


def _foto_bytes(breite, hoehe):
    bild = Image.new("RGB", (breite, hoehe), (90, 140, 200))
    exif = Image.Exif()
    exif[0x010F] = "Testkamera"  # Hersteller
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=90, exif=exif)
    return puffer.getvalue()


def test_fotos_werden_zu_webp_varianten_ohne_exif(wohnung):
    foto = Foto(wohnung=wohnung, bildtext="Balkon")
    foto.bild.save("balkon.jpg", ContentFile(_foto_bytes(1500, 1000)), save=True)
    foto.refresh_from_db()
    v = foto.varianten
    assert v["breite"] == 1500 and v["hoehe"] == 1000
    assert sorted(int(b) for b in v["groessen"]) == [640, 1280, 1500]
    assert v["lqip"].startswith("data:image/webp;base64,")
    with foto.bild.storage.open(v["groessen"]["640"]) as datei, Image.open(datei) as variante:
        assert variante.format == "WEBP"
        assert variante.size == (640, 427)
        assert not variante.getexif()
    assert foto.bild.name.startswith("originale/")
    assert v["groessen"]["640"].startswith("varianten/")


def test_neues_hintergrundbild_raeumt_alte_varianten_auf(mandant):
    mandant.hintergrund.save("a.jpg", ContentFile(_foto_bytes(800, 500)), save=True)
    alt = mandant.hintergrund_varianten["groessen"]["640"]
    speicher = mandant.hintergrund.storage
    assert speicher.exists(alt)
    mandant.hintergrund.save("b.jpg", ContentFile(_foto_bytes(900, 600)), save=True)
    assert not speicher.exists(alt)
    mandant.hintergrund = None
    mandant.save()
    assert Mandant.objects.get(pk=mandant.pk).hintergrund_varianten == {}


def test_demo_daten_lassen_sich_anlegen(db, settings):
    call_command("demo_daten", "--ohne-bilder", stdout=io.StringIO())
    demo = Mandant.objects.get(slug=settings.DEMO_SLUG)
    assert demo.wohnungen.count() == 2
    assert demo.mitgliedschaften.exists()
    call_command("demo_daten", "--neu", "--ohne-bilder", stdout=io.StringIO())
    assert Mandant.objects.filter(slug=settings.DEMO_SLUG).count() == 1


def test_vermieter_anlegen(db):
    ausgabe = io.StringIO()
    call_command("vermieter_anlegen", "Haus Bergblick", "berger@example.com", "--domain", "www.haus-bergblick.de",
                 "--passwort", "start-12345", stdout=ausgabe)
    mandant = Mandant.objects.get(slug="haus-bergblick")
    assert mandant.website_url == "https://www.haus-bergblick.de/"
    assert mandant.mitgliedschaften.get().benutzer.check_password("start-12345")
    assert "berger@example.com / start-12345" in ausgabe.getvalue()
