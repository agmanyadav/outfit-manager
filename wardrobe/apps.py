from django.apps import AppConfig


class WardrobeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'wardrobe'
    verbose_name = 'Smart Wardrobe'

    def ready(self):
        import wardrobe.views  # noqa: register signals
