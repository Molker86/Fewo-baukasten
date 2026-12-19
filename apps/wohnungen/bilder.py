"""Bildaufbereitung: aus jedem Upload werden scharfe WebP-Varianten in mehreren Breiten.

Das Original bleibt unverändert und privat. Die Varianten sind gedreht, ohne GPS- und Kameradaten
und in einer Qualität, bei der man keinen Unterschied sieht. Dazu kommt ein winziges Vorschaubild,
das während des Ladens als unscharfer Hintergrund dient.
"""

import base64
import io
import logging

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover - ohne HEIC-Unterstützung geht der Rest trotzdem
    pass

log = logging.getLogger(__name__)
FOTO_BREITEN = (640, 1280, 1920, 2560)
QUALITAET = 82


def _als_rgb(bild):
    if bild.mode in ("RGBA", "LA") or (bild.mode == "P" and "transparency" in bild.info):
        grund = Image.new("RGB", bild.size, (255, 255, 255))
        grund.paste(bild.convert("RGBA"), mask=bild.convert("RGBA").split()[-1])
        return grund
    return bild.convert("RGB") if bild.mode != "RGB" else bild


def varianten_erzeugen(datei, breiten, basis, storage):
    datei.open("rb")
    try:
        with Image.open(datei) as geladen:
            bild = _als_rgb(ImageOps.exif_transpose(geladen))
            breite, hoehe = bild.size
            groessen = {}
            for ziel in sorted(breiten):
                ziel_breite = min(ziel, breite)
                if str(ziel_breite) in groessen:
                    break
                kopie = bild
                if ziel_breite != breite:
                    kopie = bild.resize((ziel_breite, round(hoehe * ziel_breite / breite)), Image.Resampling.LANCZOS)
                puffer = io.BytesIO()
                kopie.save(puffer, "WEBP", quality=QUALITAET, method=6)
                groessen[str(ziel_breite)] = storage.save(f"{basis}-{ziel_breite}.webp", ContentFile(puffer.getvalue()))
                if ziel_breite == breite:
                    break
            mini = bild.copy()
            mini.thumbnail((24, 24))
            puffer = io.BytesIO()
            mini.save(puffer, "WEBP", quality=50)
    finally:
        datei.close()
    return {
        "quelle": datei.name,
        "breite": breite,
        "hoehe": hoehe,
        "groessen": groessen,
        "lqip": "data:image/webp;base64," + base64.b64encode(puffer.getvalue()).decode(),
    }


def _alte_loeschen(varianten, storage):
    for name in (varianten or {}).get("groessen", {}).values():
        try:
            storage.delete(name)
        except Exception:  # pragma: no cover - Aufräumen darf nie den Upload verhindern
            log.warning("Alte Bildvariante %s konnte nicht gelöscht werden", name)


def varianten_aktualisieren(instanz, feld, varianten_feld, breiten=FOTO_BREITEN):
    """Erzeugt Varianten, wenn sich das Bild geändert hat. Speichert nur das Varianten-Feld."""
    datei = getattr(instanz, feld)
    aktuell = getattr(instanz, varianten_feld) or {}
    if not datei:
        if aktuell:
            _alte_loeschen(aktuell, getattr(type(instanz), feld).field.storage)
            setattr(instanz, varianten_feld, {})
            type(instanz).objects.filter(pk=instanz.pk).update(**{varianten_feld: {}})
        return
    if aktuell.get("quelle") == datei.name:
        return
    basis = datei.name.replace("originale/", "varianten/", 1).rsplit(".", 1)[0]
    neu = varianten_erzeugen(datei, breiten, basis, datei.storage)
    _alte_loeschen(aktuell, datei.storage)
    setattr(instanz, varianten_feld, neu)
    type(instanz).objects.filter(pk=instanz.pk).update(**{varianten_feld: neu})
