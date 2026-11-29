"""장르 정의: 장르마다 보이는 단계 · 실행할 수 있는 단계 · 기본 단계. 장르별 단계는 여기만 고친다.

api 의 단계 목록(2번 stages)·단계 검사(8·9번)·결과 저장(outputs)이 이것을 쓰고, ui 는 GET /genres 로 받아 쓴다.
장르마다 중요한 장면을 찾는 단서만 다르다 (LoL: 킬 피드·점수판·op.gg, 드라마: 등장인물, 예능: 아직 공통 단계만).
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
# characters(등장인물 얼굴)는 analyzer 단계가 생기면 runnable·default 에 넣는다. 지금은 결과가 있으면 보여 주기만
DRAMA = Genre("drama", stages=("preprocess", "asr", "characters"), runnable=("preprocess", "asr"),
              default=("preprocess", "asr"))
VARIETY = Genre("variety", stages=("preprocess", "asr"), runnable=("preprocess", "asr"), default=("preprocess", "asr"))

GENRES: dict[str, Genre] = {g.key: g for g in (LOL, DRAMA, VARIETY)}
# analyzer 결과 파일 이름 전부 (outputs 가 work/<단계>.json 을 읽는다, 순서 유지·중복 없음)
ALL_STAGES: list[str] = list(dict.fromkeys(s for g in GENRES.values() for s in g.stages))


def of(key: str | None) -> Genre:
    """장르 이름 → Genre. 모르는 값·빈 값은 LoL (예전 영상은 genre 가 없었다)."""
    return GENRES.get(key or "lol", LOL)
