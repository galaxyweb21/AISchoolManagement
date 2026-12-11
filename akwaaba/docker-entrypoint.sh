#!/usr/bin/env sh
set -e
# Run migrations from ONE place. With several replicas set RUN_MIGRATIONS=0 and run `python manage.py migrate` as a release step.
if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then python manage.py migrate --no-input; fi
if [ "$SEED_DEMO" = "1" ]; then python manage.py seed_demo; fi
exec "$@"
