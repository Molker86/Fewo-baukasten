#!/bin/sh
# Startet die App im Container. Scaleway gibt den Port in $PORT vor.
set -e

if [ "${MIGRATE_ON_START:-0}" = "1" ]; then
  python manage.py migrate --noinput
fi

exec gunicorn config.wsgi \
  --bind "0.0.0.0:${PORT:-8080}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --threads "${GUNICORN_THREADS:-4}" \
  --timeout "${GUNICORN_TIMEOUT:-90}" \
  --forwarded-allow-ips "*" \
  --access-logfile - \
  --error-logfile -
