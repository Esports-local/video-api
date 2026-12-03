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


DRAMA_STAGES = ("header", "segments", "asr", "characters", "highlights")


def drama(*, lines=None, show=None, duration=100.0, version="3.5.0", **_parts) -> dict:
    """드라마 analyzer.json 3.5.0 (본문만). 대사는 컷 하나의 line 자식 (id "line-N").
    api 모양 대사 {id, start_sec, end_sec, text, speaker({id, source, score}), on_screen, subtitle, voice_group} 를 받는다.
    옆 파일에 들어갈 인자(characters · cast · transitions · highlights · elapsed · failed)는 drama_parts 가 쓴다."""
    children = [{"id": f"line-{x['id']}", "type": "line",
                 "fields": {"from_sec": x["start_sec"], "to_sec": x["end_sec"], "language": x.get("language"), "text": x["text"],
                            **{k: x.get(k) for k in ("subtitle", "speaker")},
                            "on_screen": [{"id": c, "name": None} for c in x.get("on_screen") or []],
                            "voice_group": x.get("voice_group")}}
                for x in lines or []]
    s = show or {}
    return {"schema_version": version, "created_at": "2026-12-02T00:00:00+00:00",
            "header": {"video": {"id": "d", "genre": "drama", "range": {"from_sec": 0.0, "to_sec": duration}},
                       "show": {k: s.get(k) for k in ("tmdb_id", "name", "episode", "episode_title")}, "segment_types": {}},
            "segments": [{"id": "cut-001", "type": "cut", "children": children,
                          "fields": {"from_sec": 0.0, "to_sec": duration, "transition_in": None, "characters": [], "vision": None}}]}


def drama_parts(*, lines=None, characters=None, show=None, cast=None, transitions=None, highlights=None, elapsed=None,
                failed=None, **_body) -> dict:
    """드라마 옆 파일 {show, faces, cuts, highlights, run} (analyzer pipeline/drama/bundle.py files). 준 것에 맞춰 단계 상태를 채운다."""
    elapsed, failed = elapsed or {}, failed or {}
    given = {"header": show, "segments": transitions, "asr": lines, "characters": characters, "highlights": highlights}
    stages = [{"stage": s, "status": "done", "elapsed_sec": elapsed.get(s), "error": None} for s in DRAMA_STAGES if given[s] is not None]
    stages += [{"stage": s, "status": "failed", "elapsed_sec": None, "error": e} for s, e in failed.items()]
    return {"show": {"show": show or {}, "cast": cast or [], "error": None},
            "faces": {"faces": characters or []},
            "cuts": {"range": {"from_sec": 0.0, "to_sec": 100.0},
                     "transitions": [{**t, "id": f"tr-{t['id']:03d}" if isinstance(t["id"], int) else t["id"]} for t in transitions or []]},
            "highlights": {"highlights": highlights or []},
            "run": {"stages": stages}}


def write_drama(folder: Path, **kw) -> Path:
    """드라마 결과 폴더: analyzer.json + 옆 파일."""
    return write(folder, drama(**kw), drama_parts(**kw))


def save_drama(work_name: str, title: str = "d", **kw):
    """드라마 결과를 결과 폴더에 쓰고 api 가 저장하는 길(outputs.save_video)로 넣는다 → Video.
    Video 칸(video_name 등)은 video 로 준다."""
    import tempfile

    from domain.common.outputs import save_video

    fields = kw.pop("video", {})
    with tempfile.TemporaryDirectory() as tmp:
        return save_video(write_drama(Path(tmp), **kw), work_name, title, "ko", genre="drama", **fields)


def write(folder: Path, data: dict, parts: dict | None = None) -> Path:
    """folder/analyzer.json (+ 옆 파일 <이름>.json) 에 쓰고 folder 를 돌려준다."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "analyzer.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for name, body in (parts or {}).items():
        (folder / f"{name}.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return folder
