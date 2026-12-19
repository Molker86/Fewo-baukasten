from django import template

from apps.preise import format as f

register = template.Library()


@register.filter
def euro(wert):
    return f.euro(wert)


@register.filter
def datum_lang(tag):
    return f.datum_lang(tag) if tag else ""


@register.filter
def datum_kurz(tag):
    return f.datum_kurz(tag) if tag else ""


@register.simple_tag
def zeitraum(anreise, abreise):
    return f.zeitraum(anreise, abreise)


@register.filter
def gaeste(buchung):
    return f.gaeste_text(buchung.erwachsene, buchung.kinder, buchung.haustier)


@register.filter
def uhrzeit(zeit):
    if not zeit:
        return ""
    return f"{zeit.hour} Uhr" if not zeit.minute else f"{zeit.hour}:{zeit.minute:02d} Uhr"


@register.filter
def iso_zeit(text):
    """'2026-12-18T14:30+00:00' -> '18.12.2026, 15:30' in Ortszeit."""
    from datetime import datetime

    from django.utils import timezone

    try:
        zeit = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return text
    if timezone.is_aware(zeit):
        zeit = timezone.localtime(zeit)
    return f"{zeit:%d.%m.%Y, %H:%M}"
