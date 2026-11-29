"""Claude Code 스킬 사용 기록·선택 평가 (개발 도구)"""
from django.urls import path

from skills import views as skills

urlpatterns = [
    path("skills", skills.skill_list),                                      # GET 스킬별 집계 (재현율·정밀도), ?compare= 로 결과 비교
    path("skills/usage", skills.skill_usage),                               # POST 스킬 사용 기록 (훅이 보냄)
    path("skills/evals", skills.skill_evals),                               # GET 평가 결과 (요청별 맞음·놓침·틀림) · POST 평가 결과 보내기 (run.py)
    path("skills/cases", skills.eval_cases),                                # GET 테스트 요청 목록 · POST 추가
    path("skills/cases/sync", skills.eval_cases_sync),                      # POST 테스트 요청 파일 동기화 (실행기 전용)
    path("skills/cases/<str:case_id>", skills.eval_case),                   # POST 테스트 요청 정답 바꾸기·빼기
    path("skills/evals/jobs", skills.eval_jobs),                            # GET 평가 실행 목록 · POST 평가 실행 요청
    path("skills/improves", skills.improve_tries),                          # GET/POST 설명 개선 시도 기록 (improve.py)
    path("skills/fixes", skills.eval_fixes),                                # GET/POST 틀린 요청의 고칠 방법 (실행기가 진단)
    path("skills/evals/runner", skills.eval_runner),                        # GET 실행기 연결 상태 · POST 평가 실행 허용 켜기/끄기
    path("skills/evals/jobs/claim", skills.eval_job_claim),                 # POST 대기 중인 평가 가져가기 (실행기 전용)
    path("skills/evals/jobs/<int:pk>/progress", skills.eval_job_progress),  # POST 평가 진행 상황 보고 (실행기 전용)
    path("skills/evals/jobs/<int:pk>/cancel", skills.eval_job_cancel),      # POST 평가 중지
]
