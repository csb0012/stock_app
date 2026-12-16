# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트 개요

개인용 주식 투자 웹앱 — 국내(KOSPI/KOSDAQ) + 미국(NYSE/NASDAQ) 시장. 백엔드: FastAPI + SQLite. 프론트엔드: React + TypeScript + Vite. Windows PC 로컬 + 클라우드 서버 배포. PC 앱(exe) = `desktop/` Electron '주소 연결형' (서버 화면을 여는 창 — `docs/desktop.md`).

## 앱 실행

PC마다 아래 방법 중 **하나만** 쓴다 (섞으면 헷갈림). 모든 방법에서 `.env`·`stock_app.db`·`.secret_key` 위치는 `backend/` 로 같다.
클라우드 서버를 켜 두면 PC 에서는 아무것도 실행하지 않고 브라우저로 접속만 한다 (같은 KIS 키로 동시에 돌리면 초당 호출 제한에 걸리고 DB 가 갈라짐).

| 방법 | 쓰는 PC | 설치·실행 안내 | 실행 |
|---|---|---|---|
| **직접 설치** — Python 3.13 + Node + venv | 회사 PC | `docs/setup-local.md` | 루트 `start.bat` (가상환경 자동 활성화, 백엔드 127.0.0.1:8000, 프론트 5173) |
| **Docker** — Python·Node 설치 안 함, venv·pip·npm install 안 씀 | 집 PC | `docs/setup-docker.md` | 루트 `start-docker.bat` (= `docker compose up -d --build`, backend/frontend 폴더 마운트, 127.0.0.1 만 공개) |
| **클라우드 (24시간)** — Oracle Cloud Always Free VM + DuckDNS | 서버 | `docs/setup-cloud.md` | 서버에서 `bash deploy/setup-server.sh` (처음) / `bash deploy/update.sh` (업데이트). `docker-compose.cloud.yml`: Caddy(HTTPS·접속 비밀번호·빌드된 화면·/api 프록시) + backend(비공개) |

두 방법을 같은 PC에서 동시에 켜면 포트(8000, 5173) 충돌.

**PC 앱 (exe)**: `desktop\build-exe.bat` 로 만들면 바탕 화면에 StockApp 아이콘 (앱 폴더 `%LOCALAPPDATA%\Programs\StockApp`) → 클라우드 주소 또는 이 PC 에서 켠 앱(`http://localhost:5173`)에 연결. 화면·기능은 서버에서 받아 오므로 서버만 업데이트하면 exe 는 그대로 (`docs/desktop.md`).

**최신 코드 받기 (공통, 실행 전):**
```powershell
cd C:\claude\stock_app
git pull origin claude/dazzling-darwin-et76zj

# 로컬 변경사항 때문에 pull이 막히면
git stash
git pull origin claude/dazzling-darwin-et76zj
```

**직접 설치 방식 수동 실행** (가상환경은 루트 `C:\claude\stock_app\.venv`):
```powershell
cd C:\claude\stock_app
.venv\Scripts\Activate
cd backend
python -m uvicorn app.main:app --reload --reload-dir app --port 8000

# 프론트엔드 (별도 터미널)
cd C:\claude\stock_app\frontend
npm run dev
```

## 최초 설치

방법별 전체 절차(필요 프로그램, 파일 복사 위치, 문제 해결)는 `docs/setup-local.md` / `docs/setup-docker.md` / `docs/setup-cloud.md` 에 있다. 설치 절차를 바꾸면 해당 docs 파일을 고친다.

## 자세한 내용은 어디에

| 내용 | 파일 |
|---|---|
| 백엔드 모듈별 설명 · `main.py` 시작 순서 · 주식 분석 데이터 흐름 · 프론트엔드 파일 · React Query 동작 | `docs/architecture.md` |
| 환경변수 표 (`backend/.env`) | `docs/env.md` |
| 인증·보안·관리자·회원가입·KIS 주문 자동 매매 결정 사항 · 서버 명령(`create_admin.py`) | `docs/auth.md` |
| AI 판단 흐름·기본값·퀀트 확인 결과·판단을 보는 화면/API | `docs/ai-decision.md` |
| KIS 모의투자 주문 운영 | `docs/kis-mock-trading.md` |
| PC 앱(exe) — 설치·파일·exe 만들기·앞으로 작업할 때 확인할 것 | `docs/desktop.md` |
| 설치 (직접 / Docker / 클라우드) | `docs/setup-local.md` · `docs/setup-docker.md` · `docs/setup-cloud.md` |
| 작업 이력 · 명령어 · 알려진 이슈 | `PROGRESS.md` |

모듈을 고치기 전에 `docs/architecture.md` 에서 그 모듈 줄을 읽고, 모듈의 역할·동작이 바뀌면 그 줄을 고친다.

필수 환경변수: `KIS_APP_KEY`·`KIS_APP_SECRET`·`KIS_ACCOUNT_NO` (없거나 예시값이면 서버가 시작되지 않음). 나머지는 `docs/env.md`.

## 코드 규칙

**오류 처리 원칙:** KIS·yfinance 실패를 빈 목록이나 다른 데이터로 대체하지 않는다. `HTTPException(502, 원인 메시지)`로 올려서 화면에 그대로 표시한다. 단, 예측 기록(prediction_log)처럼 부가 기능의 실패는 주 응답을 막지 않고 로그로 남긴다.

**지표값:** `calc_technical_indicators()` 결과는 NaN/inf 가 없어야 한다 (FastAPI JSON 응답이 NaN 에서 실패함) → `_clean()` 으로 None 처리.

**종목코드:** 종목을 손으로 적은 코드표로 관리하지 않는다. 검색·추가·검증은 모두 `stock_master` (KIS 공식 파일, `backend/app/data/master_cache.json` 에 하루 단위 캐시)로 한다.

모든 라우트는 `main.py`에서 `/api` 접두사로 마운트. 헬스체크 `GET /api/health`.

**속도 원칙:** 화면은 받은 데이터부터 바로 그린다 (한 번에 다 받을 때까지 비워 두지 않음). 느린 조회는 구역별로 나누고, 서버는 `SWRCache` 로 기존 값을 먼저 준다. 백그라운드 작업은 `kis_api.mark_background()` 로 KIS 호출 순서를 화면 요청 뒤로.

**색:** 직접 쓰지 말고 `index.css` 의 CSS 변수(`var(--accent)` 등), 옅은 배경은 `color-mix(in srgb, var(--green) 7%, transparent)`.

**버튼 요청 실패**는 전역 MutationCache 가 Toast 로 띄움 — 화면 안에 오류 칸이 있는 요청만 `meta: { inlineError: true }`.

### KIS API 주의사항

- 실서버: `https://openapi.koreainvestment.com:9443` (실거래 계좌 + API 신청 필요)
- 모의서버: `https://openapivts.koreainvestment.com:29443` (`KIS_IS_REAL=false`)
- 토큰은 23시간 캐시 + `backend/.kis_token.json` 에 저장해 재시작 시 재사용 (발급은 1분 1회 제한). 만료 응답(EGW00123/EGW00121)이면 재발급 후 재시도.
- 모든 호출은 공유 httpx 클라이언트(keep-alive) + 초당 호출 간격 제한(실서버 0.07초)을 거친다.
- 연결 테스트 엔드포인트 (인증 불필요): `GET /api/stocks/test/kis`

### 인증 (꼭 지킬 것 — 나머지는 `docs/auth.md`)

- 로그인 토큰은 **`X-Access-Token` 헤더**로 보낸다. `Authorization` 은 클라우드 Caddy 접속 비밀번호(Basic) 자리라 화면이 쓰면 모든 요청이 401.
- KIS 주문은 **모의투자 서버에서만** (`kis_order._guard`). 기본은 AI 자동 매매(`auto_trade`), 손절·급변 취소는 항상 자동.
- 관리 기능은 /admin · /kis 에만 (화면 AdminRoute + 서버 `get_admin`). 승인·다시 시작·설정 저장은 2단계 코드(`_step_up`).
- 백엔드는 `127.0.0.1` 에만 바인딩. 클라우드는 Caddy(80/443)만 공개. CSP 를 바꾸면 화면 테스트로 확인.

## Git

개발 브랜치: `claude/dazzling-darwin-et76zj`. 로컬 PC에서 작업 전 반드시 pull 후 편집, 완료 후 이 브랜치로 push.
**push 는 아래 "테스트 후 반영 규칙"을 통과한 뒤에만** 한다 — 사용자가 PC·서버에서 pull 하는 브랜치는 항상 테스트를 마친 상태여야 한다.

## 테스트 후 반영 규칙 (수정 → 충분한 테스트 → push → 사용자가 pull)

수정한 내용은 아래를 **모두** 확인한 뒤에 커밋·push 한다. 하나라도 실패하면 push 하지 않고 고친다.
수정이 여러 군데면 **기능 하나 고칠 때마다 그 기능의 단위 테스트를 돌리고**, 마지막에 전체 점검을 한 번 더 돌린다.

1. **전체 점검 한 번에** (저장소 루트): `bash scripts/check.sh` — 아래 5단계를 순서대로 실행, 하나라도 실패하면 멈춤
   1. 백엔드 문법·import (`compileall` + 가짜 KIS 값으로 `import app.main`)
   2. 백엔드 단위·API 테스트: `cd backend && python -m pytest` (`backend/tests/`, 외부 API 를 부르지 않음, 메모리 DB)
   3. 프론트 타입 검사·빌드: `cd frontend && npm run build` (`tsc -b` 포함 — 클라우드 서버는 이 빌드 결과를 그대로 씀)
   4. 화면 테스트: `cd frontend && node e2e/smoke.mjs` (빌드된 화면 + 가짜 API(`e2e/fixtures.mjs`), Playwright —
      화면별 표시·콘솔 오류·밝은/어두운 모드·폭 390px 가로 스크롤·주요 클릭 흐름). 스크린샷: `E2E_SHOTS=폴더`
   5. PC 앱 단위 테스트: `cd desktop && node --test test/lib.test.js`
2. **테스트를 같이 추가한다** (고친 기능마다)
   - 백엔드 계산·서비스 → `backend/tests/test_<모듈>.py` 에 단위 테스트. 경계값(빈 목록·NaN·0·데이터 부족·시간 경계)과 오류 경로 포함.
     외부 호출(`kis_client._get`·`_fred`·yfinance 등)은 `monkeypatch` 로 가짜 함수로 바꾼다 (`tests/conftest.py` 의 `run`, `api_client`).
   - API 응답 형식이 바뀌면 → `backend/tests/test_routes.py` 에 화면이 쓰는 필드를 검사 (`api_client`: 라우터 + 메모리 DB + 로그인 사용자).
   - 화면이 바뀌면 → `frontend/e2e/smoke.mjs` 에 확인 항목 + `fixtures.mjs` 에 같은 필드 이름의 가짜 응답. 버그를 고쳤으면 **고치기 전 코드로 돌려 실패하는지** 확인.
3. **실제 서버로 확인** — 위 테스트는 가짜 응답 기준이므로, 바꾼 API 는 서버(`app.main`)를 띄워 실제로 호출해 본다.
   외부 API(KIS·Yahoo·네이버 등)가 이 환경에서 막혀 있으면 **가짜 서버**(예: KIS 주소만 가짜 서버로 바꾼 실행 스크립트)로 흐름을 검증하고,
   빌드된 화면을 그 서버에 붙여 로그인부터 바꾼 화면까지 열어 본다. 가짜 데이터로 화면을 채우는 코드는 앱에 넣지 않는다 (오류 처리 원칙).
   - 예측·학습 로직은 "미래 데이터 미사용"을 함께 확인 (이후 데이터를 바꿔도 그날 결과가 같아야 함 — `tests/test_core.py` 참고).
4. **실행 방법별 영향 확인**: `requirements.txt`·`package.json`·Dockerfile·`docker-compose*.yml`·`deploy/` 를 바꿨으면 해당 방법(직접 설치 / Docker / 클라우드)의 설치·실행 절차와 docs 가 맞는지 확인.
   (테스트 도구는 `backend/requirements-dev.txt`(pytest) — 앱 실행용 requirements.txt 에는 넣지 않는다)
5. **PC 앱(exe) 도 같이** (사용자 요청 2026-12-16): 화면·API 만 고쳤으면 exe 는 다시 만들 필요 없음 (서버에서 받아 옴).
   새 창 링크·`window.open`·파일 내려받기·사이트 밖 이동·로그인 헤더·Caddy 접속 비밀번호·CSP·이 PC 포트를 바꿨거나 `desktop/` 를 고쳤으면
   `cd desktop && npm test && xvfb-run -a npm run test:app` 로 확인하고, `desktop/` 를 고쳤으면 `version` 을 올리고 사용자가 `git pull` 후 `desktop\build-exe.bat` 로 다시 만들게 안내 (`docs/desktop.md` — Linux 에서 만든 exe 는 Windows 에서 확인 안 됨).
   PROGRESS `검증:` 줄에 "PC 앱: 다시 만들 필요 없음 / 확인함 / 새 exe 버전" 을 적는다.
6. **문서만 바꾼 경우**: 문서에 적은 파일 경로·명령어·API 경로·설정값이 실제 코드와 같은지 확인.
7. **기록**: PROGRESS.md 작업 이력에 `검증:` 줄로 무엇을 어떻게 테스트했는지 적는다 (테스트 개수 포함). 실제 KIS·외부 API 로 확인하지 못한 부분은 **"실서버 미검증"** 으로 분명히 적고 "알려진 이슈"에 남긴다 (사용자가 pull 후 그 부분을 확인할 수 있게).

## AI 기능 반영 규칙 (사용자 결정 2026-11-26)

**AI 추천(종목 판단)에 들어가는 신호·데이터를 새로 만들거나 바꾸면, AI 모의투자(실시간 계좌)와 KIS 모의투자 주문 판단에도 넣어야 하는지 따져서 맞으면 같이 넣는다** (따로 말하지 않아도).
- 두 곳의 판단은 같은 함수다: `papertrade.analyze_live` (후보 = `_live_universe` + `signals.live_candidates`, 점수 = `paper_engine` AI 점수, 이유 = `apply_signals` tags, 이벤트 = `events._cache` → `event_labels`).
  여기에 넣으면 AI 모의투자·KIS 국내·미국이 한꺼번에 바뀐다.
- 넣는 방식: ① 후보만 늘리기(사고팔지는 AI 점수) ② 이유(tags)로만 보여주기 ③ 점수·감점 — **③은 과거 검증(미래 데이터 없이)을 통과할 때만**. 검증 전엔 ①·② 까지.
- 넣지 않는 경우(그 이유를 PROGRESS.md 에 적음): 장기 보유 분석처럼 기간이 다른 것, 표시 전용(프리·애프터마켓 가격), 검증이 미달인 점수.
- 작업을 마칠 때 PROGRESS.md `검증:` 줄에 "AI 모의투자·KIS 판단 반영: 함/안 함(이유)" 을 적는다.
- AI 판단을 바꿀 때 지킬 것:
  - **실거래 서버로 주문 금지** (`kis_order._guard` — 모의투자 주소가 아니면 거부). 이 규칙은 어떤 이유로도 풀지 않는다.
  - **미래 데이터 금지**: 그날(또는 공시 기한·수급 확정 다음 날)까지 알려진 값만. 바꾸면 "뒤 데이터를 바꿔도 그날 결과가 같은지" 테스트.
  - 장중 판단(`intraday=True`)도 같은 `analyze_live` 를 씀.
- 판단 흐름·기본값·확인 결과는 `docs/ai-decision.md`.

## 작업 기록 규칙

`PROGRESS.md`가 작업 이력·명령어·알려진 이슈의 단일 기록이다 (설치 절차만 `docs/setup-local.md`, `docs/setup-docker.md`, `docs/setup-cloud.md` 로 분리). 작업 시작 전 먼저 읽고, 작업을 마칠 때마다(커밋 전) 다음을 갱신한다:
- "작업 이력"에 이번 작업 요약 + `검증:` 줄 추가 (날짜, 커밋 해시) — "테스트 후 반영 규칙" 7번
- 새로 생긴 명령어/점검 URL은 "자주 쓰는 명령어"에 추가
- 해결된 이슈는 체크, 새로 발견한 이슈는 "알려진 이슈"에 추가
