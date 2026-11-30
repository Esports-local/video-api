"""드라마 추천 장면 (14번 /events 의 scenes). analyzer.json header.highlights(analyzer highlights 단계, LLM)를 응답 모양으로 옮긴다.

LoL 추천 장면(domain/esport/lol/events.scenes)과 같은 모양이라 ui 추천 장면 탭이 그대로 쓴다. 드라마는 경기 이벤트가 없어 events 는 빈 목록.
"""
from core.exceptions import ApiError
from domain.common import bundle
from domain.common.models import Video


def scenes(v: Video) -> list[dict]:
    """추천 장면 순위 순. 장면마다 나온 인물 {id, actor, role}.

    Raises:
        ApiError: highlights 단계 결과가 없음 (404), LLM 을 못 써서 실패함 (502, 이유 포함).
    """
    h = bundle.header(v.results)
    failed = next((x.get("error") for x in h.get("stages_failed") or [] if x["stage"] == "highlights"), None)
    if failed:
        raise ApiError(f"추천 장면을 만들지 못했습니다: {failed}", 502)
    if not any(s["stage"] == "highlights" for s in h.get("stages") or []):
        raise ApiError("추천 장면 결과가 없습니다", 404)
    people = {c["id"]: {k: c.get(k) for k in ("id", "actor", "role")} for c in h.get("characters") or []}
    out = []
    for x in h.get("highlights") or []:
        out.append({"id": x["id"], "start_sec": x["start_sec"], "end_sec": x["end_sec"], "duration_sec": x["duration_sec"],
                    "cuts": x.get("cuts") or [], "events": [], "rank": x.get("rank"), "title": x.get("title"),
                    "titles": x.get("titles") or [], "reason": x.get("reason") or "",
                    "clip": {"start_sec": x["start_sec"], "end_sec": x["end_sec"]}, "source": x.get("source"),
                    "warnings": x.get("warnings") or [], "line_ids": x.get("line_ids") or [],
                    "characters": [people[c] for c in x.get("characters") or [] if c in people]})
    return sorted(out, key=lambda s: s["rank"] or 999)
