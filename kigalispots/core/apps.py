from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        # import checks to register system checks on startup
        try:
            import core.checks  # noqa: F401
        except Exception:
            pass
