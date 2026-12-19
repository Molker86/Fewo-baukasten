# FeWo-Baukasten: ein Container für alle Vermieter-Websites, die Verwaltung und die Plattform.
# Läuft auf Scaleway Serverless Containers (linux/amd64) und lokal mit docker compose.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080 \
    STATIC_MANIFEST=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Statische Dateien mit Hash im Namen und vorkomprimiert (WhiteNoise liefert sie mit langem Cache aus)
RUN SECRET_KEY=nur-zum-bauen python manage.py collectstatic --noinput \
    && useradd --system --uid 10001 --home /app fewo \
    && mkdir -p /app/media \
    && chown -R fewo /app/media

USER fewo
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/plattform/gesund/', timeout=4)"
CMD ["sh", "scripts/start.sh"]
