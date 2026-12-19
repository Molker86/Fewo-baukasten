import hmac
import json

from django.conf import settings
from django.db import connection
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt

from apps.kalender.abgleich import alle_abgleichen
from apps.mandanten.models import Mandant


def startseite(request):
    if request.user.is_authenticated:
        return redirect("verwaltung:start")
    demo = Mandant.objects.filter(slug=settings.DEMO_SLUG).first()
    return render(request, "plattform/startseite.html", {"demo": demo})


def gesund(request):
    """Für Erreichbarkeits-Checks und zum Warmhalten des Containers per CRON."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


def _token_ok(request):
    if not settings.CRON_TOKEN:
        return False
    token = request.headers.get("X-Cron-Token") or request.GET.get("token", "")
    if not token and request.body:
        try:
            token = str(json.loads(request.body).get("token", ""))
        except (ValueError, AttributeError):
            token = ""
    return hmac.compare_digest(token.encode(), settings.CRON_TOKEN.encode())


@csrf_exempt
def cron_kalender(request):
    if request.method != "POST":
        return HttpResponse(status=405)
    if not _token_ok(request):
        return HttpResponseForbidden("Falscher oder fehlender Token")
    return JsonResponse(alle_abgleichen())
