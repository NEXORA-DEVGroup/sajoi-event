from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "applications.notifications"
    verbose_name = "Notifications"

    def ready(self):
        from . import signals  # noqa: F401  (branche l'envoi automatique des messages)