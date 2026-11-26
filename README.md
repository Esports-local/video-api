# esports-api

LoL 중계 분석 → 숏폼 프로젝트의 **백엔드 (Django + DRF)**. 세트 영상과 analyzer 분석 결과를 저장하고, 사람 검수(대사·장면 전환)를 받고, 숏폼 렌더를 analyzer 에 맡겨 결과를 MinIO 에 올린다.

**하지 않는 일**: 영상 분석, op.gg · Data Dragon 호출, LLM 호출은 모두 analyzer 가 한다. 화면은 esports-ui.

## 세 레포
| 레포 | 역할 | 포트 |
|---|---|---|
| [esports-analyzer](https://github.com/Esports-local/esports-analyzer) | 분석 파이프라인 (영상 → 경기 데이터 → 숏폼 렌더), FastAPI | :8001 |
| **esports-api** (여기) | 저장 · 검수 · 숏폼 요청, ui 에 데이터 제공 | :8002 |
| [esports-ui](https://github.com/Esports-local/esports-ui) | 화면 (Django 템플릿, DB 없음) | :8000 |

ui → api → analyzer 순서로만 부른다. 세 레포를 같이 띄우는 `docker-compose.yml`이 이 레포에 있다.

## 기준 문서
- 전체 계획·결정: [esports-analyzer/docs/PLAN.md](https://github.com/Esports-local/esports-analyzer/blob/main/docs/PLAN.md)
- **ui → api 엔드포인트 스펙: 구글 스펙 시트 `spec_sheet_lol`** (링크는 PLAN.md 6장). 엔드포인트마다 번호가 있고 코드의 `@extend_schema(summary="N. ...")`와 같다
- 실제 요청·응답 모양: OpenAPI http://localhost:8002/api/docs/
- 작업 규칙(스킬, 구조, 커밋): [`CLAUDE.md`](CLAUDE.md)

## 엔드포인트 묶음
| 묶음 | 경로 | 코드 |
|---|---|---|
| 세트 영상 · 분석 | `/games`, `/games/{id}`, `/analyze`, `/cancel`, `/sources`, `/screen`, `/lines`, `/analysis` | `api/games/` |
| 사람 검수 | 대사 `/lines/{line_id}/review`, 장면 전환 `/cuts/reviews`, `/cuts/{transition_id}/review` | `api/games/` |
| 이벤트 · 숏폼 | `/games/{id}/events`, `/games/{id}/shorts`, `/shorts/{id}`, `/shorts/query` | `api/shorts/` |
| 스킬 평가 (경기와 무관) | `/skills/...` dev-workflow 의 `esports-dev` 스킬 사용 기록·선택 평가 | `api/skills/` |
| 공통 | `GET /health` (db·저장소), 에러는 `{"error": "메시지"}` | `api/views.py`, `api/exceptions.py` |

GET · POST 만 쓴다 (지우기·고치기도 POST).

## 구조
| 폴더 | 내용 |
|---|---|
| `api/<묶음>/` | 엔드포인트. `views.py` + 그 엔드포인트만 쓰는 파일 (`games/analyzer.py` analyzer 호출, `games/jobs.py` 작업 시작·상태, `shorts/shorts.py` 이벤트 → 구간·렌더 맡기기·업로드) |
| `matches/` | LoL 모델: GameVideo(세트 영상 + analyzer 결과 JSON) · Short(숏폼) · Player(선수 한국어 이름) · LineReview · CutReview, `outputs.py`(결과 폴더 저장), 관리 명령 |
| `skills/` | 스킬 사용·평가 모델 |
| `config/` | 설정, `urls.py`, `storage.py`(MinIO/S3) |

앱(`matches`, `skills`)과 관리 명령은 `api`를 import 하지 않는다. 검수는 analyzer 결과와 따로 저장해 분석을 다시 돌려도 남는다.

## 실행
```
cp .env.example .env
docker compose up --build             # ui :8000 + api :8002 + analyzer :8001 + MinIO :9000(콘솔 :9001)
docker compose exec api python manage.py test
docker compose exec api python manage.py import_outputs <결과 이름> --match <op.gg 경기> --set <세트> [--video <원본 파일>]
```
- `import_outputs`: analyzer 결과 폴더(`ANALYZER_OUTPUTS`, 기본 `../esports-analyzer/outputs`)를 세트 영상으로 저장한다
- 브라우저가 analyzer 영상에 닿는 주소는 `MAIN_PUBLIC_URL`(기본 `http://localhost:8001`), compose 안 주소 `MAIN_URL`과 다르다

이전 주제(드라마 스토리 예측)는 `drama` 브랜치.
