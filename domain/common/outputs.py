"""analyzer 결과(outputs/<이름>/analyzer.json + 드라마 옆 파일)를 Video 로 저장한다. analyzer.json 은 가공하지 않고 통째로 넣는다.

api 는 결과 폴더의 analyzer.json 과 드라마 옆 파일(show · faces · cuts · highlights · run)만 읽는다
(단계 파일 work/*.json 은 안 읽음). 읽는 법은 domain/common/bundle.py.
"""

import os
from pathlib import Path

from django.db import transaction

from domain.common import bundle, runlog
from domain.common.models import AnalyzeStatus, Video

OUTPUTS_ROOT = Path(os.environ.get("ANALYZER_OUTPUTS_IN_CONTAINER", "/outputs"))


def folder(work_name: str) -> Path:
    """analyzer 결과 폴더 outputs/<이름> (안에 analyzer.json)."""
    return OUTPUTS_ROOT / work_name


def publish_faces(out: Path, work_name: str, faces: list[dict]) -> None:
    """드라마 faces.json 의 대표 얼굴과 samples 썸네일 파일(outputs/<이름>/faces/…jpg)을 MinIO faces/<이름>/… 에 올리고
    각각 thumb_key 를 붙인다 (DB 에는 key 만, 이미지는 23번이 공개 URL 로 준다). 저장소가 안 되면 썸네일 없이 넘어간다."""
    import logging

    from botocore.exceptions import BotoCoreError, ClientError

    from config import storage

    samples = [x for c in faces for x in [c, *(c.get("samples") or [])] if x.get("thumb_path")]  # 대표 얼굴 + 장면별 얼굴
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


FACE_KEYS = ("id", "tmdb_person_id", "score", "scene_count")  # 이게 바뀌면 등장인물을 다시 분석한 것


@transaction.atomic
def save_video(out: Path, work_name: str, title: str, lang: str, lol: dict | None = None, **extra) -> Video:
    """out/analyzer.json (+ 드라마 옆 파일)을 읽어 저장한다 (같은 work_name 은 덮어씀). extra 는 Video 필드 (video_name 등),
    lol 은 LoL 경기 정보 (opgg_match·set_number).

    - Video.results = analyzer.json 통째로, run_log = 단계 상태(runlog), transitions = 원래 장면 전환(컷 검수)
    - LoL: header.context(op.gg 경기 정보) → esport.LolGame.header (op.gg 에서 못 받았으면 비어 있어 이전 헤더를 둔다),
      단계 상태 · 전환은 analyzer.json header 에서
    - 드라마 (3.5.0): show.json → drama.Cast · DramaEpisode.tmdb (drama.cast.sync_cast), faces.json → DramaEpisode.faces
      (썸네일은 MinIO, 인물이 바뀌었으면 Face 를 새로), highlights.json → DramaEpisode.highlights, cuts.json → transitions,
      run.json → run_log. 없는 옆 파일의 칸은 그대로 둔다 (단계 상태·전환은 analyzer.json header 로)
    analyzer.json 장르가 영상 장르와 다르면 장르 정보는 쓰지 않는다.

    Raises:
        bundle.UnsupportedBundle: 옛 형식 analyzer.json (분석을 다시 돌려야 함).
    """
    from domain.drama.cast import sync_cast
    from domain.drama.models import DramaEpisode

    data = bundle.read(out) or {}
    h = data.get("header") or {}
    got = bundle.genre_of(data)
    # 드라마 옆 파일. 없는 파일은 None 으로 두고 그 칸은 건드리지 않는다: 옛 결과(3.4.0 이하)나 옆 파일이 없는 폴더를
    # 다시 저장해도 얼굴 매칭(사람이 고친 것)·추천 장면을 빈 값으로 덮어 지우지 않게 (코드 리뷰 12-02)
    parts = {name: bundle.read_part(out, name) if got == "drama" else None for name in bundle.PART_NAMES}
    faces = (parts["faces"] or {}).get("faces") or []
    if faces:
        publish_faces(out, work_name, faces)  # 장면별 얼굴 썸네일 파일 → MinIO (faces 안에 thumb_key)
    old = Video.objects.filter(work_name=work_name).first()
    genre = extra.get("genre") or (old.genre if old else None) or got or "lol"
    run_log, transitions = runlog.from_header(h), h.get("transitions") or []  # LoL · 옛 드라마는 analyzer.json header
    if parts["run"] is not None:
        run_log = parts["run"].get("stages") or []
    if parts["cuts"] is not None:
        transitions = [{**t, "id": bundle.num(t["id"])} for t in parts["cuts"].get("transitions") or []]
    lol = dict(lol or {})
    if genre == "lol" and got == "lol" and h.get("context"):
        lol["header"] = h["context"]
    video, _ = Video.objects.update_or_create(
        work_name=work_name,
        defaults={"title": title, "language": lang, "genre": genre, "duration": bundle.duration(data),
                  "run_log": run_log, "transitions": transitions, "results": data,
                  "analyze_status": AnalyzeStatus.DONE if data else AnalyzeStatus.PENDING,
                  **{k: v for k, v in extra.items() if k != "genre"}})  # 장르: 준 값 > 원래 장르 > analyzer.json 장르
    if lol and genre == "lol":  # LoL 경기 정보는 LoL 영상만 (드라마를 import_outputs --match 로 넣어도 안 생김, 코드 리뷰 12-02)
        from domain.esport.models import LolGame
        LolGame.objects.update_or_create(video=video, defaults=lol)
    if genre == "drama" and got == "drama":
        if parts["show"] is not None:
            sync_cast(video, parts["show"])
        ep = DramaEpisode.of(video)
        if parts["faces"] is not None:
            if [{k: f.get(k) for k in FACE_KEYS} for f in ep.faces] != [{k: f.get(k) for k in FACE_KEYS} for f in faces]:
                video.faces.all().delete()  # 등장인물을 다시 분석했으면 얼굴 매칭(사람이 고친 것 포함)을 새 결과로 다시 만든다
            ep.faces = faces
        if parts["highlights"] is not None:
            ep.highlights = parts["highlights"].get("highlights") or []
        ep.save()
    return video
