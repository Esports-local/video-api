"""analyzer 결과(outputs/<이름>/analyzer.json)를 Video 로 저장한다. 가공하지 않고 통째로 넣는다.

api 는 analyzer.json 하나만 읽는다 (단계 파일 work/*.json 은 안 읽음). 읽는 법은 domain/common/bundle.py.
"""

import os
from pathlib import Path

from django.db import transaction

from domain.common import bundle
from domain.common.models import AnalyzeStatus, Video

OUTPUTS_ROOT = Path(os.environ.get("ANALYZER_OUTPUTS_IN_CONTAINER", "/outputs"))


def folder(work_name: str) -> Path:
    """analyzer 결과 폴더 outputs/<이름> (안에 analyzer.json)."""
    return OUTPUTS_ROOT / work_name


def publish_faces(out: Path, work_name: str, header: dict) -> None:
    """드라마 header.characters[] 대표 얼굴과 samples 의 썸네일 파일(outputs/<이름>/faces/…jpg)을 MinIO faces/<이름>/… 에 올리고
    각각 thumb_key 를 붙인다 (DB 에는 key 만, 이미지는 23번이 공개 URL 로 준다). 저장소가 안 되면 썸네일 없이 넘어간다."""
    import logging

    from botocore.exceptions import BotoCoreError, ClientError

    from config import storage

    chars = header.get("characters") or []
    samples = [x for c in chars for x in [c, *(c.get("samples") or [])] if x.get("thumb_path")]  # 대표 얼굴 + 장면별 얼굴
    if not samples:
        return
    prefix = f"faces/{work_name}/"
    try:
        storage.delete_prefix(prefix)  # 다시 분석하면 썸네일이 바뀐다
        for s in samples:
            path = out / s["thumb_path"]
            if path.exists():
                key = prefix + s["thumb_path"].removeprefix("faces/")
                storage.upload_file(path, key, "image/jpeg")
                s["thumb_key"] = key
    except (BotoCoreError, ClientError, OSError) as e:
        logging.getLogger(__name__).warning("얼굴 썸네일을 저장소에 못 올림: %s", e)


@transaction.atomic
def save_video(out: Path, work_name: str, title: str, lang: str, lol: dict | None = None, **extra) -> Video:
    """out/analyzer.json 을 읽어 저장한다 (같은 work_name 은 덮어씀). extra 는 Video 필드 (video_name 등), lol 은 LoL 경기 정보 (opgg_match·set_number).

    헤더는 영상 장르에 따라 옮긴다: LoL 은 header.context(op.gg 경기 정보) → esport.LolGame.header (op.gg 에서 못 받았으면 비어 있어 이전 헤더를 둔다),
    드라마는 header.show·cast → drama.Cast·DramaEpisode.tmdb (drama.cast.sync_cast). analyzer.json 장르가 영상 장르와 다르면 헤더는 쓰지 않는다.

    Raises:
        bundle.UnsupportedBundle: 옛 형식 analyzer.json (분석을 다시 돌려야 함).
    """
    from domain.drama.cast import sync_cast

    data = bundle.read(out) or {}
    h = data.get("header") or {}
    if h.get("genre") == "drama":
        publish_faces(out, work_name, h)  # 장면별 얼굴 썸네일 파일 → MinIO (data 안 samples 에 thumb_key)
    old = Video.objects.filter(work_name=work_name).first()
    if old and bundle.header(old.results).get("characters") != h.get("characters") and hasattr(old, "faces"):
        old.faces.all().delete()  # 등장인물을 다시 분석했으면 얼굴 매칭(사람이 고친 것 포함)을 새 결과로 다시 만든다
    genre = extra.get("genre") or (old.genre if old else None) or h.get("genre") or "lol"
    lol = dict(lol or {})
    if genre == "lol" and h.get("genre") == "lol" and h.get("context"):
        lol["header"] = h["context"]
    video, _ = Video.objects.update_or_create(
        work_name=work_name,
        defaults={"title": title, "language": lang, "genre": genre, "duration": bundle.duration(data),
                  "run_log": h.get("stages") or [], "results": data,
                  "analyze_status": AnalyzeStatus.DONE if data else AnalyzeStatus.PENDING,
                  **{k: v for k, v in extra.items() if k != "genre"}})  # 장르: 준 값 > 원래 장르 > analyzer.json 장르
    if lol:
        from domain.esport.models import LolGame  # LoL 경기 정보
        LolGame.objects.update_or_create(video=video, defaults=lol)
    if genre == "drama" and h.get("genre") == "drama":
        sync_cast(video, {"show": h.get("show") or {}, "cast": h.get("cast") or []})
    return video
