from django.apps import AppConfig


class MatchesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "domain.common"
    label = "matches"  # 예전 앱 이름 그대로: 테이블·마이그레이션이 안 바뀐다
    verbose_name = "영상 (공통)"
