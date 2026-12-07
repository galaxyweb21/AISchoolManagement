#!/usr/bin/env sh
set -e
python manage.py migrate --no-input
if [ "$SEED_DEMO" = "1" ]; then python manage.py seed_demo; fi
exec "$@"
