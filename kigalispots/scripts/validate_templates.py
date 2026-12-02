"""Run Django's system checks (which include the template-existence check in core/checks.py).

Run from anywhere:  python scripts/validate_templates.py
"""
import os
import sys
from pathlib import Path

# Make the project importable no matter where the script is launched from.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kigalispots.settings')

import django  # noqa: E402

django.setup()

from django.core.checks import run_checks  # noqa: E402

errors = run_checks()
if errors:
    for error in errors:
        print(error)
    sys.exit(1)

print('Django checks: OK')
sys.exit(0)
