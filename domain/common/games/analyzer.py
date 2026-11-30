"""analyzer HTTP 호출 (settings.MAIN_URL). 연동 스펙은 esports-analyzer/api/*/schemas.py."""

import requests
from django.conf import settings

from core.exceptions import ApiError


def _call(method: str, path: str, timeout: float = 30, **kwargs):
    url = settings.MAIN_URL.rstrip("/") + path
    try:
        res = requests.request(method, url, timeout=timeout, **kwargs)
    except requests.RequestException as e:
        raise ApiError(f"analyzer 에 연결하지 못했습니다 ({settings.MAIN_URL})", 502) from e
    if res.status_code >= 400:
        try:
            detail = res.json().get("detail")
        except ValueError:
            detail = None
        raise ApiError(detail if isinstance(detail, str) else f"analyzer 오류 ({res.status_code})",
                       res.status_code if res.status_code in (400, 404, 409) else 502)
    return res.json()


def video_file_url(name: str | None) -> str | None:
    """GET /videos/{name}/file — 브라우저가 원본 영상을 받을 주소 (MAIN_PUBLIC_URL 기준). 이름이 없으면 None."""
    if not name:
        return None
    from urllib.parse import quote

    return f"{settings.MAIN_PUBLIC_URL.rstrip('/')}/videos/{quote(name, safe='')}/file"


def list_videos() -> list[dict]:
    """GET /videos — [{name, size_bytes, duration_sec, width, height, has_audio, selectable, reason}]"""
    return _call("GET", "/videos", timeout=120)


def start_job(job_id: str, video: str, stages: list[str], genre: str, context: dict, params: dict | None = None) -> dict:
    """POST /jobs — 장르별 요청 {genre, context} (lol: match·set·terms_extra·cut_fixes, drama: tmdb_query·episode).
    다른 작업이 돌고 있으면 ApiError 409."""
    return _call("POST", "/jobs", json={"job_id": job_id, "video": video, "stages": stages, "genre": genre,
                                        "context": context, "params": params or {}})


def get_job(job_id: str) -> dict:
    """GET /jobs/{id} — {status: queued|running|succeeded|failed|cancelled, current_stage, elapsed_sec, error}"""
    return _call("GET", f"/jobs/{job_id}")


def cancel_job(job_id: str) -> dict:
    return _call("POST", f"/jobs/{job_id}/cancel")





