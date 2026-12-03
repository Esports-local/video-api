# video-api

LoL 중계와 드라마에서 볼 장면을 골라 숏폼을 만드는 프로젝트의 **백엔드 (Django + DRF)**. 영상과 analyzer 분석 결과를 저장하고, 사람 검수(대사·장면 전환)를 받고, 숏폼 렌더를 analyzer 에 맡겨 결과를 MinIO 에 올린다.

**하지 않는 일**: 영상 분석, op.gg · Data Dragon 호출, LLM 호출은 모두 analyzer 가 한다. 화면은 video-ui.

## 세 레포
| 레포 | 역할 | 포트 |
|---|---|---|
| [video-analyzer](https://github.com/Video-local/video-analyzer) | 분석 파이프라인 (영상 → 경기 데이터 → 숏폼 렌더), FastAPI | :8001 |
| **video-api** (여기) | 저장 · 검수 · 숏폼 요청, ui 에 데이터 제공 | :8002 |
| [video-ui](https://github.com/Video-local/video-ui) | 화면 (Django 템플릿, DB 없음) | :8000 |

ui → api → analyzer 순서로만 부른다. 세 레포를 같이 띄우는 `docker-compose.yml`이 이 레포에 있다.

## 기준 문서
- **ui → api 엔드포인트 스펙: 구글 스펙 시트 `spec_sheet_lol`** ([링크](https://docs.google.com/spreadsheets/d/1ktzJNw1eFwdPfRUiwNkzmhVgz8ZyxqiYMk721m9E6C8)). 엔드포인트마다 번호가 있고 코드의 `@extend_schema(summary="N. ...")`와 같다
- 실제 요청·응답 모양: OpenAPI http://localhost:8002/api/docs/
- 작업 규칙(스킬, 구조, 커밋): [`CLAUDE.md`](CLAUDE.md)

## 엔드포인트 묶음
| 묶음 | 경로 | 코드 |
|---|---|---|
| 영상 · 분석 (장르 공통) | `/games`, `/games/{id}`, `/analyze`, `/cancel`, `/sources`, `/lines`, `/analysis` | `domain/common/games/` |
| 사람 검수 | 대사 `/lines/{line_id}/review`, 장면 전환 `/cuts/reviews` · `/cuts/{transition_id}/review`(통과·불통 + 수정) · `/cuts`(추가) · `/cuts/added/{id}/remove`. 고친 컷은 `/analyze`로 context 를 돌릴 때 analyzer 에 넘어가 장면 구간에 반영 | `domain/common/games/` |
| LoL 이벤트 · 추천 장면 | `/games/{id}/events` | `domain/esport/lol/` |
| 숏폼 | `/games/{id}/shorts`(목록·만들기), `/games/{id}/shorts/query`(LoL 요청 글 → 조건), `/shorts/{id}`, `/shorts/{id}/remove` | `domain/common/shorts_views.py` |
| 드라마 등장인물 | `/games/{id}/characters`, `/games/{id}/characters/{face_id}` | `domain/drama/` |
| 스킬 평가 (경기와 무관) | `/skills/...` dev-workflow 의 `esports-dev` 스킬 사용 기록·선택 평가 | `skills/` |
| 공통 | `GET /health` (db·저장소), 에러는 `{"error": "메시지"}` | `core/` |

GET · POST 만 쓴다 (지우기·고치기도 POST).

## 구조
| 폴더 | 내용 |
|---|---|
| `core/` | `/health`, 에러 형식 |
| `domain/common/` | 장르 공통: Video(영상 + analyzer 결과 JSON) · LineReview · CutReview · CutAdded, `games/`(엔드포인트·analyzer 호출·작업), `outputs.py` (Django 앱 이름은 `matches`) |
| `domain/esport/` | LoL: LolGame(경기·세트·header) · Player(선수 한국어 이름), `lol/`(화면·이벤트 엔드포인트), `lol/lck/` · `lol/worlds/`(리그별 이름), 관리 명령 `import_outputs`·`sync_players` |
| `domain/drama/` | 드라마: DramaEpisode(회차·TMDB) · Cast · Face, 등장인물 엔드포인트, `tmdb.py` |
| `skills/` | 스킬 사용·평가 모델·엔드포인트 |
| `config/` | 설정, `urls.py`, `storage.py`(MinIO/S3) |

검수는 analyzer 결과와 따로 저장한다. 분석을 다시 돌려도 원래 전환·대사가 그대로면 남고, 달라진 것은 쓰지 않는다.

## 실행
```
cp .env.example .env
docker compose up --build             # ui :8000 + api :8002 + analyzer :8001 + MinIO :9000(콘솔 :9001)
docker compose exec api python manage.py test
docker compose exec api python manage.py import_outputs <결과 이름> --match <op.gg 경기> --set <세트> [--video <원본 파일>]
```
- `import_outputs`: analyzer 결과 폴더(`ANALYZER_OUTPUTS`, 기본 `../video-analyzer/outputs`)를 세트 영상으로 저장한다
- 브라우저가 analyzer 영상에 닿는 주소는 `MAIN_PUBLIC_URL`(기본 `http://localhost:8001`), compose 안 주소 `MAIN_URL`과 다르다
