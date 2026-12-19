from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.mandanten.models import Mandant


def erlaubte_mandanten(benutzer):
    if benutzer.is_superuser:
        return Mandant.objects.all()
    return Mandant.objects.filter(mitgliedschaften__benutzer=benutzer)


def aktueller_mandant(request):
    erlaubt = erlaubte_mandanten(request.user)
    slug = request.session.get("mandant")
    mandant = erlaubt.filter(slug=slug).first() if slug else None
    return mandant or erlaubt.order_by("name").first()


def hat_zweiten_faktor(benutzer):
    from allauth.mfa.models import Authenticator

    return Authenticator.objects.filter(user=benutzer).exclude(type=Authenticator.Type.RECOVERY_CODES).exists()


def vermieter_bereich(ansicht):
    @login_required
    @wraps(ansicht)
    def huelle(request, *args, **kwargs):
        if settings.ZWEI_FAKTOR_PFLICHT and not hat_zweiten_faktor(request.user):
            messages.info(request, "Bitte richten Sie zuerst die Anmeldung in zwei Schritten ein. Das dauert zwei Minuten.")
            return redirect("mfa_index")
        mandant = aktueller_mandant(request)
        if mandant is None:
            return render(request, "verwaltung/kein_zugang.html", status=403)
        request.vm = mandant
        erlaubt = erlaubte_mandanten(request.user)
        request.vm_liste = list(erlaubt.order_by("name")[:50]) if erlaubt.count() > 1 else []
        return ansicht(request, *args, **kwargs)

    return huelle
