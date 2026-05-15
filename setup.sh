#!/usr/bin/env bash
set -e
python -m venv .env
source .env/bin/activate
pip install -r requirements.txt
cp -n .env.example .env || true
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py runserver
