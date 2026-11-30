"""드라마 출연진: analyzer 드라마 header 단계 결과(TMDB 작품·출연진, 한국어 이름 표 적용)를 Cast 로 옮긴다.

api 는 TMDB 를 부르지 않는다 (외부 데이터는 analyzer 가 가져온다, LoL op.gg 와 같다). 결과 저장(outputs.save_video) 때 부른다.
"""
from django.db import transaction

from domain.common.models import Video
from domain.drama.models import Cast, DramaEpisode, Face


def drama_header(results: dict) -> dict | None:
    """analyzer 결과에서 드라마 header {show, cast, error}. 드라마 header 가 아니면 None (LoL header 는 show 가 없다)."""
    header = (results.get("header") or {}).get("result") or {}
    return header if "show" in header else None


@transaction.atomic
def sync_cast(v: Video, header: dict) -> None:
    """드라마 header 결과 → DramaEpisode.tmdb · Cast. TMDB 를 못 썼으면(error) 이전 출연진을 둔다.

    작품이 바뀌면 출연진·얼굴 매칭을 새로 만들고, 같은 작품이면 배우 id 로 고치거나 더하고 빠진 배우는 지운다
    (그대로인 배우에 붙은 얼굴 매칭은 남는다)."""
    show = header.get("show") or {}
    if header.get("error") or not show.get("tmdb_id"):
        return
    ep = DramaEpisode.of(v)
    if ep.tmdb.get("id") != show["tmdb_id"]:
        Face.objects.filter(game=v).delete()
        Cast.objects.filter(game=v).delete()
    people = {c["tmdb_person_id"]: c for c in header.get("cast") or []}
    Cast.objects.filter(game=v).exclude(tmdb_person_id__in=people).delete()
    for pid, c in people.items():
        Cast.objects.update_or_create(game=v, tmdb_person_id=pid, defaults={
            "actor": c.get("actor") or "", "role": c.get("role") or "", "photo_url": c.get("photo_url") or "",
            "order": c.get("order") or 0})
    ep.tmdb = {"id": show["tmdb_id"], "name": show.get("name"), "query": show.get("query")}
    ep.save()
