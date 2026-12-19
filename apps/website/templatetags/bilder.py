from django import template
from django.core.files.storage import default_storage
from django.utils.html import format_html

register = template.Library()


def _groessen(varianten):
    return sorted((int(b), n) for b, n in ((varianten or {}).get("groessen") or {}).items())


@register.simple_tag
def bild_url(varianten, breite=1280):
    groessen = _groessen(varianten)
    if not groessen:
        return ""
    for b, name in groessen:
        if b >= breite:
            return default_storage.url(name)
    return default_storage.url(groessen[-1][1])


@register.simple_tag
def bild(varianten, alt="", sizes="100vw", klasse="", lazy=True, breite=1280, fokus_x=None, fokus_y=None):
    """Responsives Bild mit srcset, festen Maßen gegen Springen und unscharfer Vorschau beim Laden."""
    groessen = _groessen(varianten)
    if not groessen:
        return ""
    srcset = ", ".join(f"{default_storage.url(name)} {b}w" for b, name in groessen)
    stil = f"background-image:url({varianten.get('lqip', '')})"
    if fokus_x is not None and fokus_y is not None:
        stil += f";object-position:{int(fokus_x)}% {int(fokus_y)}%"
    return format_html(
        '<img src="{}" srcset="{}" sizes="{}" width="{}" height="{}" alt="{}" class="{}" loading="{}" '
        'decoding="async" fetchpriority="{}" style="{}">',
        bild_url(varianten, breite),
        srcset,
        sizes,
        varianten.get("breite", ""),
        varianten.get("hoehe", ""),
        alt,
        klasse,
        "lazy" if lazy else "eager",
        "auto" if lazy else "high",
        stil,
    )
