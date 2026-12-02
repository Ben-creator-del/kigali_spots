"""
Run quick pre-flight checks:
- Import installed apps
- Verify key templates exist (core/home.html, places/detail.html, places/search.html, intents/detail.html)
- Validate URL resolver compilation
- Print any ImportError/AttributeError or missing template files

Run with: python scripts/debug_check.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kigalispots.settings')

try:
    import django
    from django.conf import settings
    from django.template.loader import get_template
    from django.urls import get_resolver
except Exception as e:
    print('ERROR: failed to import Django. Is your virtualenv active?')
    print(e)
    sys.exit(2)

try:
    # ensure project root is on sys.path (same behavior as manage.py)
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    django.setup()
except Exception as e:
    print('ERROR during django.setup():')
    print(e)
    sys.exit(2)

errors = []

# 1) Try importing each app module
for app in getattr(settings, 'INSTALLED_APPS', []):
    try:
        __import__(app)
    except Exception as e:
        errors.append(f"Import error for app '{app}': {e}")

# 2) Check for expected templates
templates_to_check = [
    'core/home.html',
    'places/search.html',
    'places/detail.html',
    'places/_list.html',
    'intents/detail.html',
    'intents/_places_list.html',
    'core/categories.html',
    'accounts/login.html',
    'accounts/register.html',
    'businesses/dashboard.html',
    'businesses/business_form.html',
    'businesses/place_form.html',
    'components/navbar.html',
    'components/footer.html',
    'components/place_card.html',
    '404.html',
    '500.html',
]

for tpl in templates_to_check:
    try:
        get_template(tpl)
    except Exception as e:
        errors.append(f"Template missing or not loadable: {tpl} — {e}")

# 3) Validate URL resolver
try:
    get_resolver()
except Exception as e:
    errors.append(f"URL resolver error: {e}")

# 4) Check that each app folder has __init__.py
base = Path(settings.BASE_DIR)
for app in settings.INSTALLED_APPS:
    # skip Django contrib apps
    if app.startswith('django.'):
        continue
    app_path = base / app
    if not app_path.exists():
        # allow dotted package notation like 'myproject.app'
        try:
            mod = __import__(app)
            mod_file = Path(mod.__file__).parent
            app_path = mod_file
        except Exception:
            errors.append(f"App path for '{app}' not found at {base / app}")
            continue
    init_file = app_path / '__init__.py'
    if not init_file.exists():
        errors.append(f"Missing __init__.py in app folder: {app_path}")

# report
if errors:
    print('Pre-flight check FAILED with the following issues:')
    for e in errors:
        print(' -', e)
    sys.exit(1)

print('Pre-flight check OK — no issues found.')
sys.exit(0)
