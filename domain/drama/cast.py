"""드라마 출연진: tmdb_query 로 TMDB 출연진을 찾아 저장하고, analyzer characters 단계에 배우 사진을 넘긴다."""
from django.db import transaction

from core.exceptions import ApiError
from domain.common.models import Video
from domain.drama import tmdb
from domain.drama.models import Cast, DramaEpisode, Face


def load_cast(v: Video) -> dict | None:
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


def job_cast(v: Video) -> list[dict]:
    """analyzer characters.cast: 출연진 배우 사진 [{tmdb_person_id, photo_url}]. TMDB 를 못 쓰면 빈 목록 (얼굴 묶기만)."""
    try:
        load_cast(v)
    except ApiError:
        return []
    return [{"tmdb_person_id": c.tmdb_person_id, "photo_url": c.photo_url} for c in v.cast.all() if c.photo_url]
