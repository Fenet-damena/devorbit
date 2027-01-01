#!/bin/sh
# Update the database tables, then start the API.
set -e
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2 \
  --worker-class gthread --threads 4 --timeout 120
