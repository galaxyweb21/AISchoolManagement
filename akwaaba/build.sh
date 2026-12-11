#!/usr/bin/env bash
# Render build step
set -o errexit
pip install --upgrade pip
pip install -r requirements.txt
python manage.py i18n_compile
python manage.py collectstatic --no-input
python manage.py migrate --no-input
