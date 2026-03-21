from django.apps import AppConfig


class SurfConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "surf"

    def ready(self):
        import surf.signals  # noqa: F401
