"""analyzer.json 읽기. api 는 analyzer 결과 폴더 outputs/<이름>/ 의 analyzer.json 과 드라마 옆 파일(read_part)만 읽는다
(단계 파일 work/*.json 은 안 읽음).

Video.results 에 analyzer.json 을 통째로 두고, 엔드포인트는 여기 함수로 꺼낸다.
버전은 장르별 semver (analyzer pipeline/game/bundle.py · pipeline/drama/bundle.py 의 SCHEMA_VERSION).
(header.genre, 앞자리)가 SUPPORTED 와 다르면 옛 형식이라 읽지 않는다 → 분석을 다시 돌려 새로 만든다.
"""

import json
from pathlib import Path

SUPPORTED = {"lol": 2, "drama": 3}  # 장르 → 읽을 수 있는 schema_version 앞자리 (major)


class UnsupportedBundle(ValueError):
    """옛 형식이거나 모르는 장르의 analyzer.json."""


def major(version) -> int | None:
    """"2.1.0" → 2. 숫자(옛 정수 버전)나 모양이 다르면 None."""
    if not isinstance(version, str):
        return None
    head = version.split(".")[0]
    return int(head) if head.isdigit() else None


def genre_of(data: dict | None) -> str | None:
    """analyzer.json 장르. 드라마 3.5.0 부터 header.video.genre, LoL·옛 드라마는 header.genre."""
    h = (data or {}).get("header") or {}
    return (h.get("video") or {}).get("genre") or h.get("genre")


def check(data: dict) -> dict:
    """읽을 수 있는 analyzer.json 이면 그대로 돌려준다.

    Raises:
        UnsupportedBundle: header.genre 가 없거나 모르는 장르, 또는 그 장르의 지금 앞자리가 아님.
    """
    genre = genre_of(data)
    version = data.get("schema_version")
    if genre not in SUPPORTED or major(version) != SUPPORTED[genre]:
        raise UnsupportedBundle(f"지원하지 않는 analyzer.json 입니다 (genre={genre}, schema_version={version}). 분석을 다시 돌려 주세요")
    return data


def read(folder: Path) -> dict | None:
    """outputs/<이름>/analyzer.json. 없으면 None.

    Raises:
        UnsupportedBundle: 옛 형식 (check).
    """
    path = folder / "analyzer.json"
    if not path.exists():
        return None
    return check(json.loads(path.read_text(encoding="utf-8")))


PART_NAMES = ("show", "faces", "cuts", "highlights", "run")  # 드라마 analyzer.json 옆 파일 (analyzer pipeline/drama/bundle.py PART_FILES)


def read_part(folder: Path, name: str) -> dict | None:
    """analyzer.json 옆 파일 outputs/<이름>/<name>.json (드라마 show · faces · cuts · highlights · run). 없으면 None."""
    path = folder / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def num(ref) -> int:
    """analyzer id → 번호: "line-046" · "tr-012" · 46 → 46."""
    return int(str(ref).rsplit("-", 1)[-1])


def person(ref) -> str | None:
    """인물 참조 → char id. 드라마 3.5.0 은 {id, name}, 그 전은 id 문자열."""
    return ref.get("id") if isinstance(ref, dict) else ref


def valid(data: dict | None) -> dict:
    """저장된 결과(Video.results)가 읽을 수 있는 analyzer.json 이면 그것, 아니면 {} (옛 형식·없음은 결과 없음으로 본다)."""
    if not data:
        return {}
    try:
        return check(data)
    except UnsupportedBundle:
        return {}


def header(data: dict | None) -> dict:
    return valid(data).get("header") or {}


def cuts(data: dict | None) -> list[dict]:
    """시간순 컷 노드. LoL 은 phase → cut, 드라마는 segments 가 바로 cut."""
    out = []
    for node in valid(data).get("segments") or []:
        out.extend(node.get("children") or [] if node.get("type") == "phase" else [node])
    return out


def lines(data: dict | None) -> list[dict]:
    """대사 [{id, start_sec, end_sec, language, text, ...}] 시작 시각 순. 컷 안의 lines(LoL) · line 자식(드라마)을 편다.
    id 는 정수 (드라마 "line-3" → 3, 대사 검수 LineReview 가 이 id 로 저장)."""
    out = []
    for c in cuts(data):
        raw = c["fields"].get("lines")
        if raw is None:
            raw = [{"id": n["id"], **n["fields"]} for n in c.get("children") or [] if n.get("type") == "line"]
        for ln in raw:
            lid = ln["id"]
            if isinstance(lid, str):
                lid = num(lid)
            rest = {k: v for k, v in ln.items() if k not in ("id", "from_sec", "to_sec")}
            out.append({"id": lid, "start_sec": ln["from_sec"], "end_sec": ln["to_sec"], **rest})
    return sorted(out, key=lambda x: (x["start_sec"], x["id"]))


def duration(data: dict | None) -> float | None:
    """분석한 영상 끝 시각 (드라마 header.video.range.to_sec, LoL header.range.to_sec)."""
    h = header(data)
    return ((h.get("video") or {}).get("range") or h.get("range") or {}).get("to_sec")
