"""TMDB 호출: 작품 검색 → 출연진(배역·배우·사진). 외부 호출은 1초에 한 번, 동시에 부르지 않는다."""
import threading
import time

import requests
from django.conf import settings

from core.exceptions import ApiError

BASE = "https://api.themoviedb.org/3"
PHOTO = "https://image.tmdb.org/t/p/w185"
_last = 0.0
_lock = threading.Lock()  # 요청 스레드가 여럿이어도 TMDB 는 한 번에 하나, 1초 간격


def _get(path, **params):
    if not (settings.TMDB_TOKEN or settings.TMDB_API_KEY):
        raise ApiError("TMDB_ACCESS_TOKEN 또는 TMDB_API_KEY 가 설정되지 않았습니다", 503)
    with _lock:
        return _call(path, params)


def _call(path, params):
    global _last
    wait = 1.0 - (time.monotonic() - _last)
    if wait > 0:
        time.sleep(wait)
    headers = {"Authorization": f"Bearer {settings.TMDB_TOKEN}"} if settings.TMDB_TOKEN else {}
    if not settings.TMDB_TOKEN:
        params["api_key"] = settings.TMDB_API_KEY
    try:
        resp = requests.get(BASE + path, params={"language": settings.TMDB_LANGUAGE, **params}, headers=headers, timeout=10)
    except requests.RequestException as e:
        raise ApiError("TMDB 에 연결하지 못했습니다", 502) from e
    finally:
        _last = time.monotonic()
    if resp.status_code != 200:
        raise ApiError(f"TMDB 오류 {resp.status_code}", 502)
    return resp.json()


def find_show(query: str) -> dict | None:
    """드라마(TV) 검색 첫 결과 {id, name}"""
    hits = _get("/search/tv", query=query).get("results") or []
    return {"id": hits[0]["id"], "name": hits[0].get("name")} if hits else None


def cast_of(show_id: int) -> list[dict]:
    """출연진 전부 (전체 회차 기준, 출연 순서대로). 드라마 출연진은 많지 않아 자르지 않는다"""
    out = []
    for c in (_get(f"/tv/{show_id}/aggregate_credits").get("cast") or []):
        roles = c.get("roles") or [{}]
        out.append({"tmdb_person_id": c["id"], "actor": c.get("name") or "", "role": roles[0].get("character") or "",
                    "photo_url": PHOTO + c["profile_path"] if c.get("profile_path") else "", "order": c.get("order", 0)})
    return out
