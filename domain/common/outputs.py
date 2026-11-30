"""analyzer 결과 폴더(outputs/<이름>/work/*.json)를 Video 로 저장한다. 가공하지 않고 그대로 넣는다."""

import json
import os
from pathlib import Path

from django.db import transaction

from domain.common.genres import ALL_STAGES as STAGES  # 모든 장르의 단계 결과 이름 (work/<단계>.json)
from domain.common.models import AnalyzeStatus, Video

OUTPUTS_ROOT = Path(os.environ.get("ANALYZER_OUTPUTS_IN_CONTAINER", "/outputs"))


def work_dir(work_name: str) -> Path:
    return OUTPUTS_ROOT / work_name / "work"


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


@transaction.atomic
def save_video(work: Path, work_name: str, title: str, lang: str, lol: dict | None = None, **extra) -> Video:
    """결과 JSON 을 모두 읽어 저장한다 (같은 work_name 은 덮어씀). extra 는 Video 필드 (video_name 등), lol 은 LoL 경기 정보 (opgg_match·set_number).

    header.json 은 영상 장르에 따라 옮긴다: LoL 은 esport.LolGame.header (op.gg 에서 못 받았으면(error) 이전 헤더를 둔다),
    드라마는 drama.Cast·DramaEpisode.tmdb (drama.cast.sync_cast). header 모양이 장르와 맞지 않으면 쓰지 않는다.
    """
    from domain.drama.cast import drama_header, sync_cast

    results = {s: d for s in STAGES if (d := _read(work / f"{s}.json")) is not None}
    pre = (results.get("preprocess") or {}).get("result") or {}
    header = (results.get("header") or {}).get("result") or {}
    old = Video.objects.filter(work_name=work_name).first()
    if old and old.results.get("characters") != results.get("characters") and hasattr(old, "faces"):
        old.faces.all().delete()  # 등장인물을 다시 분석했으면 얼굴 매칭(F1… 사람이 고친 것 포함)을 새 결과로 다시 만든다
    genre = extra.get("genre") or (old.genre if old else "lol")
    drama = drama_header(results) if genre == "drama" else None
    lol = dict(lol or {})
    if header and not header.get("error") and genre == "lol" and "show" not in header:
        lol["header"] = header
    video, _ = Video.objects.update_or_create(
        work_name=work_name,
        defaults={"title": title, "language": lang, "duration": pre.get("duration_sec"),
                  "run_log": _read(work / "run_log.json") or [], "results": results,
                  "analyze_status": AnalyzeStatus.DONE if results else AnalyzeStatus.PENDING, **extra})
    if lol:
        from domain.esport.models import LolGame  # header 단계 결과는 LoL 경기 정보
        LolGame.objects.update_or_create(video=video, defaults=lol)
    if drama is not None:
        sync_cast(video, drama)
    return video
