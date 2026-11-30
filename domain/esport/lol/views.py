"""LoL 중계 전용 엔드포인트: 화면 OCR 구간, 경기 이벤트(킬·오브젝트), 추천 장면."""
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.exceptions import ApiError, get_or_404
from domain.common import bundle
from domain.common.games.views import _video
from domain.esport.lol import events as lol_events
from domain.esport.lol.screen import filter_runs, snapshot, static_values


@extend_schema(tags=["games"], summary="3. 화면 OCR 구간")
@api_view(["GET"])
def game_screen(request, pk: int):
    r = bundle.header(_video(pk).results).get("screen")
    if not r:
        raise ApiError("화면 분석 결과가 없습니다", 404)
    tags = {t for t in request.query_params.get("tag", "").split(",") if t.strip()} or None
    try:
        min_samples = int(request.query_params.get("min_samples", 2))
    except ValueError as e:
        raise ApiError("min_samples 는 정수여야 합니다") from e
    runs = filter_runs(r["runs"], tags, min_samples)
    return Response({"layout": r["layout"], "sample_fps": r["sample_fps"], "runs": runs})


@extend_schema(tags=["lol"], summary="14. 경기 이벤트 목록 (킬, 타워, 오브젝트) + 구간(clip), 추천 장면(scenes). 드라마는 추천 장면만")
@api_view(["GET"])
def game_events(request, pk: int):
    """조건으로 거르지 않고 전부 준다 (거르기는 ui). 드라마는 경기 이벤트가 없어 events 는 [] 이고 scenes 는 LLM 추천 장면."""
    v = _video(pk)
    if v.genre == "drama":
        from domain.drama import highlights
        return Response({"events": [], "scenes": highlights.scenes(v)})
    return Response({"events": lol_events.events(v), "scenes": lol_events.scenes(v)})

