from django.core import checks
from django.template.loader import get_template
from importlib import import_module
import inspect

from django.views.generic import TemplateView, ListView, DetailView


@checks.register()
def check_template_files(app_configs, **kwargs):
    errors = []
    from django.conf import settings

    for app in settings.INSTALLED_APPS:
        # try import views module
        try:
            mod = import_module(f"{app}.views")
        except Exception:
            continue

        for name, obj in inspect.getmembers(mod, inspect.isclass):
            try:
                is_view = issubclass(obj, (TemplateView, ListView, DetailView))
            except Exception:
                is_view = False

            if is_view:
                template_name = getattr(obj, 'template_name', None)
                if template_name:
                    try:
                        get_template(template_name)
                    except Exception:
                        errors.append(
                            checks.Error(
                                f"Template '{template_name}' referenced by view {app}.views.{name} not found.",
                                hint="Create the template in an app 'templates/<app>/' folder or add it to BASE_DIR/templates and ensure settings.TEMPLATES['DIRS'] includes it.",
                                obj=obj,
                            )
                        )

    return errors
