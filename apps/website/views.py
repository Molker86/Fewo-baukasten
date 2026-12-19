from datetime import date, timedelta

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from apps.buchungen.dienste import BuchungsFehler, anfrage_anlegen
from apps.buchungen.models import Buchung
from apps.buchungen.verfuegbarkeit import belegte_naechte, ist_frei
from apps.mandanten import design
from apps.mandanten.models import Mandant
from apps.preise.format import euro
from apps.preise.rechner import angebot_berechnen, preisliste
from apps.wohnungen.models import Wohnung

from .forms import AnfrageForm
from .inhalte import fragen_fuer, strukturierte_daten
from .templatetags.bilder import bild_url

ANFRAGEN_PRO_STUNDE = 10


def _datum(text):
    try:
        return date.fromisoformat(text or "")
    except ValueError:
        return None


def _zahl(text, standard=0):
    try:
        return max(0, int(text))
    except (TypeError, ValueError):
        return standard


def _design(request, mandant):
    """Design des Mandanten. In der Vorschau lässt sich jedes Layout per ?layout=Nr ansehen."""
    d = {"stimmung": mandant.stimmung, "aufbau": mandant.aufbau, "bilder_stil": mandant.bilder_stil,
         "folge": mandant.folge}
    nr = request.GET.get("layout", "")
    if request.ist_vorschau and nr.isdigit() and design.layout(int(nr)):
        layout = design.layout(int(nr))
        d.update({schluessel: layout[schluessel] for schluessel in d})
    d["layout"] = design.layout_fuer(d["aufbau"], d["stimmung"])
    d["abschnitte"] = design.abschnitte(d["folge"], d["aufbau"])
    d["schriften"] = design.STIMMUNGEN[d["stimmung"]]["schriften"]
    return d


def _wohnung_holen(request, slug):
    return get_object_or_404(
        Wohnung.objects.select_related("mandant").prefetch_related("fotos", "saisons"),
        mandant=request.mandant, slug=slug, aktiv=True,
    )


def _mehrere_wohnungen(mandant):
    return mandant.wohnungen.filter(aktiv=True).count() > 1


def _hero(mandant, fotos):
    """Großes Bild oben: das eigene Hintergrundbild des Vermieters, sonst das erste Foto."""
    if mandant.hintergrund_varianten.get("groessen"):
        return mandant.hintergrund_varianten, (mandant.fokus_x, mandant.fokus_y), mandant.name, fotos
    if fotos:
        erstes = fotos[0]
        return erstes.varianten, (erstes.fokus_x, erstes.fokus_y), erstes.bildtext, fotos[1:]
    return {}, (50, 50), "", []


# Abschnitte, die oben im Kopf verlinkt werden, in dieser Reihenfolge
NAVIGATION = [("bilder", "Bilder"), ("lage", "Lage"), ("fragen", "Gut zu wissen")]


def start(request):
    wohnungen = list(
        request.mandant.wohnungen.filter(aktiv=True).select_related("mandant").prefetch_related("fotos", "saisons")
    )
    if len(wohnungen) == 1:
        return _wohnung_seite(request, wohnungen[0])
    mandant = request.mandant
    fotos = [f for w in wohnungen for f in w.fotos.all()]
    hero, fokus, hero_text, weitere = _hero(mandant, fotos)
    orte = [w.ort for w in wohnungen if w.ort]
    return render(request, "website/uebersicht.html", {
        "mandant": mandant,
        "wohnungen": wohnungen,
        "mehrere_wohnungen": len(wohnungen) > 1,
        "d": _design(request, mandant),
        "hero": hero,
        "hero_text": hero_text or mandant.name,
        "fokus": fokus,
        "mosaik_fotos": weitere[:2],
        "ort": orte[0] if orte else "",
        "ab_preis": min((w.ab_preis for w in wohnungen), default=None),
        "kanonisch": request.build_absolute_uri(reverse("website:start")),
    })


def wohnung(request, slug):
    w = _wohnung_holen(request, slug)
    if not _mehrere_wohnungen(request.mandant):
        # Bei nur einer Wohnung ist die Startseite die Wohnungsseite. Eine Adresse, kein doppelter Inhalt.
        ziel = reverse("website:start")
        if request.META.get("QUERY_STRING"):
            ziel += "?" + request.META["QUERY_STRING"]
        return redirect(ziel, permanent=True)
    return _wohnung_seite(request, w)


def _wohnung_seite(request, wohnung, formular=None, status=200):
    mandant = request.mandant
    d = _design(request, mandant)
    fotos = list(wohnung.fotos.all())
    hero, fokus, hero_text, weitere = _hero(mandant, fotos)
    mehrere = _mehrere_wohnungen(mandant)
    vorhanden = {"bilder": bool(fotos), "lage": bool(wohnung.lage or wohnung.anschrift), "fragen": True}
    if formular is None:
        initial = {}
        for feld in ("anreise", "abreise"):
            if _datum(request.GET.get(feld)):
                initial[feld] = _datum(request.GET.get(feld))
        if request.GET.get("erwachsene", "").isdigit():
            initial["erwachsene"] = int(request.GET["erwachsene"])
        formular = AnfrageForm(wohnung=wohnung, initial=initial)
    url = request.build_absolute_uri(
        reverse("website:wohnung", args=[wohnung.slug]) if mehrere else reverse("website:start")
    )
    bilder = [request.build_absolute_uri(bild_url(f.varianten, 1920)) for f in fotos if f.varianten]
    kontext = {
        "mandant": mandant,
        "wohnung": wohnung,
        "fotos": fotos,
        "d": d,
        "form": formular,
        "hero": hero,
        "hero_text": hero_text or f"{wohnung.name}, {wohnung.ort}",
        "fokus": fokus,
        "mosaik_fotos": weitere[:2],
        "preisliste": preisliste(wohnung),
        "mehrere_wohnungen": mehrere,
        "nav": [(anker, text) for anker, text in NAVIGATION if anker in d["abschnitte"] and vorhanden[anker]],
        "fragen": fragen_fuer(wohnung),
        "json_ld": mark_safe(strukturierte_daten(mandant, wohnung, url, bilder)),
        "kanonisch": url,
        "og_bild": request.build_absolute_uri(bild_url(hero, 1280)) if hero else "",
    }
    return render(request, "website/wohnung.html", kontext, status=status)


def verfuegbarkeit(request, slug):
    w = _wohnung_holen(request, slug)
    heute = timezone.localdate()
    bis = heute + timedelta(days=settings.BUCHUNGSHORIZONT_TAGE)
    antwort = JsonResponse({
        "heute": heute.isoformat(),
        "bis": bis.isoformat(),
        "min": w.mindestnaechte,
        "belegt": sorted(t.isoformat() for t in belegte_naechte(w, heute, bis)),
        "saisons": [
            {
                "name": s.name,
                "von": s.von.isoformat(),
                "bis": s.bis.isoformat(),
                "dauer": s.dauer,
                "min": s.mindestnaechte or w.mindestnaechte,
                "anreisetage": s.anreisetage_liste,
                "preis": euro(s.preis_pro_nacht),
            }
            for s in w.saisons.all()
            if s.bis >= heute
        ],
    })
    antwort["Cache-Control"] = "public, max-age=60"
    return antwort


def preis(request, slug):
    w = _wohnung_holen(request, slug)
    anreise, abreise = _datum(request.GET.get("anreise")), _datum(request.GET.get("abreise"))
    angebot = angebot_berechnen(
        w, anreise, abreise,
        erwachsene=_zahl(request.GET.get("erwachsene"), 2),
        kinder=_zahl(request.GET.get("kinder"), 0),
        haustier=request.GET.get("haustier") in ("1", "on", "true"),
    )
    if anreise and abreise and abreise > anreise and not ist_frei(w, anreise, abreise):
        angebot.fehler.insert(0, "In diesem Zeitraum ist die Wohnung schon belegt.")
    return JsonResponse(angebot.als_dict())


def _zu_viele_anfragen(request):
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")
    schluessel = f"anfragen:{ip}"
    anzahl = cache.get(schluessel, 0)
    if anzahl >= ANFRAGEN_PRO_STUNDE:
        return True
    cache.set(schluessel, anzahl + 1, 3600)
    return False


@require_POST
def anfrage(request, slug):
    w = _wohnung_holen(request, slug)
    formular = AnfrageForm(request.POST, wohnung=w)
    if _zu_viele_anfragen(request):
        formular.is_valid()
        formular.add_error(None, "Es kamen gerade sehr viele Anfragen von Ihrem Anschluss. Bitte versuchen Sie es später noch einmal.")
        return _wohnung_seite(request, w, formular=formular, status=429)
    if not formular.is_valid():
        return _wohnung_seite(request, w, formular=formular, status=400)
    if formular.cleaned_data.get("webseite"):
        return redirect("website:danke", nummer="eingang")
    try:
        buchung = anfrage_anlegen(w, **formular.buchungsdaten())
    except BuchungsFehler as fehler:
        for meldung in fehler.meldungen:
            formular.add_error(None, meldung)
        return _wohnung_seite(request, w, formular=formular, status=400)
    request.session["buchungen"] = [*request.session.get("buchungen", []), buchung.pk][-10:]
    return redirect("website:danke", nummer=buchung.nummer)


def danke(request, nummer):
    buchung = (
        Buchung.objects.filter(nummer=nummer, wohnung__mandant=request.mandant).select_related("wohnung").first()
    )
    if buchung and buchung.pk not in request.session.get("buchungen", []):
        buchung = None
    return render(request, "website/danke.html", {
        "mandant": request.mandant, "buchung": buchung, "d": _design(request, request.mandant),
        "mehrere_wohnungen": _mehrere_wohnungen(request.mandant),
    })


TITEL = {"impressum": "Impressum", "datenschutz": "Datenschutz", "stornobedingungen": "Stornobedingungen"}


def rechtstext(request, art):
    return render(request, "website/rechtstext.html", {
        "mandant": request.mandant, "titel": TITEL[art], "text": getattr(request.mandant, art),
        "d": _design(request, request.mandant), "mehrere_wohnungen": _mehrere_wohnungen(request.mandant),
    })


def robots(request):
    if request.ist_vorschau:
        return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
    karte = request.build_absolute_uri(reverse("website:sitemap"))
    return HttpResponse(f"User-agent: *\nAllow: /\nSitemap: {karte}\n", content_type="text/plain")


def sitemap(request):
    wohnungen = request.mandant.wohnungen.filter(aktiv=True)
    adressen = [request.build_absolute_uri(reverse("website:start"))]
    if wohnungen.count() > 1:
        adressen += [request.build_absolute_uri(reverse("website:wohnung", args=[w.slug])) for w in wohnungen]
    adressen += [request.build_absolute_uri(reverse(f"website:{art}")) for art in TITEL]
    eintraege = "".join(f"<url><loc>{a}</loc></url>" for a in adressen)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{eintraege}</urlset>'
    return HttpResponse(xml, content_type="application/xml")


def styleguide(request):
    """Alle Stimmungen und 50 Layouts auf einer Seite. Mit Demo-Wohnung zum Vorführen."""
    demo = Mandant.objects.filter(slug=settings.DEMO_SLUG).first()
    gruppen = []
    for schluessel, aufbau in design.AUFBAUTEN.items():
        layouts = []
        for layout in design.LAYOUTS:
            if layout["aufbau"] == schluessel:
                stimmung = design.STIMMUNGEN[layout["stimmung"]]
                layouts.append({**layout, "farben": stimmung["farben"], "stimmung_name": stimmung["name"],
                                "bilder_name": design.BILDER_STILE[layout["bilder_stil"]]["name"],
                                "folge_name": design.FOLGEN[layout["folge"]]["name"]})
        gruppen.append({"schluessel": schluessel, **aufbau, "layouts": layouts})
    return render(request, "plattform/styleguide.html", {
        "gruppen": gruppen, "stimmungen": design.STIMMUNGEN, "demo": demo,
    })
