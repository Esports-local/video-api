"""드라마 출연진: tmdb_query 로 TMDB 출연진을 찾아 저장하고, analyzer 에 배우 사진(characters 단계)과
작품·출연진(analyzer.json 헤더, bundle)을 넘긴다."""
from django.db import transaction

from core.exceptions import ApiError
from domain.common.models import Video
from domain.drama import tmdb
from domain.drama.models import Cast, DramaEpisode, Face
from domain.drama.names_ko import korean


def load_cast(v: Video) -> dict | None:
    """tmdb_query 로 TMDB 출연진을 찾아 저장. DramaEpisode.tmdb 에 찾은 검색어(query)를 같이 둬서
    같은 검색어면 다시 부르지 않고 (못 찾았거나 출연진이 없어도), 검색어가 바뀌면 출연진·얼굴 매칭을 새로 만든다.
    배우·배역 이름은 한국어 표(names_ko)가 있으면 그것으로 바꾼다 (표만 고쳐도 다음 호출에 반영)."""
    ep = DramaEpisode.of(v)
    if not ep.tmdb_query:
        return None
    if ep.tmdb.get("query") == ep.tmdb_query:
        if ep.tmdb.get("id"):
            _apply_korean(v, ep.tmdb["id"])
            return ep.tmdb
        return None
    show = tmdb.find_show(ep.tmdb_query)
    people = tmdb.cast_of(show["id"]) if show else []
    with transaction.atomic():
        Face.objects.filter(game=v).delete()  # 예전 출연진 기준 매칭은 버리고 analyzer 결과에서 다시 넣는다
        Cast.objects.filter(game=v).delete()
        Cast.objects.bulk_create([Cast(game=v, **korean(show and show["id"], p)) for p in people], ignore_conflicts=True)
        ep.tmdb = {**(show or {}), "query": ep.tmdb_query}
        ep.save()
    return ep.tmdb if show else None


def _apply_korean(v: Video, show_id: int) -> None:
    """저장된 출연진에 한국어 이름 표를 다시 적용한다 (바뀐 행만 저장)."""
    for c in v.cast.all():
        ko = korean(show_id, {"tmdb_person_id": c.tmdb_person_id, "actor": c.actor, "role": c.role})
        if (ko["actor"], ko["role"]) != (c.actor, c.role):
            c.actor, c.role = ko["actor"], ko["role"]
            c.save(update_fields=["actor", "role"])


def job_cast(v: Video) -> list[dict]:
    """analyzer characters.cast: 출연진 배우 사진 [{tmdb_person_id, photo_url}]. TMDB 를 못 쓰면 빈 목록 (얼굴 묶기만)."""
    try:
        load_cast(v)
    except ApiError:
        return []
    return [{"tmdb_person_id": c.tmdb_person_id, "photo_url": c.photo_url} for c in v.cast.all() if c.photo_url]


def job_bundle(v: Video) -> dict:
    """analyzer bundle (드라마 analyzer.json 헤더): {video_type, show: {tmdb_id, name, episode},
    cast: [{tmdb_person_id, actor, role, order}]}. TMDB 를 못 쓰면 작품·출연진은 비운다."""
    try:
        show = load_cast(v) or {}
    except ApiError:
        show = {}
    return {"video_type": "drama",
            "show": {"tmdb_id": show.get("id"), "name": show.get("name"), "episode": DramaEpisode.of(v).episode},
            "cast": [{"tmdb_person_id": c.tmdb_person_id, "actor": c.actor, "role": c.role, "order": c.order}
                     for c in v.cast.all()] if show else []}
