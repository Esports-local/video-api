"""단계 상태 (Video.run_log): 어떤 단계가 돌았고 실패했는지. 2번 단계 화면 · 결과가 있는지 검사가 여기서 읽는다.

드라마는 analyzer 결과 폴더의 run.json(analyzer.json 밖), LoL 은 analyzer.json header.stages · stages_failed 를 저장할 때
같은 모양 [{stage, status(done · failed), elapsed_sec, error}] 으로 옮긴다 (outputs.save_video).
예전에 저장한 행은 status 가 없는 [{stage, elapsed_sec}] (= done) 이고 실패는 analyzer.json header.stages_failed 에 있다.
"""

from domain.common import bundle


def from_header(h: dict) -> list[dict]:
    """LoL analyzer.json header → run_log."""
    done = [{"stage": x["stage"], "status": "done", "elapsed_sec": x.get("elapsed_sec"), "error": None} for x in h.get("stages") or []]
    failed = [{"stage": x["stage"], "status": "failed", "elapsed_sec": None, "error": x.get("error")} for x in h.get("stages_failed") or []]
    return done + failed


def stages(v) -> dict[str, dict]:
    """{단계: {status, elapsed_sec, error}}."""
    rows = v.run_log or from_header(bundle.header(v.results))  # run_log 를 안 채운 행(결과만 넣음)은 analyzer.json header
    out = {x["stage"]: {"status": x.get("status") or "done", "elapsed_sec": x.get("elapsed_sec"), "error": x.get("error")}
           for x in rows}
    for x in bundle.header(v.results).get("stages_failed") or []:  # 예전에 저장한 행
        out.setdefault(x["stage"], {"status": "failed", "elapsed_sec": None, "error": x.get("error")})
    return out


def done(v) -> set[str]:
    """결과가 있고 실패하지 않은 단계."""
    return {s for s, x in stages(v).items() if x["status"] == "done"}


def error(v, stage: str) -> str | None:
    """실패한 단계의 이유 (실패가 아니면 None)."""
    x = stages(v).get(stage)
    return x["error"] if x and x["status"] == "failed" else None
