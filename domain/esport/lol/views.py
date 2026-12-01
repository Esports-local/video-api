"""LoL 중계 전용 엔드포인트: 경기 이벤트(킬·오브젝트), 추천 장면. (3번 화면 OCR 구간 /screen 은 ui 가 안 써서 12-01 뺐다)"""
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from domain.common.games.views import _video
from domain.esport.lol import events as lol_events


@extend_schema(tags=["lol"], summary="14. 경기 이벤트 목록 (킬, 타워, 오브젝트) + 구간(clip), 추천 장면(scenes). 드라마는 추천 장면만")
@api_view(["GET"])
def game_events(request, pk: int):
    """조건으로 거르지 않고 전부 준다 (거르기는 ui). 드라마는 경기 이벤트가 없어 events 는 [] 이고 scenes 는 LLM 추천 장면."""
    v = _video(pk)
    if v.genre == "drama":
        from domain.drama import highlights
        return Response({"events": [], "scenes": highlights.scenes(v)})
    return Response({"events": lol_events.events(v), "scenes": lol_events.scenes(v)})

