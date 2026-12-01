"""LoL 중계 엔드포인트 (리그 공통). 리그마다 다른 것(팀·선수 이름, 화면 배치)은 lck/ · worlds/"""
from django.urls import path

from domain.esport.lol import views as lol

urlpatterns = [
    path("games/<int:pk>/events", lol.game_events),  # GET 경기 이벤트(킬·타워·오브젝트) + 추천 장면 (14번)
]
