"""장르 정의: 장르마다 돌릴 수 있는 단계. 기준은 analyzer pipeline/genres.py 하나다 (12-01 통일).

api 는 analyzer GET /genres 를 받아 GenreDef 표에 두고 쓴다 (REFRESH_SEC 마다 다시 받음, 못 받으면 마지막 값).
단계를 더하거나 빼면 analyzer 만 고친다. api 의 단계 목록(2번 stages)·단계 검사(8·9번)·ui GET /genres 가 이것을 쓴다.
지금은 보이는 단계 = 실행할 수 있는 단계 = 기본 단계 (예전에 LoL 에만 있던 evaluate 는 12-01 뺐다).
장르마다 중요한 장면을 찾는 단서만 다르다 (LoL: 킬 피드·점수판·op.gg, 드라마: 등장인물).
analyzer 에는 장르별 요청 {genre, context} 으로 보낸다 (games/jobs.py).
"""

import logging
import time
from dataclasses import dataclass

from core.exceptions import ApiError

log = logging.getLogger(__name__)

REFRESH_SEC = 600   # 받아 둔 정의가 이보다 오래되면 analyzer 에 다시 묻는다
RETRY_SEC = 60      # analyzer 에 못 닿았으면 이만큼은 다시 묻지 않는다 (요청마다 기다리지 않게)
_last_try = 0.0


@dataclass(frozen=True)
class Genre:
    key: str
    stages: tuple[str, ...]    # 상세 화면에 보이는 단계 = 요청으로 실행할 수 있는 단계 = 기본 단계 (실행 순서)

    @property
    def runnable(self) -> tuple[str, ...]:
        return self.stages

    @property
    def default(self) -> tuple[str, ...]:
        return self.stages

    def as_json(self) -> dict:
        return {"key": self.key, "stages": list(self.stages), "runnable": list(self.runnable),
                "default": list(self.default)}


def refresh(force: bool = False) -> None:
    """analyzer GET /genres → GenreDef 표. 못 받으면 표를 그대로 둔다 (force 면 오류를 올린다)."""
    global _last_try
    from django.utils import timezone

    from domain.common.games import analyzer
    from domain.common.models import GenreDef

    _last_try = time.monotonic()
    try:
        got = analyzer.list_genres()
    except ApiError:
        if force:
            raise
        log.warning("analyzer 장르 정의를 못 받아 마지막 값을 씁니다")
        return
    if not got:  # 빈 응답(analyzer 설정 오류 등)으로 장르 정의를 다 지우지 않는다 (코드 리뷰 12-02)
        log.warning("analyzer 가 빈 장르 목록을 줘서 마지막 값을 씁니다")
        if force:
            raise ApiError("analyzer 장르 정의가 비어 있습니다", 502)
        return
    keys = [g["key"] for g in got]
    for i, g in enumerate(got):
        GenreDef.objects.update_or_create(key=g["key"], defaults={"stages": g["stages"], "order": i})
    GenreDef.objects.exclude(key__in=keys).delete()
    GenreDef.objects.filter(key__in=keys).update(updated_at=timezone.now())


def all() -> dict[str, Genre]:  # noqa: A001 (genres.all() 로 부른다)
    """장르 정의 {key: Genre} (analyzer 순서). 오래됐거나 비어 있으면 analyzer 에 다시 묻는다.

    Raises:
        ApiError: 받아 둔 것도 없고 analyzer 에도 닿지 못함 (502).
    """
    from django.utils import timezone

    from domain.common.models import GenreDef

    rows = list(GenreDef.objects.all())
    stale = not rows or (timezone.now() - min(r.updated_at for r in rows)).total_seconds() > REFRESH_SEC
    if stale and (not rows or time.monotonic() - _last_try > RETRY_SEC):
        refresh(force=not rows)
        rows = list(GenreDef.objects.all())
    return {r.key: Genre(r.key, tuple(r.stages)) for r in rows}


def of(key: str | None) -> Genre:
    """장르 이름 → Genre. 모르는 값·빈 값은 LoL (예전 영상은 genre 가 없었다)."""
    g = all()
    return g.get(key or "lol") or g.get("lol") or Genre("lol", ())
