"""숏폼 (스펙 15~18번): 구간 → 같은 요청 판별(key), analyzer 렌더 맡기기·상태 갱신·저장소 업로드. LoL · 드라마 공통.

11-29 에 지웠다가 12-01 에 다시 살렸다 (예전 api/shorts/shorts.py). 바뀐 점: analyzer.json 만 읽음, 장르별 화면 구성(layout).

흐름
1. POST /games/{id}/shorts → 구간·제목으로 key(입력 해시)를 만든다
   - {segments, title, event_ids}: 추천 장면·모음 (두 장르). {event_ids, pre_sec, post_sec}: LoL 이벤트 클립 (예전 형식)
   - 같은 key 가 있으면 그 숏폼을 돌려준다 (done 이면 렌더 없이 바로, failed 면 다시 맡김)
   - 없으면 Short 를 만들고 analyzer POST /shorts 로 맡긴다 (analyzer 가 줄을 세움)
2. GET /shorts/{id} → 끝나지 않았으면 analyzer 에 상태를 묻는다
   - succeeded: analyzer 결과 폴더(/outputs, 읽기 전용 마운트)의 mp4 를 저장소 shorts/<key>.mp4 로 올리고 done
   - analyzer 를 다시 띄워 기록이 없으면(404) 같은 내용으로 다시 맡긴다 (결과 파일이 있으면 analyzer 가 바로 succeeded)

영상 위 글자 (overlay, LLM 없음)
- 위 제목 2줄: 첫 줄 경기·작품 정보 (LoL "2026 LCK 결승 1세트", 드라마 "100일의 거짓말 1화"), 둘째 줄 숏폼 제목
- 아래 자막: LoL 은 끔 (11-25 KDA 표를 가려서). 드라마는 구간 안 한국어 대사 (사람이 고친 문장이 있으면 그것).
  한국어가 아닌 대사는 원본에 한국어 자막이 박혀 있어 넣지 않는다
"""

import hashlib
import json

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone

from config import storage
from core.exceptions import ApiError
from domain.common import bundle
from domain.common.games import analyzer, jobs, reviews
from domain.common.models import Short, ShortStatus, Video
from domain.common.outputs import OUTPUTS_ROOT

PRE_SEC, POST_SEC, MAX_PAD = 6.0, 4.0, 15.0
TYPE_LABEL = {"kill": "킬", "tower": "타워", "objective": "오브젝트"}
LAYOUT_VERSION = "v6"  # 렌더 화면 구성 (v5: LoL 설명 자막 끔, v6: 12-01 장르별 layout · 드라마 대사 자막). 바꾸면 다시 렌더
CAPTION_CHARS = 18     # 드라마 대사 자막 한 줄 글자 수 (1080 폭, 58px)


def layout_of(v: Video) -> str:
    return "drama" if v.genre == "drama" else "lol"


def merge(spans: list[dict]) -> list[dict]:
    """시간순으로 정렬하고 겹치거나 맞닿은 구간을 합친다."""
    out: list[dict] = []
    for s in sorted(spans, key=lambda x: x["start_sec"]):
        if out and s["start_sec"] <= out[-1]["end_sec"]:
            out[-1]["end_sec"] = max(out[-1]["end_sec"], s["end_sec"])
        else:
            out.append(dict(s))
    return out


def clip(e: dict, duration: float | None, pre: float, post: float) -> dict:
    """이벤트 하나의 구간: start_sec - pre ~ end_sec + post, 영상 범위 안으로."""
    start = max(0.0, e["start_sec"] - pre)
    end = e["end_sec"] + post
    if duration:
        end = min(end, duration)
    return {"start_sec": round(start, 2), "end_sec": round(end, 2)}


# ---------------------------------------------------------------- 영상 위 글자

def head_line(v: Video) -> str:
    """위 제목 첫 줄. LoL "2026 LCK 결승 1세트", 드라마 "100일의 거짓말 1화". 모르면 영상 이름."""
    h = bundle.header(v.results)
    if v.genre == "drama":
        show = h.get("show") or {}
        name = show.get("name")
        if not name:
            return v.title
        ep = show.get("episode")
        return f"{name} {ep}화" if ep else name
    m = (h.get("context") or {}).get("match") or {}
    if not m:
        return v.title
    stage = "결승" if "final" in (m.get("name") or "").lower() else ""
    return " ".join(str(x) for x in (m.get("year"), m.get("league"), stage, f"{m['set']}세트" if m.get("set") else "") if x)


def wrap(text: str, width: int = CAPTION_CHARS, max_lines: int = 2) -> list[str]:
    """자막 줄 나누기: 띄어쓰기 기준으로 width 자 안쪽, 최대 max_lines 줄 (넘치면 마지막 줄 끝을 … 로)."""
    lines, cur = [], ""
    for word in text.split():
        while len(word) > width:  # 띄어쓰기 없이 긴 말
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(word[:width])
            word = word[width:]
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= width:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: width - 1] + "…"
    return lines


def captions(v: Video, segments: list[dict]) -> list[dict]:
    """드라마 대사 자막 [{start_sec, end_sec, lines}] (구간과 겹치는 한국어 대사, 고친 문장 먼저). LoL 은 []."""
    if v.genre != "drama":
        return []
    lines = bundle.lines(v.results)
    fixed = {i: r.text for i, r in reviews.current(v, lines).items() if r.text}
    out = []
    for ln in lines:
        if (ln.get("language") or "ko") != "ko":
            continue
        if not any(s["start_sec"] < ln["end_sec"] and ln["start_sec"] < s["end_sec"] for s in segments):
            continue
        text = (fixed.get(ln["id"]) or ln["text"]).strip()
        if text:
            out.append({"start_sec": round(ln["start_sec"], 2), "end_sec": round(ln["end_sec"], 2), "lines": wrap(text)})
    return out


def overlay(v: Video, segments: list[dict], title: str) -> dict:
    """렌더에 넘길 위 제목 줄과 아래 자막."""
    return {"title_lines": [x for x in (head_line(v), title) if x], "captions": captions(v, segments)}


def make_key(v: Video, segments: list[dict], title: str, event_ids: list, ov: dict) -> str:
    """같은 입력이면 같은 key. 분석을 다시 돌리거나(analyzer.json created_at 이 바뀜) 화면 구성·영상 위 글자가 바뀌면 다른 key."""
    raw = json.dumps({"work": v.work_name, "version": (v.results or {}).get("created_at", ""), "segments": segments,
                      "title": title, "events": sorted(event_ids), "layout": [layout_of(v), LAYOUT_VERSION], "overlay": ov},
                     ensure_ascii=False, sort_keys=True)
    return "s" + hashlib.sha256(raw.encode()).hexdigest()[:24]


# ---------------------------------------------------------------- 요청

def request_segments(v: Video, segments: list, title: str, event_ids: list | None = None) -> tuple[Short, bool]:
    """구간 목록으로 숏폼을 요청한다 (추천 장면·모음, 두 장르). 겹치는 구간은 합친다. (숏폼, 새로 만들었는지).

    Raises:
        ApiError: 잘못된 구간(400), analyzer 연결 실패(502).
    """
    spans = []
    for s in segments:
        a, b = (s.get("start_sec"), s.get("end_sec")) if isinstance(s, dict) else (None, None)
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in (a, b)) or not 0 <= a < b:
            raise ApiError("segments 는 [{start_sec, end_sec}] 이고 0 <= start_sec < end_sec 여야 합니다")
        if v.duration and b > v.duration + 1:
            raise ApiError(f"구간이 영상 길이({v.duration:.0f}초)를 넘습니다")
        spans.append({"start_sec": round(float(a), 2), "end_sec": round(float(b), 2)})
    segs = merge(spans)
    ids = sorted(event_ids or [])
    ov = overlay(v, segs, title)
    return _get_or_submit(v, make_key(v, segs, title, ids, ov), ids, segs, title, ov)


def request_events(v: Video, event_ids: list[int], pre: float, post: float) -> tuple[Short, bool]:
    """LoL 이벤트 번호로 숏폼을 요청한다 (이벤트 앞 pre ~ 뒤 post 초, 예전 형식).

    Raises:
        ApiError: 드라마(400), 없는 이벤트(400), 이벤트 결과 없음(404), analyzer 연결 실패(502).
    """
    if v.genre != "lol":
        raise ApiError("event_ids 로 만들기는 LoL 영상만 됩니다 (segments 로 보내세요)")
    from domain.esport.lol import events as lol_events

    by_id = {e["id"]: e for e in lol_events.events(v)}
    missing = [i for i in event_ids if i not in by_id]
    if missing:
        raise ApiError(f"없는 이벤트입니다: {missing[0]}")
    picked = sorted((by_id[i] for i in event_ids), key=lambda e: e["start_sec"])
    segs = merge([clip(e, v.duration, pre, post) for e in picked])
    title = title_for(picked)
    ov = overlay(v, segs, title)
    return _get_or_submit(v, make_key(v, segs, title, event_ids, ov), sorted(event_ids), segs, title, ov)


def title_for(picked: list[dict]) -> str:
    """이벤트로 만든 숏폼 이름: "Doran 킬" / 여러 개면 "킬 2, 타워 1"."""
    if len(picked) == 1:
        e = picked[0]
        killer = e.get("killer")
        who = (killer or {}).get("name") if isinstance(killer, dict) else ((e.get("players") or {}).get("killer") or [""])[0]
        return f"{who or e.get('team_name') or ''} {TYPE_LABEL[e['type']]}".strip()
    counts: dict[str, int] = {}
    for e in picked:
        counts[TYPE_LABEL[e["type"]]] = counts.get(TYPE_LABEL[e["type"]], 0) + 1
    return ", ".join(f"{k} {n}" for k, n in counts.items())


def query(v: Video, text: str) -> dict:
    """모음형 요청 글 → 조건 (analyzer LLM, LoL). 선수 목록은 analyzer.json header.players. 같은 글은 1시간 저장.

    Raises:
        ApiError: 드라마(400).
    """
    if v.genre != "lol":
        raise ApiError("요청 글로 조건 만들기는 LoL 영상만 됩니다")
    players = {slot: f"{p.get('team')} {p.get('name')} ({p.get('champion')})"
               for slot, p in (bundle.header(v.results).get("players") or {}).items() if p.get("name")}
    ck = "shorts-query:" + hashlib.sha256(json.dumps([v.id, text, players], ensure_ascii=False).encode()).hexdigest()
    if (hit := cache.get(ck)) is not None:  # 같은 요청 글로 다시 열 때(새로고침) LLM 을 다시 부르지 않는다
        return hit
    try:
        res = analyzer.parse_query(text, players)
    except ApiError as e:
        return {"text": text, "filter": {}, "title": None, "note": None, "error": e.message}  # 실패는 저장 안 함
    out = {"text": text, **res}
    if not res.get("error"):
        cache.set(ck, out, 60 * 60)
    return out


def _get_or_submit(v: Video, key: str, event_ids: list, segments: list[dict], title: str, ov: dict) -> tuple[Short, bool]:
    """같은 key 숏폼이 있으면 그것 (실패한 것이면 다시 맡김), 없으면 만들고 analyzer 에 맡긴다."""
    short = Short.objects.filter(key=key).first()
    created = short is None
    if created:
        try:
            with transaction.atomic():
                short = Short.objects.create(video=v, key=key, event_ids=event_ids, segments=segments, title=title,
                                             layout=layout_of(v))
        except IntegrityError:  # 같은 요청이 동시에 들어옴
            short, created = Short.objects.get(key=key), False
    if created or short.status == ShortStatus.FAILED:
        _submit(short, ov)
    return short, created


def _submit(short: Short, ov: dict | None = None) -> None:
    """analyzer 에 렌더를 맡긴다 (시도 횟수 +1). analyzer 오류는 failed 로 남기고 다시 던진다."""
    v = short.video
    ov = ov or overlay(v, short.segments, short.title)
    short.attempts += 1
    short.status, short.error, short.finished_at = ShortStatus.QUEUED, "", None
    try:
        # 구간 분석 영상(playback_name)도 원본 기준 시각이라 원본 파일을 그대로 자른다
        state = analyzer.create_short(short.key, v.playback_name or jobs.source_for(v), short.segments, short.title,
                                      ov["title_lines"], ov["captions"], short.layout)
    except ApiError as e:
        short.status, short.error = ShortStatus.FAILED, e.message
        short.save()
        raise
    short.save()
    _apply(short, state)


def refresh(short: Short) -> Short:
    """끝나지 않은 숏폼이면 analyzer 에 상태를 묻고 반영한다. analyzer 에 연결이 안 되면 그대로 둔다."""
    if short.status not in (ShortStatus.QUEUED, ShortStatus.RENDERING):
        return short
    try:
        state = analyzer.get_short(short.key)
    except ApiError as e:
        if e.status == 404:  # analyzer 를 다시 띄워 기록이 없어짐 → 같은 내용으로 다시 맡김
            try:
                _submit(short)
            except ApiError:
                pass
        return short
    _apply(short, state)
    return short


def _apply(short: Short, state: dict) -> None:
    """analyzer 상태를 숏폼에 반영한다. 끝났으면 mp4 를 저장소에 올린다."""
    status = state["status"]
    if status in ("queued", "rendering"):
        if short.status != status:
            short.status = status
            short.save(update_fields=["status"])
        return
    if status == "failed":
        short.status, short.error, short.finished_at = ShortStatus.FAILED, state.get("error") or "렌더 실패", timezone.now()
    else:
        key = f"shorts/{short.key}.mp4"
        try:
            storage.upload_file(OUTPUTS_ROOT / state["output"], key, "video/mp4")
        except Exception as e:  # 저장소 꺼짐, 파일 없음
            short.status, short.error = ShortStatus.FAILED, f"저장소에 올리지 못했습니다: {e}"
        else:
            short.status, short.storage_key, short.error = ShortStatus.DONE, key, ""
            short.render_sec = state.get("render_sec")
            short.bgm = state.get("bgm") or {}
        short.finished_at = timezone.now()
    short.save()


def as_json(short: Short) -> dict:
    """16·17번 응답 형식."""
    return {
        "id": short.id, "game_id": short.video_id, "status": short.status, "event_ids": short.event_ids,
        "segments": short.segments, "title": short.title, "layout": short.layout, "bgm": short.bgm or None,
        "duration_sec": round(sum(s["end_sec"] - s["start_sec"] for s in short.segments), 2),
        "video_url": storage.public_url(short.storage_key) if short.status == ShortStatus.DONE else None,
        "render_sec": short.render_sec, "attempts": short.attempts, "error": short.error or None,
        "created_at": short.created_at.isoformat(),
        "finished_at": short.finished_at.isoformat() if short.finished_at else None,
    }
