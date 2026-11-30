"""장르 정의: 장르마다 보이는 단계 · 실행할 수 있는 단계 · 기본 단계. 장르별 단계는 여기만 고친다.

api 의 단계 목록(2번 stages)·단계 검사(8·9번)·결과 저장(outputs)이 이것을 쓰고, ui 는 GET /genres 로 받아 쓴다.
장르마다 중요한 장면을 찾는 단서만 다르다 (LoL: 킬 피드·점수판·op.gg, 드라마: 등장인물).
analyzer 에는 장르별 요청 {genre, context} 으로 보낸다 (games/jobs.py). analyzer 쪽 장르 정의는 pipeline/genres.py.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Genre:
    key: str
    stages: tuple[str, ...]    # 상세 화면에 보이는 단계 (analyzer 결과 이름, 실행 순서대로)
    runnable: tuple[str, ...]  # 요청으로 실행할 수 있는 단계 (stages 안에서)
    default: tuple[str, ...]   # stages 를 안 주면 돌리는 단계

    def as_json(self) -> dict:
        return {"key": self.key, "stages": list(self.stages), "runnable": list(self.runnable),
                "default": list(self.default)}


_LOL_RUN = ("header", "preprocess", "segments", "roi_ocr", "asr", "timeline", "context", "shorts")  # header 는 경기·세트가 있을 때만

LOL = Genre("lol", stages=(*_LOL_RUN, "evaluate"), runnable=_LOL_RUN, default=_LOL_RUN)
# header 는 TMDB 작품·출연진 (작품 이름이 있을 때만), segments 는 장면 나누기만 (analyzer 가 장르 기본값으로),
# characters 는 segments 구간에서 얼굴을 찾아 header 배우 사진과 맞춘다
_DRAMA_RUN = ("header", "preprocess", "segments", "asr", "characters")
DRAMA = Genre("drama", stages=_DRAMA_RUN, runnable=_DRAMA_RUN, default=_DRAMA_RUN)

GENRES: dict[str, Genre] = {g.key: g for g in (LOL, DRAMA)}
# analyzer 결과 파일 이름 전부 (outputs 가 work/<단계>.json 을 읽는다, 순서 유지·중복 없음)
ALL_STAGES: list[str] = list(dict.fromkeys(s for g in GENRES.values() for s in g.stages))


def of(key: str | None) -> Genre:
    """장르 이름 → Genre. 모르는 값·빈 값은 LoL (예전 영상은 genre 가 없었다)."""
    return GENRES.get(key or "lol", LOL)
