from django.apps import AppConfig


class DramaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "domain.drama"
    label = "drama"
    verbose_name = "드라마 (등장인물)"
