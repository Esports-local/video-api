"""드라마 등장인물: 영상 속 얼굴(analyzer characters 단계) ↔ TMDB 출연진."""
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.exceptions import ApiError, get_or_404
from domain.common.models import Video
from domain.drama import tmdb
from domain.drama.models import Cast, DramaEpisode, Face, FaceState

AUTO_SCORE, CHECK_SCORE = 0.6, 0.4  # 이 이상이면 자동으로 맞춤 / 확인 필요


def _state(person, score) -> str:
    if not person:
        return FaceState.NONE
    if score is None or score >= AUTO_SCORE:
        return FaceState.AUTO
    return FaceState.CHECK if score >= CHECK_SCORE else FaceState.NONE


def _load_cast(v: Video) -> dict | None:
    """tmdb_query 로 TMDB 출연진을 찾아 저장. DramaEpisode.tmdb 에 찾은 검색어(query)를 같이 둬서
    같은 검색어면 다시 부르지 않고 (못 찾았거나 출연진이 없어도), 검색어가 바뀌면 출연진·얼굴 매칭을 새로 만든다."""
    ep = DramaEpisode.of(v)
    if not ep.tmdb_query:
        return None
    if ep.tmdb.get("query") == ep.tmdb_query:
        return ep.tmdb if ep.tmdb.get("id") else None
    show = tmdb.find_show(ep.tmdb_query)
    people = tmdb.cast_of(show["id"]) if show else []
    with transaction.atomic():
        Face.objects.filter(game=v).delete()  # 예전 출연진 기준 매칭은 버리고 analyzer 결과에서 다시 넣는다
        Cast.objects.filter(game=v).delete()
        Cast.objects.bulk_create([Cast(game=v, **p) for p in people], ignore_conflicts=True)
        ep.tmdb = {**(show or {}), "query": ep.tmdb_query}
        ep.save()
    return ep.tmdb if show else None


def _load_faces(v: Video):
    """analyzer characters 단계 결과 → Face. 결과: {"faces": [{id, thumb_url, scene_count, tmdb_person_id, score}]}"""
    if v.faces.exists():
        return
    faces = ((v.results.get("characters") or {}).get("result") or {}).get("faces")
    if faces is None:
        raise ApiError("등장인물 분석 결과가 아직 없습니다", 404)
    cast = {c.tmdb_person_id: c for c in v.cast.all()}
    Face.objects.bulk_create([
        Face(game=v, face_id=f["id"], thumb_url=f.get("thumb_url") or "", scene_count=f.get("scene_count") or 0,
             cast=cast.get(f.get("tmdb_person_id")), score=f.get("score"),
             state=_state(cast.get(f.get("tmdb_person_id")), f.get("score")))
        for f in faces], ignore_conflicts=True)


def _cast(c: Cast | None) -> dict | None:
    return c and {"id": c.id, "role": c.role, "actor": c.actor, "photo_url": c.photo_url or None}


def _drama(pk: int) -> Video:
    v = get_or_404(Video.objects, pk, "영상을 찾을 수 없습니다")
    if v.genre != "drama":
        raise ApiError("드라마 영상이 아닙니다", 400)
    return v


@extend_schema(tags=["drama"], summary="23. 등장인물 (영상 얼굴 ↔ TMDB 출연진)")
@api_view(["GET"])
def game_characters(request, pk: int):
    v = _drama(pk)
    show = _load_cast(v)
    _load_faces(v)
    return Response({
        "tmdb": show, "cast": [_cast(c) for c in v.cast.all()],
        "faces": [{"id": f.face_id, "thumb_url": f.thumb_url or None, "scene_count": f.scene_count,
                   "score": f.score, "state": f.state, "cast": _cast(f.cast)} for f in v.faces.select_related("cast")]})


@extend_schema(tags=["drama"], summary="24. 등장인물 고치기 (cast_id 없으면 지금 배우로 확정)")
@api_view(["POST"])
def game_character_review(request, pk: int, face_id: str):
    v = _drama(pk)
    face = Face.objects.filter(game=v, face_id=face_id).first()
    if face is None:
        raise ApiError(f"얼굴이 없습니다: {face_id}", 404)
    cast_id = request.data.get("cast_id")
    if cast_id not in (None, ""):
        if isinstance(cast_id, bool):
            raise ApiError("cast_id 는 숫자여야 합니다")
        try:
            cast_id = int(cast_id)
        except (TypeError, ValueError) as e:
            raise ApiError("cast_id 는 숫자여야 합니다") from e
        cast = Cast.objects.filter(game=v, id=cast_id).first()
        if cast is None:
            raise ApiError(f"이 영상의 출연진이 아닙니다: {cast_id}", 400)
        face.cast = cast
    elif face.cast is None:
        raise ApiError("맞춘 배우가 없어 확정할 수 없습니다. cast_id 를 주세요")
    face.state = FaceState.FIXED
    face.save(update_fields=["cast", "state"])
    return Response({"id": face.face_id, "state": face.state, "cast": _cast(face.cast)})
