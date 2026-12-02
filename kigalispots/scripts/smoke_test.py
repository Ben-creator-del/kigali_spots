"""Hit the main public pages against your real database and print the status codes.

Run from anywhere:  python scripts/smoke_test.py
"""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kigalispots.settings')

import django  # noqa: E402

django.setup()

from django.test import Client  # noqa: E402

from intents.models import Intent  # noqa: E402
from places.models import Place  # noqa: E402

client = Client()
urls = ['/', '/categories/', '/search/', '/login/', '/register/']

intent = Intent.objects.first()
if intent:
    urls.append(f'/intent/{intent.slug}/')
else:
    print('No Intent records: run `python manage.py seed_reference_data` first.')

place = Place.objects.public().first()
if place:
    urls.append(f'/places/{place.slug}/')
else:
    print('No verified places: verify one in the admin or run the seed command.')

failed = False
for url in urls:
    status = client.get(url).status_code
    print(f'{url:40} {status}')
    failed = failed or status != 200

sys.exit(1 if failed else 0)
