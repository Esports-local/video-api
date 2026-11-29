"""LoL 경기 이벤트(킬·타워·오브젝트)와 추천 장면. analyzer shorts·context·timeline 단계 결과를 응답 모양으로 옮긴다 (14번)."""
from core.exceptions import ApiError
from domain.common.models import Video

PRE_SEC, POST_SEC, MAX_PAD = 6.0, 4.0, 15.0
TYPE_LABEL = {"kill": "킬", "tower": "타워", "objective": "오브젝트"}


def events(v: Video) -> list[dict]:
    """경기 이벤트 + 숏폼 구간(clip). analyzer shorts 단계 결과가 있으면 그 이벤트별 클립(해설 기준 구간,
    선수 이름·챔피언, 뒤따르는 리플레이)을, 없으면 timeline 이벤트 앞 PRE_SEC·뒤 POST_SEC. 둘 다 없으면 404."""
    clips = _result(v, "shorts").get("clips")
    if clips:
        players = _result(v, "context").get("players") or {}
        return [_from_clip(c, players) for c in clips]
    data = v.results.get("timeline")
    if not data:
        raise ApiError("timeline 결과가 없습니다", 404)
    return [{**e, "clip": clip(e, v.duration, PRE_SEC, POST_SEC)} for e in data["result"]["events"]]


def scenes(v: Video) -> list[dict]:
    """추천 장면 후보 (shorts 단계, 대사로 묶은 장면 중 킬·오브젝트가 있는 live 장면). 없으면 빈 목록."""
    res = _result(v, "shorts")
    by_scene: dict[str, list[dict]] = {}
    players = _result(v, "context").get("players") or {}
    for c in res.get("clips") or []:
        if c.get("scene"):
            by_scene.setdefault(c["scene"], []).append(_from_clip(c, players))
    out = []
    for c in res.get("candidates") or []:
        evs = by_scene.get(c["id"], [])
        clip = None
        if c.get("clip_start_sec") is not None and c.get("clip_end_sec") is not None:
            clip = {"start_sec": c["clip_start_sec"], "end_sec": c["clip_end_sec"]}
        out.append({"id": c["id"], "start_sec": c["start_sec"], "end_sec": c["end_sec"],
                    "duration_sec": c["duration_sec"], "cuts": c["cuts"], "events": evs,
                    "rank": c.get("rank"), "title": c.get("title") or auto_title(evs),
                    "titles": c.get("titles") or [], "reason": c.get("reason") or "",
                    "clip": clip, "source": c.get("source"), "warnings": c.get("warnings") or []})
    return sorted(out, key=lambda s: s["rank"] or 999)




def _result(v: Video, stage: str) -> dict:
    return ((v.results or {}).get(stage) or {}).get("result") or {}


def _who(players: dict, slot: str | None) -> dict | None:
    if not slot:
        return None
    p = players.get(slot) or {}
    return {"slot": slot, "name": p.get("name"), "champion": p.get("champion"), "team": p.get("team")}


def _from_clip(c: dict, players: dict) -> dict:
    """shorts 단계 이벤트 클립 → 14번 이벤트 모양 (players 는 예전 모양과 같게 이름 목록도 둔다)."""
    killer = _who(players, c.get("killer"))
    victims = [_who(players, s) for s in c.get("victims") or []]
    assists = [_who(players, s) for s in c.get("assists") or []]
    names = lambda ws: [w["name"] or w["slot"] for w in ws if w]
    return {"id": c["event_id"], "type": c["type"], "subtype": c.get("subtype"), "team": c.get("team"),
            "team_name": (killer or {}).get("team"), "t": c["t"], "start_sec": c["t"], "end_sec": c["t"],
            "game_time": c.get("game_time"), "killer": killer, "victims": victims, "assists": assists,
            "players": {k: v for k, v in (("killer", names([killer])), ("victims", names(victims)),
                                          ("assists", names(assists))) if v},
            "tags": c.get("tags") or [], "area": c.get("area"), "on_screen": c.get("on_screen"),
            "scene": c.get("scene"), "clip": {"start_sec": c["start_sec"], "end_sec": c["end_sec"]},
            "replay": c.get("replay"), "score": c.get("score")}


OBJECT_LABEL = {"dragon": "용", "elder": "장로", "baron": "바론", "herald": "전령", "grubs": "유충", "atakhan": "아타칸"}
DRAKE_LABEL = {"water": "바다", "fire": "화염", "earth": "대지", "air": "바람", "hextech": "마법공학", "chemtech": "화학공학"}


def auto_title(evs: list[dict]) -> str:
    """자동 제목 (10자 안쪽): "Ruler 킬" / "킬 2 · 용" """
    kills = [e for e in evs if e["type"] == "kill"]
    objs = [OBJECT_LABEL.get((e.get("subtype") or "").split(":")[0], "오브젝트") for e in evs if e["type"] == "objective"]
    if len(kills) == 1 and not objs and kills[0].get("killer"):
        return f"{kills[0]['killer']['name'] or kills[0]['killer']['slot']} 킬"
    parts = ([f"킬 {len(kills)}"] if kills else []) + sorted(set(objs))
    return " · ".join(parts) or "장면"


def clip(e: dict, duration: float | None, pre: float, post: float) -> dict:
    """이벤트 하나의 구간: start_sec - pre ~ end_sec + post, 영상 범위 안으로."""
    start = max(0.0, e["start_sec"] - pre)
    end = e["end_sec"] + post
    if duration:
        end = min(end, duration)
    return {"start_sec": round(start, 2), "end_sec": round(end, 2)}
