from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core import views as common

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", common.health),
    path("", include("domain.common.urls")),      # 장르 공통: 영상·분석·검수·숏폼
    path("", include("domain.esport.lol.urls")),  # LoL 중계
    path("", include("domain.drama.urls")),       # 드라마
    path("", include("skills.urls")),             # 개발 도구: 스킬 평가
    # 문서
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]
