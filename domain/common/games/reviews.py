"""해설 대사 사람 검수 (LineReview): /lines 응답에 붙인다."""

from domain.common.models import Video, LineReview


def current(v: Video, lines: list[dict]) -> dict[int, LineReview]:
    """{대사 id: 검수}. 검수한 뒤 ASR 원문이 바뀐 대사(asr 다시 실행)는 빠진다."""
    asr = {line["id"]: line["text"] for line in lines}
    return {r.line_id: r for r in v.reviews.all() if asr.get(r.line_id) == r.asr_text}


def as_json(r: LineReview | None) -> dict | None:
    if r is None:
        return None
    verdict = r.verdict or ("pass" if r.reviewed else None)  # 예전 O 는 통과
    return {"text": r.text or None, "reviewed": r.reviewed, "verdict": verdict, "speaker": r.speaker or None,
            "updated_at": r.updated_at.isoformat()}


def speaker_labels(v: Video, lines: list[dict]) -> list[dict]:
    """사람이 정한 말한 사람 → analyzer voice 단계 이름표 [{start_sec, end_sec, speaker}] (asr 원문이 그대로인 대사만)."""
    by = {line["id"]: line for line in lines}
    return [{"start_sec": by[i]["start_sec"], "end_sec": by[i]["end_sec"], "speaker": r.speaker}
            for i, r in current(v, lines).items() if r.speaker and i in by]

