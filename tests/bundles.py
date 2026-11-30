"""테스트용 analyzer.json (analyzer pipeline/game/bundle.py · pipeline/drama/bundle.py 와 같은 모양, 필요한 칸만)."""

import json
from pathlib import Path


def _stages(names, elapsed=None) -> list[dict]:
    elapsed = elapsed or {}
    return [{"stage": s, "elapsed_sec": elapsed.get(s)} for s in names]


def _line(ln: dict) -> dict:
    """api 모양 대사 {id, start_sec, end_sec, ...} → analyzer.json 모양 {id, from_sec, to_sec, ...}."""
    rest = {k: v for k, v in ln.items() if k not in ("id", "start_sec", "end_sec", "speaker")}
    return {"id": ln["id"], "from_sec": ln["start_sec"], "to_sec": ln["end_sec"], **rest}


def lol(*, lines=None, runs=None, transitions=None, shorts=None, timeline_events=None, players=None,
        context=None, elapsed=None, duration=100.0, version="2.2.0", failed=None) -> dict:
    """LoL analyzer.json. 준 것에 맞춰 header.stages 를 채운다 (elapsed: {단계: 걸린 초})."""
    names = [s for s, given in (("header", context), ("segments", transitions), ("roi_ocr", runs), ("asr", lines),
                                ("timeline", timeline_events), ("shorts", shorts)) if given is not None]
    cut = {"id": "cut-1", "type": "cut", "children": [],
           "fields": {"from_sec": 0.0, "to_sec": duration, "kind": "live", "transition_in": None, "game_time": None,
                      "events": [], "lines": [_line(x) for x in lines or []]}}
    return {"schema_version": version,
            "header": {"video_id": "t", "genre": "lol", "range": {"from_sec": 0.0, "to_sec": duration},
                       "context": context or {}, "players": players or {}, "stages": _stages(names, elapsed),
                       "stages_failed": [{"stage": s, "error": e} for s, e in (failed or {}).items()],
                       "transitions": transitions or [],
                       "screen": {"layout": "x.json", "sample_fps": 2.0, "runs": runs} if runs is not None else {},
                       "shorts": shorts or {}, "timeline_events": timeline_events or []},
            "segments": [{"id": "phase-1", "type": "phase", "fields": {"kind": "game"}, "children": [cut]}]}


def drama(*, lines=None, characters=None, show=None, cast=None, transitions=None, highlights=None, elapsed=None,
          duration=100.0, version="3.3.0", failed=None) -> dict:
    """드라마 analyzer.json. 대사는 컷 하나의 line 자식 (id "line-N")."""
    names = [s for s, given in (("header", show), ("segments", transitions), ("asr", lines),
                                ("characters", characters), ("highlights", highlights)) if given is not None]
    children = [{"id": f"line-{x['id']}", "type": "line", "fields": {k: v for k, v in _line(x).items() if k != "id"}}
                for x in lines or []]
    return {"schema_version": version,
            "header": {"video_id": "d", "genre": "drama", "range": {"from_sec": 0.0, "to_sec": duration},
                       "show": show or {}, "cast": cast or [], "characters": characters or [],
                       "stages": _stages(names, elapsed), "transitions": transitions or [], "highlights": highlights or [],
                       "stages_failed": [{"stage": s, "error": e} for s, e in (failed or {}).items()]},
            "segments": [{"id": "cut-1", "type": "cut", "children": children,
                          "fields": {"from_sec": 0.0, "to_sec": duration, "transition_in": None, "characters": []}}]}


def write(folder: Path, data: dict) -> Path:
    """folder/analyzer.json 에 쓰고 folder 를 돌려준다."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "analyzer.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return folder
