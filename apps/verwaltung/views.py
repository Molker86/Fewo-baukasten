import calendar
from datetime import date, timedelta

from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.buchungen import dienste
from apps.buchungen.models import Buchung, Sperre
from apps.kalender.abgleich import abgleichen
from apps.kalender.models import Fremdkalender
from apps.mandanten import design
from apps.preise.format import MONATE, euro

from .forms import (
    BankForm,
    BuchungsEinstellungenForm,
    FeinschliffForm,
    FokusForm,
    FremdkalenderForm,
    HintergrundForm,
    KontaktForm,
    SperreForm,
    StilFinderForm,
    WillkommenForm,
)
from .zugang import erlaubte_mandanten, hat_zweiten_faktor, vermieter_bereich


def _buchungen(request):
    return Buchung.objects.filter(wohnung__mandant=request.vm).select_related("wohnung")


def _gruss():
    stunde = timezone.localtime().hour
    if stunde < 11:
        return "Guten Morgen"
    if stunde < 18:
        return "Guten Tag"
    return "Guten Abend"


@vermieter_bereich
def start(request):
    heute = timezone.localdate()
    alle = _buchungen(request)
    bestaetigt = alle.filter(status=Buchung.Status.BESTAETIGT)
    return render(request, "verwaltung/start.html", {
        "gruss": _gruss(),
        "offene": alle.filter(status=Buchung.Status.ANGEFRAGT).order_by("erstellt"),
        "naechste": bestaetigt.filter(anreise__gte=heute).order_by("anreise")[:5],
        "anreisen_heute": bestaetigt.filter(anreise=heute),
        "abreisen_heute": bestaetigt.filter(abreise=heute),
        "im_haus": bestaetigt.filter(anreise__lt=heute, abreise__gt=heute).order_by("abreise"),
        "kalender_fehler": Fremdkalender.objects.filter(wohnung__mandant=request.vm, aktiv=True).exclude(letzter_fehler=""),
        "ohne_zweiten_faktor": not hat_zweiten_faktor(request.user),
        "heute": heute,
        "bereich": "start",
    })


@vermieter_bereich
def buchungen(request):
    heute = timezone.localdate()
    ansicht = request.GET.get("zeige", "kommend")
    alle = _buchungen(request)
    filter_ = {
        "offen": alle.filter(status=Buchung.Status.ANGEFRAGT).order_by("anreise"),
        "kommend": alle.filter(status=Buchung.Status.BESTAETIGT, abreise__gte=heute).order_by("anreise"),
        "vergangen": alle.filter(status=Buchung.Status.BESTAETIGT, abreise__lt=heute).order_by("-anreise"),
        "abgesagt": alle.filter(status__in=[Buchung.Status.ABGESAGT, Buchung.Status.STORNIERT]).order_by("-anreise"),
    }
    if ansicht not in filter_:
        ansicht = "kommend"
    liste = filter_[ansicht]
    suche = request.GET.get("q", "").strip()
    if suche:
        liste = liste.filter(Q(name__icontains=suche) | Q(email__icontains=suche) | Q(nummer__icontains=suche.replace("-", "")))
    reiter = [
        ("offen", "Offene Anfragen", filter_["offen"].count()),
        ("kommend", "Kommende", None),
        ("vergangen", "Vergangene", None),
        ("abgesagt", "Abgesagt", None),
    ]
    return render(request, "verwaltung/buchungen.html", {
        "liste": liste[:200], "ansicht": ansicht, "reiter": reiter, "suche": suche, "bereich": "buchungen",
    })


@vermieter_bereich
def buchung(request, pk):
    b = get_object_or_404(_buchungen(request), pk=pk)
    if request.method == "POST":
        aktion = request.POST.get("aktion")
        zurueck = request.POST.get("weiter") or reverse("verwaltung:buchung", args=[b.pk])
        if not zurueck.startswith("/verwaltung/"):
            zurueck = reverse("verwaltung:buchung", args=[b.pk])
        try:
            if aktion == "annehmen":
                dienste.annehmen(b, request.user)
                messages.success(request, f"Zugesagt. {b.name} bekommt die Bestätigung mit den Zahlungsdaten.")
            elif aktion == "absagen":
                dienste.absagen(b, request.user, request.POST.get("nachricht", "").strip())
                messages.success(request, f"Abgesagt. {b.name} bekommt eine freundliche Nachricht.")
            elif aktion == "stornieren":
                dienste.stornieren(b, request.user, request.POST.get("nachricht", "").strip())
                messages.success(request, "Storniert. Die Tage sind wieder frei.")
            elif aktion in ("anzahlung", "rest"):
                erhalten = request.POST.get("erhalten") == "1"
                dienste.zahlung_setzen(b, aktion, erhalten, request.user)
                messages.success(request, "Gespeichert.")
            else:
                raise Http404
        except dienste.BuchungsFehler as fehler:
            for meldung in fehler.meldungen:
                messages.error(request, meldung)
        return redirect(zurueck)
    posten = [{"text": p["text"], "betrag": euro(p["betrag"])} for p in b.preis_posten]
    from apps.buchungen.verfuegbarkeit import ueberschneidungen

    konflikte = ueberschneidungen(b.wohnung, b.anreise, b.abreise, ausser_buchung=b.pk) if b.offen else []
    return render(request, "verwaltung/buchung.html", {
        "b": b, "posten": posten, "konflikte": konflikte, "bereich": "buchungen",
    })


def _monat(text):
    try:
        jahr, monat = (int(t) for t in text.split("-"))
        return date(jahr, monat, 1)
    except (ValueError, AttributeError):
        heute = timezone.localdate()
        return date(heute.year, heute.month, 1)


@vermieter_bereich
def kalender(request):
    wohnungen = list(request.vm.wohnungen.all())
    if not wohnungen:
        return render(request, "verwaltung/leer.html", {"bereich": "kalender"})
    gewaehlt = next((w for w in wohnungen if str(w.pk) == request.GET.get("wohnung", request.POST.get("wohnung"))), wohnungen[0])
    erster = _monat(request.GET.get("monat", request.POST.get("monat", "")))
    form = SperreForm()

    if request.method == "POST":
        if request.POST.get("aktion") == "freigeben":
            sperre = get_object_or_404(Sperre, pk=request.POST.get("sperre"), wohnung=gewaehlt, quelle=Sperre.Quelle.VERMIETER)
            sperre.delete()
            messages.success(request, "Freigegeben. Die Tage sind wieder buchbar.")
            return redirect(f"{reverse('verwaltung:kalender')}?wohnung={gewaehlt.pk}&monat={erster:%Y-%m}")
        form = SperreForm(request.POST)
        if form.is_valid():
            von = form.cleaned_data["erster_tag"]
            bis = form.cleaned_data["letzter_tag"] + timedelta(days=1)
            Sperre.objects.create(wohnung=gewaehlt, von=von, bis=bis, grund=form.cleaned_data["grund"])
            messages.success(request, "Gesperrt. Auf der Website und in den Portalen sind die Tage nicht mehr buchbar.")
            return redirect(f"{reverse('verwaltung:kalender')}?wohnung={gewaehlt.pk}&monat={von:%Y-%m}")

    tage_im_monat = calendar.monthrange(erster.year, erster.month)[1]
    letzter = erster + timedelta(days=tage_im_monat)
    belegung = {}
    for b in gewaehlt.buchungen.filter(status__in=[Buchung.Status.BESTAETIGT, Buchung.Status.ANGEFRAGT], anreise__lt=letzter, abreise__gt=erster):
        tag = max(b.anreise, erster)
        while tag < min(b.abreise, letzter):
            eintrag = belegung.setdefault(tag, {})
            if b.status == Buchung.Status.BESTAETIGT:
                eintrag["buchung"] = b
            else:
                eintrag.setdefault("anfragen", []).append(b)
            tag += timedelta(days=1)
    for s in gewaehlt.sperren.filter(von__lt=letzter, bis__gt=erster).select_related("fremdkalender"):
        tag = max(s.von, erster)
        while tag < min(s.bis, letzter):
            belegung.setdefault(tag, {})["sperre"] = s
            tag += timedelta(days=1)

    heute = timezone.localdate()
    wochen = []
    for woche in calendar.Calendar(firstweekday=0).monthdatescalendar(erster.year, erster.month):
        zeile = []
        for tag in woche:
            if tag.month != erster.month:
                zeile.append(None)
                continue
            info = belegung.get(tag, {})
            if "buchung" in info:
                art = "gebucht"
            elif "sperre" in info:
                art = "portal" if info["sperre"].fremdkalender_id else "gesperrt"
            elif info.get("anfragen"):
                art = "angefragt"
            else:
                art = "frei"
            zeile.append({"tag": tag, "art": art, "info": info, "vergangen": tag < heute, "heute": tag == heute,
                          "anreise": "buchung" in info and info["buchung"].anreise == tag})
        wochen.append(zeile)

    vorher = (erster - timedelta(days=1)).replace(day=1)
    sperren = gewaehlt.sperren.filter(quelle=Sperre.Quelle.VERMIETER, bis__gte=heute).order_by("von")
    return render(request, "verwaltung/kalender.html", {
        "wohnungen": wohnungen, "gewaehlt": gewaehlt, "wochen": wochen, "monat_name": f"{MONATE[erster.month - 1]} {erster.year}",
        "monat": f"{erster:%Y-%m}", "vorher": f"{vorher:%Y-%m}", "nachher": f"{letzter:%Y-%m}", "form": form,
        "sperren": sperren, "wochentage": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], "bereich": "kalender",
    })


@vermieter_bereich
def website(request):
    m = request.vm
    vorschlaege = None
    stil_form = StilFinderForm(initial={"wunsch": m.stil_wunsch})
    hintergrund_form = HintergrundForm(instance=m)
    willkommen_form = WillkommenForm(instance=m)
    feinschliff_form = FeinschliffForm(instance=m)

    if request.method == "POST":
        formular = request.POST.get("formular")
        if formular == "layout":
            layout = design.layout(int(request.POST.get("nr", "0") or 0))
            if layout:
                for schluessel in ("stimmung", "aufbau", "bilder_stil", "folge"):
                    setattr(m, schluessel, layout[schluessel])
                m.save(update_fields=["stimmung", "aufbau", "bilder_stil", "folge"])
                messages.success(request, f"Layout {layout['name']} ist jetzt auf Ihrer Seite.")
            return redirect("verwaltung:website")
        if formular == "stil":
            stil_form = StilFinderForm(request.POST)
            if stil_form.is_valid():
                m.stil_wunsch = stil_form.cleaned_data["wunsch"]
                m.save(update_fields=["stil_wunsch"])
                vorschlaege = design.stil_finden(m.stil_wunsch)
        if formular == "hintergrund":
            hintergrund_form = HintergrundForm(request.POST, request.FILES, instance=m)
            if hintergrund_form.is_valid():
                if not request.FILES.get("hintergrund"):
                    messages.error(request, "Bitte wählen Sie zuerst ein Bild aus.")
                else:
                    m = hintergrund_form.save(commit=False)
                    m.fokus_x = m.fokus_y = 50
                    m.save()
                    messages.success(request, "Ihr Hintergrundbild ist gesetzt. Tippen Sie jetzt auf das Wichtigste im Bild.")
                return redirect(f"{reverse('verwaltung:website')}#hintergrund")
        if formular == "hintergrund_entfernen":
            m.hintergrund = None
            m.save()
            messages.success(request, "Das Hintergrundbild ist entfernt. Ihre Seite zeigt jetzt das erste Foto.")
            return redirect(f"{reverse('verwaltung:website')}#hintergrund")
        if formular == "fokus":
            fokus_form = FokusForm(request.POST, instance=m)
            if fokus_form.is_valid():
                fokus_form.save()
                messages.success(request, "Der Bildausschnitt ist gespeichert.")
            return redirect(f"{reverse('verwaltung:website')}#hintergrund")
        if formular == "willkommen":
            willkommen_form = WillkommenForm(request.POST, instance=m)
            if willkommen_form.is_valid():
                willkommen_form.save()
                messages.success(request, "Die Begrüßung ist gespeichert.")
                return redirect(f"{reverse('verwaltung:website')}#begruessung")
        if formular == "feinschliff":
            feinschliff_form = FeinschliffForm(request.POST, instance=m)
            if feinschliff_form.is_valid():
                feinschliff_form.save()
                messages.success(request, "Gespeichert.")
                return redirect(f"{reverse('verwaltung:website')}#feinschliff")

    aktuell = m.layout
    karten = []
    for layout in design.LAYOUTS:
        stimmung = design.STIMMUNGEN[layout["stimmung"]]
        karten.append({**layout, "farben": stimmung["farben"], "stimmung_name": stimmung["name"],
                       "aufbau_name": design.AUFBAUTEN[layout["aufbau"]]["name"],
                       "aktiv": aktuell and layout["nr"] == aktuell["nr"]})
    return render(request, "verwaltung/website.html", {
        "m": m, "karten": karten, "aktuell": aktuell, "vorschlaege": vorschlaege, "stil_form": stil_form,
        "hintergrund_form": hintergrund_form, "willkommen_form": willkommen_form, "feinschliff_form": feinschliff_form,
        "aufbauten": design.AUFBAUTEN, "bereich": "website",
    })


@vermieter_bereich
def einstellungen(request):
    m = request.vm
    formulare = {
        "buchung": BuchungsEinstellungenForm(instance=m),
        "bank": BankForm(instance=m),
        "kontakt": KontaktForm(instance=m),
    }
    fremd_form = FremdkalenderForm(mandant=m)
    if request.method == "POST":
        art = request.POST.get("formular")
        if art in formulare:
            klasse = type(formulare[art])
            formulare[art] = klasse(request.POST, instance=m)
            if formulare[art].is_valid():
                formulare[art].save()
                messages.success(request, "Gespeichert.")
                return redirect(f"{reverse('verwaltung:einstellungen')}#{art}")
        elif art == "fremd_neu":
            fremd_form = FremdkalenderForm(request.POST, mandant=m)
            if fremd_form.is_valid():
                fk = fremd_form.save()
                ergebnis = abgleichen(fk)
                if ergebnis >= 0:
                    messages.success(request, f"Verbunden. {ergebnis} belegte Zeiträume aus {fk.name} übernommen.")
                else:
                    messages.error(request, f"Gespeichert, aber der Abgleich hat nicht geklappt: {fk.letzter_fehler}")
                return redirect(f"{reverse('verwaltung:einstellungen')}#kalender")
        elif art in ("fremd_loeschen", "fremd_abgleich"):
            fk = get_object_or_404(Fremdkalender, pk=request.POST.get("fremdkalender"), wohnung__mandant=m)
            if art == "fremd_loeschen":
                fk.delete()
                messages.success(request, "Der Kalender ist entfernt, seine Sperren auch.")
            else:
                ergebnis = abgleichen(fk)
                if ergebnis >= 0:
                    messages.success(request, f"Abgeglichen: {ergebnis} belegte Zeiträume aus {fk.name}.")
                else:
                    messages.error(request, fk.letzter_fehler)
            return redirect(f"{reverse('verwaltung:einstellungen')}#kalender")
    wohnungen = [
        {"w": w, "export": request.build_absolute_uri(reverse("ical_export", args=[w.ical_token])),
         "fremd": list(w.fremdkalender.all())}
        for w in m.wohnungen.all()
    ]
    return render(request, "verwaltung/einstellungen.html", {
        "f": formulare, "fremd_form": fremd_form, "wohnungen": wohnungen, "bereich": "einstellungen",
    })


@vermieter_bereich
@require_POST
def wechseln(request, slug):
    mandant = get_object_or_404(erlaubte_mandanten(request.user), slug=slug)
    request.session["mandant"] = mandant.slug
    return redirect("verwaltung:start")
