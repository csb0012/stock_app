# PROGRESS.md

작업 이력과 자주 쓰는 명령어를 관리하는 파일. 작업이 끝날 때마다 갱신한다.

> **규칙: 수정 → 충분한 테스트 → push → PC·서버에서 pull.** 테스트를 통과하지 못한 수정은 push 하지 않는다.
> 테스트 항목은 [CLAUDE.md "테스트 후 반영 규칙"](CLAUDE.md), 각 작업에서 실제로 무엇을 테스트했는지는 아래 작업 이력의 `검증:` 줄.
> "실서버 미검증" 으로 적힌 부분은 pull 후 실제 KIS·외부 API 로 확인이 필요한 부분 ("알려진 이슈" 참고).

## 자주 쓰는 명령어

### 어떤 방법으로 실행하나? (PC마다 하나만 — 섞지 말 것)
| PC | 방법 | 설치·실행 안내 | 실행 |
|---|---|---|---|
| 회사 PC | 직접 설치 (Python 3.13 + Node + venv) | [docs/setup-local.md](docs/setup-local.md) | `start.bat` |
| 집 PC | Docker (Python·Node 설치 안 함, venv·pip 안 씀) | [docs/setup-docker.md](docs/setup-docker.md) | `start-docker.bat` |
| 서버 (24시간) | 클라우드 (Oracle Cloud 무료 VM + DuckDNS) | [docs/setup-cloud.md](docs/setup-cloud.md) | `bash deploy/setup-server.sh` / `bash deploy/update.sh` |

클라우드 서버를 켜 두면 PC 에서는 `start.bat`·`start-docker.bat` 를 켜지 않고 브라우저로 접속만 한다 (같은 KIS 키 동시 사용 → 호출 제한·DB 갈라짐).

PC 앱(exe, 2026-12-16~): `desktop\build-exe.bat` 로 만들면 바탕 화면 StockApp 아이콘 → 클라우드 주소 또는 '이 PC 에서 켠 앱'(localhost:5173) 연결 — 브라우저 대신 쓰는 창 ([docs/desktop.md](docs/desktop.md)).
앱 다시 만들기: `git pull` 후 `desktop\build-exe.bat` (Windows — 같은 자리에 덮어씀). PC 앱 시험: `cd desktop && npm test && xvfb-run -a npm run test:app`

세 방법 모두 `.env`·`stock_app.db`·`.secret_key` 위치는 **`C:\claude\stock_app\backend\`** 로 같다.

### 최신 코드 받기 (공통, 작업 전 필수 — 클라우드 서버는 `bash deploy/update.sh` 가 pull 까지 함)
```powershell
cd C:\claude\stock_app
git pull origin claude/dazzling-darwin-et76zj
```
로컬 변경사항 때문에 pull이 막히면:
```powershell
git stash
git pull origin claude/dazzling-darwin-et76zj
```
pull 후 패키지 목록이 바뀌었을 때:
- 직접 설치(회사 PC): `requirements.txt` → 가상환경 켜고 `backend` 에서 `pip install -r requirements.txt` (⚠️ `--upgrade` 금지 — bcrypt 5.x 로 올라가 로그인 깨짐), `package.json` → `frontend` 에서 `npm install`
- Docker(집 PC): `start-docker.bat` 다시 실행 (이미지 재빌드)

### 켜기 / 끄기
| | 직접 설치 (회사 PC) | Docker (집 PC) |
|---|---|---|
| 켜기 | `start.bat` 더블클릭 | Docker Desktop 켜고 `start-docker.bat` 더블클릭 |
| 끄기 | 열린 cmd 창 2개 닫기 | `docker compose down` |
| 백엔드 로그 | 백엔드 cmd 창 | `docker compose logs -f backend` |
| 계정 추가 | 가상환경 켜고 `backend` 에서 `python create_admin.py <아이디> <비밀번호>` | `docker compose exec backend python create_admin.py <아이디> <비밀번호>` |
| 비밀번호 초기화 (메일 못 쓸 때) | `backend` 에서 `python create_admin.py --reset-password <아이디> <새 비밀번호>` | `docker compose exec backend python create_admin.py --reset-password <아이디> <새 비밀번호>` |
| 2단계 인증 해제 (휴대폰 분실) | `backend` 에서 `python create_admin.py --reset-totp <아이디>` | `docker compose exec backend python create_admin.py --reset-totp <아이디>` |
| 초대 코드 (화면에 못 들어갈 때) | `backend` 에서 `python create_admin.py --invite 메모` | `docker compose exec backend python create_admin.py --invite 메모` |
| 누가 관리자인지 보기 | `backend` 에서 `python create_admin.py --list` | `docker compose exec backend python create_admin.py --list` |
| 관리자 바꾸기 | `backend` 에서 `python create_admin.py --admin <아이디>` | `docker compose exec backend python create_admin.py --admin <아이디>` |

수동 실행·처음 설치·문제 해결(winget 없음, WSL, 실행 정책 등)은 각 `docs/setup-*.md` 참고.

### 점검용
- KIS 연결 테스트: `http://localhost:8000/api/stocks/test/kis` (ok/오류만 — 토큰은 안 보여줌)
- 종목 검색 테스트: `http://localhost:8000/api/stocks/search?q=삼성전자`
- 백엔드가 `KIS_APP_KEY 가 backend/.env 에 설정되지 않았습니다` 로 안 뜨면 → `backend\.env` 확인
- 종목마스터 캐시: `backend\app\data\master_cache.json` (하루 1회 KIS에서 자동 갱신, 지우면 다음 실행 때 다시 받음)
- KIS 토큰 저장 파일: `backend\.kis_token.json` (재시작해도 23시간 재사용. 키를 바꾸면 자동으로 새로 받음). 모의투자 주문용은 `backend\.kis_mock_token.json`
- KIS 모의투자 주문 상태: 관리자 로그인 → 사이드바 '관리자 전용 → KIS 모의투자 주문' (API `/api/kis/status` — 연결·정지·잔고·대조·자동 운영 오류, `/api/kis/log` 감사 로그). 백엔드 로그 `[kis] ...`
- 예측 검증 API: `http://localhost:8000/api/predictions/review?days=90&kind=all` (호출 시 장 끝난 예측 채점, kind = all/live/backtest)
- 백테스트 진행 상황: 로그인 후 `http://localhost:5173/api/predictions/backtest/status` (화면: 예측 검증 > 과거 1년 백테스트). 백엔드 로그 `[backtest] ... 실패` 도 확인
- 학습 모델 상태·방식별 적중률: 예측 검증 화면 "예측 방식별 적중률" 카드 (API: `/api/predictions/review` 의 `method_accuracy`, `model`). 학습 결과 파일 `backend\app\data\model_{US,KR,KR_base,KRF,KRF_base}.json` (지우면 다음 백테스트 때 다시 학습)
- 외국인·기관 수급 수집 현황·변동성 이벤트 일정: 로그인 후 `/api/market/scheduler-status` 의 `flows`(쌓인 건수·마지막 수집·오류), `events`(FRED 발표 일정 갱신 시각·오류)
- 자동 예측 기록 현황: 로그인 후 `/api/market/scheduler-status` (국내 장 시작 전·장 마감 후, 미국 장 마감 후 마지막 실행 결과)
- 외부 데이터 수집 결과 파일: `backend\app\data\extras_cache.json` (재시작해도 다시 안 받음, 지워도 됨)
- 백테스트 기록 DB: `backend\stock_app.db` 의 `prediction_backtest` 테이블 (실제 예측은 `prediction_log`). 처음부터 다시 계산하려면 화면의 "전체 다시 계산"
- 백엔드 시작 로그 `[repair] 종목코드 복구 ...` = 잘못 저장된 종목코드를 자동으로 고친 것
- 장 운영 상태: `http://localhost:8000/api/market/status` (사이드바 하단에도 표시)
- 로그인 토큰 서명 키: `backend\.secret_key` (`.env` 의 SECRET_KEY 가 예시값이면 자동 생성. 다른 PC로 옮길 때 같이 복사하면 재로그인 불필요)
- 계정 추가: 다른 사람은 마이페이지 → 관리자 → 초대 코드로 가입. 내 계정은 위 "켜기 / 끄기" 표의 계정 추가 명령 (관리자가 없으면 관리자)
- FRED·Finnhub·DART 수집 현황: 로그인 후 `http://localhost:5173/api/market/extras-status` (키 설정 여부, 수집 성공/실패 수, 거시환경 점수) — 백엔드 로그 `[extras] ... 수집 실패` 도 확인
- DART 고유번호 캐시: `backend\app\data\dart_corp.json` (7일마다 자동 갱신)
- 장기 보유 분석 원본: 로그인 후 `http://localhost:5173/api/stocks/recommendations/longterm/horizon` (종목별 `horizons`·`advice`·`errors`, 비교 지수 `benchmarks`)
- 헬스체크: `http://localhost:8000/api/health`
- API 문서: `http://localhost:8000/docs`
- 매집 탐지 결과·진행: 로그인 후 `/api/accumulation` (`status.running`·`done/total`, `result.base_date`), 결과 파일 `backend\app\data\accumulation.json` (지우면 다시 계산)
- 테마 구성 갱신 상태: 로그인 후 `/api/themes/status` (테마 수·마지막 갱신·오류), 파일 `backend\app\data\themes.json` (지우면 다시 받음)
- 대시보드 구역별 데이터: 로그인 후 `/api/market/overview/kr_indices` (또는 `global_indices`·`bigtech`·`etfs`) — `updated_at`(기준 시각)·`refreshing`(뒤에서 갱신 중)·`refresh_error`
- 화면이 이상한 옛 데이터를 보이면: 로그아웃 후 다시 로그인 (브라우저 저장 데이터 `rq-cache-v1` 삭제됨). 2026-11-23 부터는 화면을 열면 저장본을 항상 한 번 새로 받음
- 미국 주간거래 가격(한국 10:00~18:00, 서머타임 ~17:00): 사이드바 "미국 — 주간거래 중", 관심종목·투자종목·AI 추천·종목탐색·대시보드 빅테크에 `주간거래 $가격 +%` 배지.
  원본: 로그인 후 `/api/watchlist/analysis` 의 미국 종목 `daytime` (조회 실패면 `daytime.error`), `/api/market/status` 의 `US.daytime`

- 퀀트 점수 원본: 로그인 후 `/api/quant?limit=20` (`quant.validation.buckets` = 점수 구간별 시장 대비 이긴 비율, `weights`·`ic` = 요인 비중). 결과 파일 `backend\app\data\accumulation.json` 의 `quant` (지우면 다시 계산)
- 시장 상태 원본: 로그인 후 `/api/market/regime` (지수별 `state`·`dist_days`·`validation`)
- AI 모의투자: 화면 'AI 모의투자'. 원본: 로그인 후 `/api/paper/accounts` (계좌별 `last_error`·`pending`), `/api/paper/accounts/<번호>` (거래·판단 기록 `log`),
  `/api/paper/simulations` (과거 시뮬레이션 목록·진행), `/api/paper/config` 의 `status`(자동 운영 `last_tick`·`last_error`). 백엔드 로그 `[paper] ...`.
  DB 테이블 `paper_account`·`paper_trade`·`paper_equity`·`paper_sim` (지우면 모의투자 기록만 사라짐)

### 테스트 (개발용 — 앱 실행엔 필요 없음)
- 전체 점검(push 전): 저장소 루트에서 `bash scripts/check.sh` (백엔드 import → pytest → 프론트 빌드 → 화면 테스트). 화면 테스트 빼기: `SKIP_E2E=1 bash scripts/check.sh`
- 백엔드 테스트만: `cd backend` → `pip install -r requirements-dev.txt`(처음 한 번, pytest) → `python -m pytest` (외부 API·실제 DB 안 씀)
- 화면 테스트만: `cd frontend` → `npm run build` → `node e2e/smoke.mjs` (Playwright 필요: `npm i -D playwright` + `npx playwright install chromium` — 클라우드 개발 환경엔 이미 있음). 스크린샷: `E2E_SHOTS=폴더 node e2e/smoke.mjs` · 하나만: `E2E_ONLY=테스트이름일부 node e2e/smoke.mjs`

### 클라우드 서버 (24시간, `docs/setup-cloud.md`)
- 처음 설치: 서버에서 `cd ~/stock_app && bash deploy/setup-server.sh`
- 업데이트: `bash deploy/update.sh` (git pull + 화면 재빌드 + 백엔드 재시작)
- 로그: `sudo docker compose -f docker-compose.cloud.yml logs -f --tail 100 backend`
- 백업: 매일 04:00(서버 시간, 기본 UTC = 한국 13:00) 자동 → `~/stock_app/backups/` (수동: `bash deploy/backup.sh`)
- 접속: `https://<이름>.duckdns.org` → 접속 비밀번호(Caddy) → 앱 로그인

## 작업 이력

### 2026-11 — 초기 셋업 & 버그 수정
- `create_admin.py` 재실행 시 UNIQUE 에러 → 계정 이미 존재, 재실행 불필요
- `/api/stocks/test/kis` 404 → 로컬 코드가 구버전, `git pull`로 해결
- CLAUDE.md 생성 (한국어)
- **추천 전부 50% 표시 버그**: pandas-ta 버전별 볼린저밴드 컬럼명 차이(`BBU_20_2.0` KeyError) → `analysis.py`에서 `startswith("BBU_")`로 동적 탐색

### 2026-11 — 기능 추가 1차
- 관심종목 추가 모달에 자동완성 검색 (한글/영문/코드) — `backend/app/data/stock_list.json` + `GET /api/stocks/search` *(이후 stock_list.json 삭제, KIS 종목마스터로 교체)*
- 대시보드에 KOSPI/KOSDAQ 지수, 미국 주요 ETF(SPY/QQQ/SOXL/TQQQ/TLT) 추가
- 경제캘린더: 과거 3개월(실제 vs 예상 + 행 클릭 시 해설) + 향후 3개월

### 2026-11 — 기능 추가 2차 (commit `a0df057`)
- **AI 추천 속도 개선**: KIS 순차 호출 → yfinance 배치 다운로드(KR/US 병렬) + 15분 캐시
- **₩0 표시 수정**: 추천 가격을 yfinance 종가에서 추출
- **추천 종목 확대**: 장기 KR25+US25, 단기 KR 거래량상위20 + US 모멘텀13
- **진입 추천가**: `predict_next_day()`가 `entry_price`, `entry_comment` 반환 (확률 ≥55%일 때만)
- **투자종목 탭 신설**: `PortfolioItem` 모델, `/api/portfolio` CRUD + `/analysis`, `Portfolio.tsx`
  - 보유수량·평단가 입력, 수익률/평가손익, 내일 전망
- **종목탐색 개편**: 국내/미국 탭 × 거래량급증/거래대금/급등/급하향
  - KR: KIS API 우선 → 실패 시 yfinance 상위 30종목 fallback
  - US: yfinance 상위 50종목

### 2026-11-20 — 문서
- PROGRESS.md 추가, CLAUDE.md에 pull 방법·절대경로 실행 명령 추가 (`47a03c7`, `ab4bdd6`, `0f1e9d0`)
- PROGRESS.md에 "다른 PC로 옮기기" 절차 추가 (.env, stock_app.db 수동 복사)

### 2026-11-20 — 기능 추가 3차 (commit `ca04925`)
- **KIS 키 필수화**: `KIS_APP_KEY/SECRET/ACCOUNT_NO` 가 없거나 예시값이면 서버 시작 시 오류. `.env`·`stock_app.db` 경로를 `backend/` 기준 절대경로로 고정
- **오류 숨김 제거**: KIS 응답 오류(`rt_cd != 0`)를 메시지 그대로 화면에 표시. 국내 스크리너의 yfinance 대체 동작 삭제. 토큰 만료 시 재발급 후 재시도, 초당 호출 제한 대응
- **종목코드 오류 수정 (SOL AI반도체TOP2플러스 ₩21,675 → 실제 ₩11,395)**: 원인은 손으로 적은 `stock_list.json` 의 잘못된 코드(441800). KIS 공식 종목마스터(`services/stock_master.py`, 국내 주식·ETF·ETN + 미국 NAS/NYS/AMS 전체)로 교체하고 json 삭제. 투자종목·관심종목 추가 시 마스터에 있는 코드만 허용, 기존에 잘못 저장된 종목은 경고 표시
- **국내 시세를 KIS로**: 투자종목·관심종목·추천의 국내 가격/일봉을 KIS로 조회(장중 실시간). KIS 일봉이 최신순이라 지표가 거꾸로 계산되던 버그 수정(날짜 오름차순 정렬)
- **내일 전망 근거**: `predict_next_day()` 가 `factors`(지표별 상승/하락/중립 + 점수)와 `summary`(한 줄 요약) 반환 → `PredictionReasons` 컴포넌트로 투자종목·관심종목·추천·검색에 표시
- **투자종목**: 국내(원)/미국(달러) 손익 분리 + USD/KRW 환율(yfinance `KRW=X`) 적용한 원화 총합
- **관심종목**: 현재가·등락률·5일/20일 수익률·RSI·기간 고저 위치·내일 전망·메모·목표 매수가(도달 표시), 정렬. `watchlist` 테이블에 `memo`, `target_price` 컬럼 추가 (기존 DB는 시작 시 자동 ALTER)
- **종목탐색**: 종목 검색(자동완성) → 시세·전망 카드, 행 클릭 시 상세, 20개씩 더보기. 국내는 KOSPI+KOSDAQ 순위 합산(최대 60), 미국은 Yahoo 전체 시장 스크리너(`yf.screen`, 최대 200)
- **KIS 순위 API 파라미터 수정**: 거래량급증 = `FID_BLNG_CLS_CODE=1`(거래증가율), 거래대금 = `3`(거래금액순). 기존 `FID_DIV_CLS_CODE=1` 은 보통주 필터였음. 등락률은 `fid_prc_cls_code=1`(종가대비)
- **AI 추천**: 국내/미국 탭 분리, 상승확률 높은 순/낮은 순 정렬, 분석 실패 종목 표시

### 2026-11-20 — 로그인 오류 수정
- `pip install -r requirements.txt --upgrade` 안내 때문에 bcrypt가 5.x로 올라가 passlib 비밀번호 검증이 `ValueError(password cannot be longer than 72 bytes)` → 로그인 500. requirements.txt에 `bcrypt==4.0.1`, `sqlalchemy[asyncio]` 고정, 갱신 명령에서 `--upgrade` 제거

### 2026-11-20 — 시작 오류 수정
- `stock_list.json` 삭제로 `backend/app/data/` 폴더가 git에서 사라져 종목마스터 캐시 저장 시 `FileNotFoundError` → 백엔드 시작 실패. 저장 전에 폴더 생성하도록 수정
- 확인됨: 회사 PC에서 KIS 종목마스터 다운로드·파싱은 정상 (저장 단계까지 도달)

### 2026-11-20 — 기능 추가 4차 (commit `80a4aa5`)
- **잘못 저장된 종목코드 자동 복구** (`services/repair.py`): 시작 시 투자종목·관심종목의 코드와 종목마스터 이름을 대조, 저장된 이름과 정확히 같은 종목이 하나뿐이면 코드 교체 (SOL AI반도체TOP2플러스 441800 → 0167A0)
- **다음 거래일 라벨** (`services/market_calendar.py`, `holidays` 패키지 XKRX/NYSE): 예측에 `target_date`, `target_label`("오늘"/"내일"/"월요일(11/23)") 추가 → 금요일엔 "월요일(11/23) 상승 확률"
- **AI 추천 실시간 갱신**: `/stocks/recommendations/{kind}` 가 호출마다 현재가(국내 KIS 현재가, 미국 yfinance 1분봉)로 오늘 봉을 갱신해 확률 재계산(10초 캐시). 일봉·종목 목록은 15분 캐시. 화면은 15초마다 자동 갱신, 확률 변화량(▲▼%p) 표시
- **뉴스 요인** (`services/news.py`): 국내 네이버 금융 종목뉴스, 미국 yfinance 뉴스 → 호재/악재 키워드 수로 15점 요인 추가 (종목별 10분 캐시)
- **예측 검증 메뉴** (`/predictions`, `models/prediction.py`, `services/prediction_log.py`): 추천·투자종목·관심종목·검색에서 낸 예측을 (종목, 대상일)별로 저장(대상일 전까지 최신 값으로 갱신) → 대상일 장 마감 후 채점(30분 주기 + 화면 열 때). 상승 예측(≥55%)/하락 예측(≤45%) 적중률, 확률 구간별 실제 상승 비율, 틀린 이유(시장 동반 등락·시가 갭·거래량 급증·뉴스·근거 지표 실패) 표시
- **단기/스윙 분류**: 국내 주식 / 미국 / 스팩 / ETF·ETN 탭 (`stock_master.category()`), 거래량 급증 후보 20 → 30종목
- **속도 개선**: KIS 연결 재사용(keep-alive), 토큰 파일 저장(재시작 시 재발급 생략), 일봉 60초 캐시, 투자종목·관심종목 국내 일봉 1회 호출(100개), 대시보드 지수 배치 조회 + 60초 캐시, 환율 5분 캐시

### 2026-11-20 — 코드 점검 + 기능 추가 5차 (commit `0150176`)
**찾아서 고친 오류**
- 가격이 전혀 안 움직인 종목(스팩·거래정지 등)은 RSI 가 NaN → JSON 응답 실패로 **AI 추천 화면 전체가 500 오류** 날 수 있었음 → 지표값 NaN/inf 를 None 으로 정리 (`analysis._clean`)
- 지표값이 정확히 0 이면 None 으로 사라지던 문제 (`if x` → `if x is not None`)
- AI 추천(15초 갱신)과 투자종목·관심종목이 동시에 같은 종목 예측을 저장하면 UNIQUE 충돌 → 화면 오류 가능 → 저장 직렬화, 저장 실패해도 화면은 정상 (로그만)
- KIS 점검 시간 등 HTML 응답일 때 JSON 파싱 예외 → KIS 오류 메시지로 정리
- 네이버 금융 뉴스(EUC-KR) 글자 깨짐 → 호재/악재 판단 불가 → 인코딩 지정
- AI 추천 여러 탭/요청 동시 접속 시 현재가 재계산이 중복 실행 → 종류별 잠금
- 종목검색 화면에서 미국 아멕스(AMS) 종목(SOXL 등) 조회 불가 → 자동완성으로 거래소 자동 지정
- `/stocks/kr`, `/stocks/us` 에서 KIS 외 예외는 500 으로 떨어지던 문제 → 502 + 원인 메시지
- 대시보드 지수 조회 실패가 `0` 으로 보이던 문제 → "조회 실패" 표시
- 관심종목·종목탐색에서 추가 실패(종목마스터에 없는 코드 등) 시 아무 표시 없던 문제
- `start.bat` 가 가상환경을 켜지 않아 시스템 Python 으로 실행되던 문제, CRLF 줄바꿈·한글 깨짐(chcp 65001)
- **보안**: `start.bat` 가 `0.0.0.0` 으로 열려 회사 네트워크의 다른 PC에서 접속 가능 + 회원가입 API 공개 → 누구나 가입해서 내 KIS 키로 조회 가능했음 → `127.0.0.1` 바인딩, 계정이 있으면 가입 차단
- **보안**: `SECRET_KEY` 가 예시값이면 로그인 토큰 위조 가능 → 무작위 키 자동 생성(`backend/.secret_key`)

**추가 기능**
- 투자종목: 오늘 손익(종목별·통화별·원화 합계) + 종목 비중(원화 환산 평가금액 기준)
- 사이드바 하단: 국내/미국 장 운영 상태(장중·개장 전·장 마감·휴장) + 다음 개장 시각(한국시간)
- AI 추천 카드에서 바로 관심종목 추가
- 예측 검증: 지표별 적중률 (각 지표가 상승/하락 신호를 냈을 때 실제로 맞은 비율)
- 종목검색: 종목명 자동완성 (코드 몰라도 검색)

### 2026-11-20 — 새 PC 설치 안내 정리
- PROGRESS.md "최초 설치"·"다른 PC로 옮기기" 를 "새 PC 설치 (처음부터)" 하나로 통합: 필요한 프로그램(Git·Python 3.13·Node.js LTS), 실행 정책, clone 위치, `.env`/`stock_app.db`/`.secret_key` 복사 위치, 가상환경 위치(루트 `.venv` 로 통일), npm install, 폴더 구조
- 기존 "최초 설치" 에 프론트엔드 `npm install` 이 빠져 있던 것 보완, 가상환경 위치가 문서마다 달랐던 것(backend\.venv vs 루트 .venv) 통일

### 2026-11-20 — Docker 실행 지원
- `docker-compose.yml`, `backend/Dockerfile`(python:3.13-slim), `frontend/Dockerfile`(node:22-slim), `.dockerignore`, `start-docker.bat` 추가 → PC에 Python·Node 설치/버전 맞추기 불필요
- backend·frontend 폴더를 컨테이너에 그대로 연결: `.env`/`stock_app.db`/`.secret_key` 위치 동일, 코드 수정 자동 반영(Windows 폴더 감지를 위해 폴링)
- 포트는 `127.0.0.1` 에만 공개. `.env` 등 비밀 파일은 이미지에 포함하지 않음(.dockerignore)
- `vite.config.ts`: 프록시 대상을 `VITE_PROXY_TARGET` 환경변수로 (Docker 에선 backend 컨테이너), `VITE_POLL` 이면 파일 감지 폴링
- `requirements.txt` 에 `tzdata` 명시 (Windows·Docker 에서 Asia/Seoul 시간대 DB 보장)
- 검증: 이미지 빌드 → compose 기동 → 프론트(5173) 경유 로그인·장 상태·종목 검색·회원가입 차단·컨테이너 안 create_admin 동작 확인 (실제 KIS 호출은 미검증)

### 2026-11-20 — 설치 문서 정리 (방법별 분리)
- 직접 설치(venv)와 Docker 안내가 한 곳에 섞여 Docker 사용 중 `python -m venv` 를 실행하는 혼란 → `docs/` 폴더로 방법별 분리
  - `docs/setup-local.md` (회사 PC, 직접 설치), `docs/setup-docker.md` (집 PC, Docker)
- PROGRESS.md "자주 쓰는 명령어" 는 어느 PC가 어떤 방법인지 표 + 공통 명령(pull) + 방법별 켜기/끄기 표만 남김
- CLAUDE.md "앱 실행"·"최초 설치" 도 방법별로 나누고 docs 를 가리키도록 수정

### 2026-11-20 — 외부 데이터 요인 + 추천 매입가 + 뉴스 오류 수정 (commit `14ce352`)
- **뉴스 410 오류 수정**: `finance.naver.com/item/news_news.naver` 가 폐지(410 Gone) → 네이버 증권 모바일 API(`m.stock.naver.com/api/news/stock/{코드}`), 실패하면 Google 뉴스 RSS(종목명 검색)로 받고 출처를 요인 설명에 표시. 종목검색 화면 뉴스도 같은 모듈 사용(`market_data.get_news_naver` 삭제)
- **뉴스 판단 개선**: "우려 해소"·"흑자 전환"·"적자 축소" 같은 문구를 먼저 판단 (예전엔 '하락 우려 해소' 를 악재로 셈)
- **외부 데이터 요인** (`services/extras.py`, `.env` 키 있을 때만):
  - 거시환경 10점 (FRED, 전 종목): VIX 수준·추세, 하이일드 스프레드 20일 변화, 미 10년 금리 20일 변화, 장단기 금리차
  - 애널리스트 15점 (Finnhub, 미국 개별주): 최근 월 매수/보유/매도 의견 비율
  - 실적 10점 (Finnhub, 미국 개별주): 최근 4분기 EPS 예상치 상회 횟수 + 7일 내 실적발표 예정이면 ⚠ 경고
  - 공시 10점 (DART, 국내 일반 주식): 최근 14일 공시 제목 → 호재성(자사주 취득·공급계약·무상증자 등) / 악재성(유상증자·CB·최대주주변경·소송 등)
  - 호출 제한(Finnhub 무료 분당 60회) 때문에 화면 요청 안에서 기다리지 않고 백그라운드 큐로 수집. 수집 전엔 "수집 중 — 중립", 실패하면 "조회 실패 — 중립 (원인)". 시작 시 추천 후보 종목을 미리 수집 예약
- **추천 매입가** (`analysis._buy_zone`): 현재가 아래 지지선(20일선·60일선·볼린저 중심/하단·최근 20일 저점)과 ATR 로 계산
  - 65%↑ 지금 가격대 분할 매수 / 55~64% 가까운 지지선까지 눌리면 / 45~54% 1 ATR 이상 아래 지지선까지 관망 / 45% 미만 볼린저 하단·최근 저점에서 하락 멈춤 확인 후
  - 매입가·범위·현재가 대비 %·설명 표시. 손절가는 매입가보다 아래로 조정
  - AI 추천 카드(추천 매입가/목표가/손절가 3칸), 종목탐색 검색 카드, 관심종목(AI 추천 매입가), 투자종목(추가 매수 추천가), 종목검색 화면

### 2026-11-20 — 과거 90일 백테스트 + 하락확률 정렬 (commit `363898e`)
- **AI 추천 정렬 추가**: 하락확률 높은 순 / 낮은 순 (하락 확률 = 100 − 상승 확률). 카드에 하락 확률도 같이 표시
- **과거 90일 백테스트** (`services/backtest.py`): 최근 90일(달력) 거래일마다 **대상일 전날 종가까지의 일봉 130개만** 보고 예측 → 대상일 실제 등락으로 채점 (미래 데이터 미사용)
  - 대상: AI 추천 후보(국내 장기·미국 장기·미국 단기) + 관심종목 + 투자종목
  - 결과는 `stock_app.db` 의 `prediction_backtest` 테이블에 저장. 이미 계산한 날짜는 건너뜀 → 서버 시작 20초 후 + 하루 한 번 새 날짜만 추가
  - 뉴스·FRED·Finnhub·DART 는 과거 시점 기록이 없어 빼고 기술적 지표(RSI·MACD·볼린저·이평)만 사용
  - 틀린 이유 분석(시장 동반 등락·갭·거래량 급증·근거 지표)은 실제 예측과 같은 로직 (`prediction_log.grade()` 로 공통화)
  - 종목 데이터 조회 실패는 건너뛰고 화면에 "실패 N건" 으로 원인 표시
- **예측 검증 화면**: 기본 최근 90일, "실제 + 백테스트 / 실제 예측만 / 백테스트만" 선택 (같은 종목·날짜면 실제 예측 우선), 실제·백테스트 적중률 따로 표시, 종목별 적중률, 백테스트 실행 버튼·진행률, 목록은 서버에서 거르고 200건씩 "더 보기"

### 2026-11-20 — KIS 초당 호출 제한(EGW00201) 대응 (commit `34e8890`)
- 증상: 백테스트 중 `삼성바이오로직스(207940): KIS FHKST03010100 실패 (HTTP 500, EGW00201): 초당 거래건수를 초과하였습니다`
- `kis_api._get`: EGW00201 이면 1·2·3·4·5초씩 늘려가며 최대 5회 재시도(최대 약 15초). 기다리는 동안 **다른 KIS 요청도 같이 멈춤**(앱키 단위 제한이라), 이후 1분간 호출 간격 2배(0.07→0.14초) 후 원래 속도로
- 그래도 안 되면 `KISRateLimitError` (KISError 하위) — 화면에는 기존처럼 원인 표시
- 백테스트: 호출 제한으로 실패한 종목은 바로 실패 처리하지 않고 끝에 모아서 **10초 → 30초 → 60초 기다렸다가 그 종목만 다시 계산**. 세 번 다 실패하면 그때 "실패" 목록에 표시. 대기 중엔 진행 줄에 노란색으로 "초당 호출 제한 — N초 후 M종목 다시 계산" 표시
- 다른 오류(데이터 부족 등)는 재시도하지 않고 바로 표시

### 2026-11-20 — 학습형 예측 모델 + 종목탐색 자동 갱신 (commit `a55bd31`)
- 배경: 실데이터 백테스트에서 규칙 점수 적중률 49.6% (상승 판정 45.9%) — 동전 던지기 수준
- **학습 모델** (`services/ml_model.py`, numpy 로지스틱 회귀): 지표를 점수로 바꾸지 않고 값 그대로(최근 1·5·20일 수익률, RSI, MACD, 볼린저 위치, 5·20·60일선 이격, 거래량 배수, ATR, 당일 종가 위치, 시가 갭, 지수 1·5일 등락, 지수 대비 초과수익) + **국내는 간밤 미국장(S&P500·나스닥) 등락** 을 넣고 과거 약 2년(국내 KIS 일봉 500개, 미국 yfinance 2y)으로 "다음 날 상승 여부" 를 학습
  - 변형 3개: `US`, `KR`(간밤 미국장 반영 — 미국장 마감 후~한국장 시작 전에만 사용), `KR_base`(미국장 결과 반영 전)
  - **walk-forward 검증**: 최근 90일을 10거래일씩 나눠, 각 구간은 그 전에 결과가 나온 데이터로만 학습해 예측 (미래 누설 없음)
  - **채택 조건** (셋 다 만족해야 실제 화면에 사용, 아니면 기존 규칙 점수): ① 방향 적중률이 동전 던지기보다 통계적으로 높음(단측 95%) ② 상승/하락 판정 30건 이상 ③ 판정 적중률이 같은 기간 규칙 점수보다 높음
  - 실시간: 학습 모델 확률 + 뉴스(±3%p)·거시(±2)·애널리스트(±3)·실적(±2)·공시(±3) 소폭 보정. "근거 자세히" 맨 위에 "학습 모델" 요인(주요 근거 3개, 백테스트 적중률), 미채택이면 사유 표시
  - 매일 백테스트 때 재학습. 지수 일봉은 10분마다 갱신
- **장 시작 전 자동 갱신**: 국내 거래일 08:20~08:58 사이 서버가 켜져 있으면 국내 대상 종목(추천 후보·관심·투자)을 간밤 미국장 반영해 다시 예측·기록 (출처 "장전 자동") → 이 예측이 채점됨
- **백테스트 개편**: 같은 날짜를 규칙 점수/학습 모델/(국내) 장 시작 전 모델로 모두 계산해 저장 (`rule_probability`, `model_probability`, `preopen_probability`, `method` 컬럼 추가). 예전 기록(method 없음)은 자동 삭제 후 재계산. 실제 예측 기록에도 같은 컬럼 저장
- **예측 검증 화면**: "예측 방식별 적중률" 카드(판정 적중률·상승/하락 판정·방향 적중률·판정 비율) + 변형별 학습 모델 사용 여부와 사유, 백테스트 진행 단계 표시
- **AI 추천 정렬**: 상승확률 높은 순 / 하락확률 높은 순만 남김 (낮은 순은 반대 정렬과 같아서 삭제)
- **종목탐색 자동 갱신**: 순위 목록 10초마다(백엔드 캐시 국내 8초·미국 30초), 마지막 갱신 시각 표시. 검색 카드도 15초마다 갱신(현재가 실시간 반영 후 확률 재계산)
- 가짜 데이터 검증: 패턴을 심은 데이터 → 국내(장 전) 67%·미국 61% 로 학습·채택, 완전 무작위 데이터 → 방향 적중률 49~50% 로 모두 미채택 (누설 없음 확인)

### 2026-11-20 — 실데이터 백테스트 결과 기록 + 문구 수정 (commit `1035382`)
- 실데이터 첫 결과 (최근 90일, 61종목, 3,791건): 규칙 점수 판정 49.5%·방향 50% / 학습 모델(장중·마감 후 기준) 판정 53.1%·방향 50.3% / **국내 장 시작 전 모델(간밤 미국장 반영) 판정 56.6%·방향 55.4% → 채택(사용 중)**
- 미국 모델(방향 48.8%), 국내 장중/마감 후 모델(방향 52.0% < 기준 52.1%)은 우연 수준을 못 넘어 미사용 → 규칙 점수 유지
- 예측 검증 화면의 백테스트 설명이 "기술적 지표만" 으로 남아 있던 것을 학습 모델 포함 설명으로 수정

### 2026-11-20 — 클라우드 서버 배포 (commit `1ae8c2a`)
- 목적: PC 를 켜두지 않고 24시간 운영 (08:20 장 시작 전 예측·채점·백테스트)
- 조사: Render·Koyeb 등 무료 PaaS 는 유휴 시 잠듦/파일 초기화 → 부적합. 무료로 계속 켜지는 건 Oracle Cloud Always Free VM(2026-08부터 Ampere 2 OCPU/12GB 한도)·Google Cloud e2-micro 정도 → Oracle 한국 리전 선택 (KIS 를 국내 IP 에서 호출) — *이후 무료 가입 목록에 한국 리전이 없어 일본 오사카·도쿄로 변경, 현재 기준은 docs/setup-cloud.md*
- `docker-compose.cloud.yml` + `deploy/` (Dockerfile.web: React 빌드 → Caddy, Caddyfile: 자동 HTTPS·보안 헤더·basic auth·/api 프록시, setup-server.sh: Docker 설치·스왑·iptables 80/443·도메인/비밀번호·매일 백업 cron·실행, update.sh, backup.sh: SQLite 온라인 백업 14개 보관)
- 보안: backend 비공개, 앱 로그인 앞 basic auth, 로그인 5회 실패 시 IP 15분 차단(`auth.py`), FastAPI 문서는 /api 밖이라 비공개
- 문서: `docs/setup-cloud.md` (가입·VM·DuckDNS·SSH·배포 키·파일 복사·설치·백업·문제 해결)
- 이 환경에서 Docker 로 검증: 두 이미지 빌드, 비밀번호 없으면 401, 화면/SPA 경로/`/api` 프록시 정상, http→https 리다이렉트, 보안 헤더, 로그인 차단(5회 실패 → 429, 다른 IP 는 정상)

### 2026-11-20 — Oracle 유휴 회수 대응 (commit `32ead00`)
- 공식 기준 확인: 7일간 CPU 95퍼센타일·네트워크·메모리(A1 전용) 사용률이 **모두** 20% 미만이면 회수 → 하나만 넘으면 됨
- 측정: 백엔드 메모리 약 200MB(대기)~310MB(백테스트 중) → VM 을 1 OCPU/2GB 로 만들면 OS·Docker·Caddy 포함 35~45% → 회수 대상 아님. 문서의 권장 사양을 6GB → 2GB 로 변경
- CPU 를 일부러 돌리는 방식은 하루 한 번으로는 95퍼센타일 기준을 못 넘고(하루 약 72분 이상 필요) 자원 낭비라 채택 안 함
- `setup-server.sh` 마지막에 현재 메모리 사용률 출력

### 2026-11-20 — Oracle Ampere 자리 부족 대응 (commit `68d9f0f`)
- 증상: VM 생성 시 `Out of capacity for shape VM.Standard.A1.Flex in availability domain AD-1` (오사카)
- `deploy/oci-launch-retry.sh` (Oracle Cloud Shell 에서 실행): 공개 서브넷 없으면 VCN·인터넷 게이트웨이·서브넷 생성 → 80/443(+UDP 443) 허용 보안 목록 `stock-web` 생성·연결 → SSH 키 생성 → A1.Flex 1 OCPU/2GB Ubuntu 24.04 생성을 90초마다 재시도(429 면 5분 대기, 한도 초과·기타 오류는 중단) → 공인 IP 출력. 이미 VM 이 있으면 건너뜀
- 가짜 oci 명령으로 흐름 검증 (자리 없음 2회 → 3번째 성공, 보안 목록·서브넷 연결 호출 확인). 실제 Oracle 에서는 미검증
- 실제 Cloud Shell 실행: 네트워크·80/443 규칙 생성까지 성공, SSH 키 생성에서 `ED25519 keys are not allowed in FIPS mode` → RSA 4096 키(`~/.ssh/oci_rsa`)로 변경 (commit `eaee55c`)
- 첫 시도가 "요청이 너무 잦음(429)" 으로 분류됨 → 오류 응답의 opc-request-id 안에 '429' 글자가 있어도 잘못 걸릴 수 있어 `TooManyRequests` 또는 `"status": 429` 일 때만 429 로 판단하도록 수정, 시도마다 Oracle 오류 메시지 표시
- 저장소가 공개(public)임을 확인 → setup-cloud.md: 서버는 https 로 clone(배포 키 불필요), Cloud Shell 은 curl 로 스크립트 받기

### 2026-11-21 — 화이트/다크 모드 + 알려진 이슈 정리 (commit `2a89af6`)
- **화이트/다크 모드**: 사이드바 아래 "화이트 모드 / 다크 모드" 버튼 (로그인 화면은 오른쪽 위). 선택은 브라우저에 저장, 처음엔 OS 설정을 따름
  - 화이트 모드 색: 바탕 `#F5F5F5`·카드 `#FFFFFF`, 버튼·강조 파랑 `#006CE1`, 사이드바 진회색 `#4F4F4F`
  - `index.css` 의 `:root[data-theme="light"]` 변수만 바꾸는 방식. 화면 곳곳의 고정색 옅은 배경(rgba)을 테마 색 기반 `color-mix` 로 바꿔 두 테마 모두 맞게 함
- **자동 예측 기록** (`services/scheduler.py`): 국내 장 마감 후(15:40~16:20 KST)·미국 장 마감 후(16:10~16:50 ET)·국내 장 시작 전(08:20~08:58, 기존) 에 대상 종목 예측을 자동 기록 → 화면을 안 열어도 매일 채점 대상이 쌓임
- **AI 추천 첫 로딩 대기 제거**: 기본 데이터(일봉·뉴스)를 14분마다 백그라운드에서 미리 계산 (갱신 중에도 기존 캐시로 응답)
- **외부 데이터 수집 결과 파일 저장** (`extras_cache.json`): 재시작 후 "수집 중" 없이 바로 사용 (유효기간 지난 값·오류는 저장/복원 안 함)
- **미국 PER/PBR**: KIS 해외주식 현재가상세(HHDFS76200200)로 조회, 12시간 캐시, ETF 제외. 실패하면 그 종목만 PER 표시 안 함(로그). 장기 적합도 계산에도 반영
- **새해 첫 거래일 국내 10:00 개장** 반영 (장 운영 상태·채점 시각)
- 해결된/낡은 이슈 정리 (뉴스 문구 판단, SECRET_KEY 첫 실행, 백테스트 설명·호출 수 중복 항목)

### 2026-11-21 — 대시보드 시세 출처·정확도 + 상단 바 (commit `847a3b6`)
- 사용자 이중검증에서 대시보드 값이 실제와 다름: 코스피 앱 5,137.89(+1.39%) vs 실제 4,869 / 엔비디아 앱 125.53 vs 130.09 / 애플 342.56 vs 344.92
- 원인
  - 대시보드는 전부 Yahoo Finance(yfinance) 일봉.
  - **Yahoo 의 ^KS11·^KQ11 은 최신 거래일이 하루 늦게 들어오는 경우가 있어** 전날 값이 보였음.
  - 미국 종목은 정규장 종가였는데, 비교한 값은 장 마감 후 **애프터마켓 가격**이었던 것으로 보임 (토 09:52 KST = 미국 금 애프터마켓 중).
- 수정
  - 코스피·코스닥 = **KIS 업종 현재지수(FHPUP02100000)** 로 변경. 실패하면 Yahoo 로 대체하지 않고 "조회 실패 — 원인" 표시.
  - 모든 카드에 **출처·기준일** 표시 ("KIS 실시간 · 11/20", "Yahoo · 11/20 종가"). Yahoo 날짜가 최신 거래일보다 늦으면 "⚠ 최신 아님".
  - 빅테크·ETF: "11/20 종가 $125.53" 옆에 **애프터마켓/프리마켓 가격과 종가 대비 %** 따로 표시. yfinance 5분봉 prepost 의 마지막 값이고, 정규장 시간이면 표시 안 함.
  - 학습 모델의 지수 특징값도 코스피·코스닥 최신 거래일 값을 KIS 실시간 지수로 채움(`ml_model._patch_kr_index`) → Yahoo 지연 때문에 국내 학습 모델이 "특징값 부족"으로 빠지던 문제 방지.
- **상단 바**: 화이트/다크 모드·로그아웃 버튼을 사이드바 맨 아래에서 페이지 오른쪽 위(새로고침 위)로 이동, 사용자 이름 표시

### 2026-11-21 — 하드코딩 자체검증·가짜 캘린더 삭제, 모델 결합, 속도 개선 (commit `cb9b9e9`)
- **하드코딩 자체검증**
  - 저장소 전체에서 화면 숫자(5137·4869·6910·125.53 등)와 가격 직접 대입을 검색 → 코드에는 없음 (PROGRESS.md 기록만).
  - 대시보드 값은 `market_data.py` 에서 매번 KIS·yfinance 로 받음.
  - **발견·삭제: 경제 캘린더 가짜 데이터**
    - Finnhub 키가 없거나 호출이 실패하면, 손으로 적은 과거 일정·가짜 발표치·"AI 해설"(`_get_mock_calendar`)을 조용히 보여주고 있었음.
    - Finnhub 경제 캘린더는 유료 기능일 가능성이 높아, 실제로는 계속 가짜가 보였을 수 있음.
  - 수정: Finnhub → 안 되면 **FRED 공식 발표 일정**(무료, CPI·고용·GDP·PCE·FOMC·PPI·소매판매·JOLTS·실업수당·미시간대).
    - 출처와 Finnhub 실패 사유를 화면에 표시. 둘 다 안 되면 502 오류.
    - 발표치·예상치가 둘 다 숫자일 때만 "예상 상회/하회/부합" 계산.
- **상단 바 위치**: 페이지 내용 폭 안이 아니라 창 오른쪽 끝으로 이동
- **모델 + 규칙 결합(앙상블)·보정** (`ml_model.stack_fit`)
  - walk-forward 모델 확률(logit)과 규칙 점수 확률을 로지스틱 회귀로 결합. 백테스트 기간을 시간순 5구간으로 나눠, 앞 구간으로 결합 → 다음 구간 예측 (미래 누설 없음).
  - 실력만큼만 반영되고, 실력이 없으면 50% 근처로 모임.
  - 사용 조건: 모델 가중치 > 0, 방향 적중률 > 50%, 판정 30건 이상, 판정 적중률이 50%와 규칙보다 높음.
  - 실시간 우선순위: 결합 → 모델 단독(엄격한 채택) → 규칙 점수.
  - 가짜 데이터 검증: 무작위 데이터에서는 셋 다 사용 안 함. 패턴 데이터에서는 국내(장 전)·미국 결합 사용, 패턴 없는 KR_base 는 사용 안 함.
  - 백테스트·실제 기록에 `combo_probability`, `preopen_combo_probability` 컬럼 추가. 예측 검증 "방식별 적중률" 에 결합 2줄 추가.
  - 예전 백테스트 기록은 결합 값이 없어 자동 재계산.
- **속도**
  - AI 추천 15초 갱신의 국내 현재가: 종목마다 KIS 1회 → **멀티종목 시세(FHKST11300006) 30종목당 1회** (55종목 55회 → 2~3회). 멀티 호출이 실패하거나 빠진 종목만 종목별 현재가로 다시 조회.
  - 분석 결과 메모: 입력(일봉 마지막 2개·뉴스·외부데이터·모델)이 같으면 재계산 안 함 (90종목 2.0초 → 0.01초, 장 마감 후·가격 그대로인 종목)

### 2026-11-21 — 50% 기준 채점, 하락확률 정렬 표시, 극단값 과신 수정, 스팩 제외 (commit `9f98d99`)
- **채점 기준 변경**
  - 상승 = 확률 50% 초과, 하락 = 50% 미만. 모든 예측을 둘 중 하나로 채점하고, 정확히 50% 만 제외. 예전에는 55% 이상·45% 이하만 채점하고 사이는 "중립".
  - 저장된 예전 기록도 화면에서는 새 기준으로 다시 채점 (`prediction_log.outcome_of`).
  - 55/45 는 "확신 예측" 으로 방식별 비교표에만 남김.
- 상승/하락 예측 적중률은 서로 다른 묶음의 적중률이라 합이 100이 아님 → 카드에 "틀림 %"(= 100 − 적중률)를 같이 표시해 각 묶음 안에서 합 100 이 되게 함
- **하락확률 높은 순 정렬**
  - 카드의 큰 막대·숫자를 하락 확률로 바꿔 표시 (하락 확률이 높을수록 빨강).
  - 정렬은 15~85% 로 자르기 전 값(`probability_exact`) 기준이라, 같은 85% 끼리도 순서가 정해짐.
- **극단값 과신 수정**
  - 증상: 금요일 미국장 급락(나스닥 −5.3%) 다음 국내 종목이 전부 상승 15%·하락 85% 로 똑같이 나옴.
  - 원인: 직선(로지스틱) 모델이 학습 범위 밖 극단값을 그대로 키움.
  - 수정: `ml_model.fit` 이 특징값별 학습 데이터 1~99% 범위를 기억하고, 예측 때 범위 밖 값은 끝값으로 자름 (예: −5.3% → 학습 범위 끝 −2.3% 로 계산 → 25%).
  - 다음 백테스트(서버 시작 시)에 재학습되어 적용.
- **AI 추천에서 스팩 제외**: 탭 삭제 + 단기 추천(거래량 급증) 후보에서 스팩 제외

### 2026-11-21 — 뉴스 클릭 시 원문 기사로 이동 (commit `872170e`)
- AI 추천 카드의 뉴스 제목을 누르면 새 탭에서 원문 기사가 열림 (`components/common/NewsLink.tsx`)
  - 링크: 네이버 뉴스 / Google 뉴스 / Yahoo.
  - http·https 링크만 허용, `noopener noreferrer`.
  - 링크가 없으면 일반 글자로 표시하고, 마우스를 올리면 언론사·날짜 표시.
- 종목검색 화면의 뉴스 목록도 같은 링크 검사 적용
- 참고 (예측에 들어가는 것):
  - 가격·거래량·지수(국내는 간밤 미국장) 기반 학습 모델/규칙 점수.
  - 뉴스 분위기·FRED 거시(VIX·하이일드·금리)·애널리스트·실적·공시는 소폭 반영.
  - 7일 내 실적발표는 경고만 표시.
  - FOMC·CPI 발표일·옵션 만기일(마녀의 날)은 아직 예측에 안 들어감.

### 2026-11-21 — 변동성 이벤트 경고 + 외국인·기관 수급 (commit `b688bb3`)
- **변동성 이벤트 경고** (`services/events.py`, 확률은 안 바꾸고 경고만)
  - 옵션 만기일 (날짜 규칙으로 계산, 휴장이면 앞 거래일):
    - 국내: 매월 둘째 목요일, 3·6·9·12월은 "네 마녀의 날".
    - 미국: 매월 셋째 금요일, 3·6·9·12월은 "쿼드러플 위칭".
  - 미국 주요 지표 발표 (FRED 공식 발표 일정, 6시간마다 갱신, 중요도 high: CPI·고용·GDP·PCE·FOMC):
    - 미국: "발표일 — 변동성 주의".
    - 국내: "간밤 미국 ○○ 발표 결과가 반영되는 날" / "오늘 밤 미국 ○○ 발표 예정".
  - AI 추천 카드에 노란 배지, 요약·경고 목록에도 표시.
- **외국인·기관·개인 수급** (`services/flows.py`, `models/flow.py` → `investor_flow` 테이블)
  - KIS 주식현재가 투자자(FHKST01010900)로 일별 순매수 수량 수집. KIS 가 최근 약 30거래일만 줘서 DB 에 쌓음:
    - 백테스트 때 국내 대상 종목 전부 수집.
    - 매일 18:10~18:50 KST 수집 (스케줄러 `flow_kr`).
    - 서버 시작 때 DB 에서 불러옴.
  - AI 추천 카드: "수급 5일 · 외국인 +13.6만주 · 기관 −12.5만주 · 개인 −30.0만주".
  - 학습 모델 특징값 추가: 외국인·기관 순매수 ÷ 20일 평균 거래량 (전일·5일 합). 새 변형 `KRF`(장 시작 전 + 수급), `KRF_base`(장중·마감 후 + 수급).
    - 기존 변형과 같은 walk-forward 검증·채택 조건을 통과해야 사용.
    - 실시간은 수급 변형 → 수급 없는 변형 순서로, 검증 통과 + 오늘 특징값이 다 있는 첫 변형을 사용.
  - 가짜 데이터 검증: 수급에 패턴을 심으면 KRF 방향 67.7% 로 학습·사용. 패턴이 없으면 사용 안 함.
  - **실데이터로는 약 2~3개월 쌓여야 학습·검증 가능** (학습 800건 + 검증 구간 필요). 그 전에는 예측 검증 화면에 쌓인 건수 표시.

### 2026-11-23 — AI 챗봇 (commit `e80f88a`)
- *(이후 규칙 기반으로 교체, 챗봇 페이지도 오른쪽 아래 위젯으로 변경 — 아래 2026-11-23 항목들 참고)*
- 사이드바 "AI 챗봇" (`pages/Chat.tsx`, `api/routes/chat.py`, `services/chatbot.py`)
  - Claude API (anthropic SDK 2.x, `claude-opus-5-5`, effort medium) + tool runner.
  - Claude 가 질문에 맞춰 앱 데이터를 직접 조회 (도구는 전부 읽기 전용):
    - 오늘의 매수·매도 후보: AI 추천 장기 + 단기 후보
    - 종목 상세: 확률·추천 매입가·목표가·손절가·근거·수급·뉴스
    - 내 투자종목 손익·전망 / 관심종목
    - 시장 지수·빅테크 시간외
    - 예측 적중률·모델 사용 상태
    - 옵션 만기·미국 지표 발표 일정
  - 지시(system):
    - 숫자는 도구 결과만 쓰고, 오류는 그대로 말함.
    - 추천에는 "언제·얼마에 사고(추천 매입가) 언제 팔지(목표가·손절가)" + 근거 + 주의(이벤트) + 실제 적중률을 붙임.
    - "확실한 종목" 요청에는 근거가 가장 겹치는 후보를 고르되, 확실하지 않은 이유를 함께 말함.
  - 현재 시각(한국시간)·장 상태는 마지막 질문 앞에 붙임 (system 은 고정해 프롬프트 캐시).
  - 안전 정책 거절 시 서버가 다른 모델로 이어서 처리 (`fallbacks="default"`).
  - 대화 기록은 브라우저(localStorage)에 최근 40개, 요청에는 최근 20개.
  - 예시 질문 버튼, 조회한 도구 표시, 진행 시간 표시, 간단한 마크다운(표·목록·굵게) 표시.
- `ANTHROPIC_API_KEY` 없으면 화면에 발급·설정 방법 안내. 키 오류·한도 초과·연결 실패는 원인 메시지로 표시 (다른 답으로 대체 안 함)
- **새 패키지 `anthropic`** → 직접 설치 PC 는 `pip install -r requirements.txt` 필요 (Docker·클라우드는 재빌드 때 자동)
- 가짜 Claude API 서버로 흐름 검증: 도구 3개 호출 → 결과 전달 → 답변, 요청에 모델·effort·fallbacks·캐시 설정 포함 확인. 실제 API 로는 미검증

### 2026-11-23 — 화면 속도 개선: 받은 데이터부터 바로 표시 (commit `d7bce43`)
- 증상: 대시보드를 비롯한 모든 화면이 데이터를 다 받을 때까지 "로딩 중"으로 오래 비어 있음
- **브라우저에 마지막 데이터 저장** (`frontend/src/api/persist.ts`, `api/queryClient.ts`)
  - 성공한 조회 결과를 localStorage(`rq-cache-v1`)에 저장 → 새로고침·재접속하면 마지막 데이터가 즉시(0.1초) 보이고 뒤에서 최신 값으로 바뀜
  - 24시간 지난 값은 버림. 검색 자동완성·챗봇 상태는 저장 안 함. 로그아웃·로그인·로그인 만료 때 지움
  - 화면 이동 후 돌아와도 받은 데이터를 버리지 않음 (React Query gcTime 24시간)
  - 각 화면에 "HH:MM:SS 기준 · 최신 데이터 받는 중…" 표시 (`components/common/FetchStatus.tsx`). 갱신 실패 시 이전 값을 보여주면서 "⚠ 갱신 실패 (이전 데이터)"
- **대시보드 구역별 조회**: `/api/market/overview/{kr_indices|global_indices|bigtech|etfs}` 를 따로 받아 먼저 온 구역부터 표시 (느린 Yahoo 가 KIS 국내 지수를 막지 않음). 아직 안 온 구역은 자리 표시
  - 빅테크·ETF 의 일봉과 시간외 5분봉을 동시에 받음 (전에는 순서대로)
  - 서버 시작 2초 뒤 대시보드 데이터를 미리 받아 둠
- **서버 캐시: 기존 값 먼저 주고 뒤에서 갱신** (`backend/app/core/swr.py` SWRCache)
  - 대시보드 구역(60초 / 6시간까지 이전 값), 경제 캘린더(1시간 / 하루), AI 추천 현재가 재계산(10초 / 30분), 스크리너(국내 8초 / 1분, 미국 30초 / 3분)
  - 응답에 `updated_at`·`refreshing`·`refresh_error`. 화면은 `refreshing` 이면 3초 뒤 다시 받아 새 값으로 교체
  - 값이 없거나 너무 오래됐으면 기다림, 그때 실패하면 오류 그대로(빈 값으로 숨기지 않음). 같은 조회가 동시에 와도 한 번만 실행
  - 관심종목·투자종목 분석: 같은 목록이면 15초 안 재요청·동시 요청은 한 번만 분석
  - AI 추천 기본 데이터(14분마다 갱신)가 바뀌어도 이전 결과를 지우지 않음 → 갱신 직후에도 대기 없음
- **KIS 호출 우선순위**: 자동 예측 기록·추천 미리 계산·백테스트·채점·수급 수집(백그라운드)은 화면 요청이 KIS 차례를 기다리는 동안 양보 (`kis_api.mark_background`)
  - 전에는 백그라운드가 종목 수십 개를 받는 동안 대시보드·관심종목 조회가 그 뒤에 줄 섰음. 테스트: 백그라운드 20건 대기 중 화면 요청 0.08초 (전에는 약 0.9초+)
- **예측 검증**: 장 끝난 예측 채점을 최대 2초만 기다리고 기존 기록을 먼저 보여줌 → 채점이 끝나면 화면이 5초마다 다시 받아 자동 반영
- 검증: 느린 가짜 서버(구역별 0.3/1.5/4/6초)로 브라우저 확인 — 국내 지수 0.3초, 해외 지수 1.5초에 먼저 표시, 새로고침 시 저장 데이터 0.12초 표시, 콘솔 오류 없음. 실제 KIS·Yahoo 로는 미검증 (이 환경에서 Yahoo 차단)

### 2026-11-23 — 챗봇을 규칙 기반으로 변경 (Claude API 제거) (commit `022bff2`)
- 요청: 챗봇 추가 후 느려진 것 같음 → AI 대신 규칙 기반으로, `.env` 의 챗봇 설정 제거
  - 참고: 코드상 예전 챗봇도 메시지를 보낼 때만 동작해 다른 화면을 느리게 하진 않았음 (AI 답변 자체가 10~60초 걸렸던 것)
- `services/chatbot.py` 전면 교체: 질문 키워드로 의도를 고르고 앱 데이터를 조회해 정해진 형식(표·목록)으로 답변. 외부 API·과금 없음
  - 의도 순서: 종목명·코드 정확 일치 → 투자종목 → 관심종목 → 매도·하락 → 매수·추천 → 적중률 → 이벤트 → 시장 → 종목명 일부(3글자 이상) → 사용법 안내
  - "국내/미국" 시장 필터, "3개" 개수. "매수 추천 … 언제 팔지" 는 매수 (매도·하락·위험 같은 강한 단어가 있을 때만 매도 쪽)
  - 매수 후보는 상승 확률 50% 초과만 (추천 매입가·목표가·손절가 표), 매도·주의 후보는 50% 미만만 (보유 중이면 "비중 축소 검토")
  - 종목 분석: 확률·신호·추천 매입가·목표가·손절가·RSI/PER/PBR·수급·근거·뉴스·경고. 투자종목: 총손익 + 종목별 의견(손절가 이하 표시)
  - 추천·종목 답변에 최근 90일 실제 적중률 한 줄 (55% 미만이면 "참고 수준")
  - 마지막 질문만 보고 답함 (앞 대화는 기억 안 함). "AI"·"ETF"·"CPI" 같은 단어는 종목코드로 보지 않음
  - 응답 속도: 데이터가 캐시돼 있으면 수 ms (가짜 데이터로 9가지 질문 확인)
- 제거: `anthropic` 패키지(requirements.txt), `ANTHROPIC_API_KEY`·`CHAT_MODEL`·`CHAT_EFFORT` 설정, 화면의 API 키 안내
- **`.env` 에 모르는 값이 있어도 서버가 시작되도록** (`config.py` `extra = "ignore"`) — 전에는 `.env` 에 안 쓰는 줄이 있으면 시작 실패(extra_forbidden)
- 메뉴 이름 "AI 챗봇" → "챗봇"

### 2026-11-23 — AI 추천·종목탐색 탭 순서 (commit `de570f5`)
- AI 추천: "단기/스윙 추천" 탭을 앞으로, 처음 열면 단기/스윙이 보임. 서버도 단기 후보를 먼저 미리 계산
- 종목탐색: 탭 순서 거래대금 → 급등 → 급하향 → 거래량 급증, 처음 열면 거래대금

### 2026-11-23 — 국내 종목 뉴스 근거: 해외 주요 매체만 반영, 네이버는 참고, 공시 비중 2배 (commit `09fd29e`)
- 요청: 네이버 뉴스는 믿음이 안 감 → 해외 매체 기사 사용, 네이버 뉴스는 확률 비중에서 빼고 보여주기만
- **해외 영문 기사 = 확률 반영** (`news.py`): Yahoo Finance 종목 뉴스(`005930.KS`) + Google 뉴스 영문 검색(영문 회사명, 최근 14일)
  - 신뢰 매체만 남김 (`TRUSTED_FOREIGN`): Reuters, Bloomberg, CNBC, FT, WSJ, Nikkei Asia, AP, Barron's, MarketWatch, The Economist, Investing.com, Yahoo Finance, Korea Herald, Korea JoongAng Daily, Korea Times, Yonhap(영문)
  - Simply Wall St.·MarketBeat 같은 자동 생성·홍보성 사이트 제외, 같은 기사 중복 제거, 30분 캐시
  - 영문 회사명은 Yahoo 에서 한 번 받아 `backend/app/data/kr_en_names.json` 에 저장 (KIS 종목마스터에 영문명 없음). 짧은 이름(KT 등)은 "Korea" 를 같이 검색
  - 대형주 위주라 **중소형주는 해외 기사가 거의 없음 → 뉴스 요인 미반영** (중립 7점으로 메우지 않고 점수 계산에서 빠짐, 근거에 "반영 안 함" 표시)
  - 영문 호재/악재 단어 추가 (falls short, misses, climb, record high 등)
- **국내 기사 = 보여주기만** (확률 0): 네이버 → 실패 시 Google 뉴스(한국어). 신뢰 언론사만 남김 (`TRUSTED_KR`: 연합뉴스, 연합인포맥스, 한국경제, 매일경제, 서울경제, 머니투데이, 이데일리, 뉴스1, 뉴시스, 조선비즈)
- **DART 공시 비중 2배**: 규칙 점수 10 → 20점, 학습 모델 사용 시 보정 ±3 → ±6%p. 악재 공시 키워드 추가 (감사의견 거절·부적정·한정, 투자경고·투자위험, 실질심사, 채무불이행, 파산, 계약해지, 손상차손 등), 호재 추가 (기술이전, 품목허가, 임상시험계획승인)
- 화면: 기사 앞에 `[Reuters]` 같은 매체 이름, 국내 기사는 "참고" 표시. 종목검색 뉴스 카드에 반영 기준 안내. 챗봇 종목 답변도 같은 표시
- 검증: 가짜 출처 데이터로 확인 — 대형주(해외 2건 반영, 찌라시·Simply Wall St.·MarketBeat 제외, 중복 제거), 중소형주(뉴스 미반영), 해외 조회 실패(미반영 + 사유 표시). 실제 Yahoo·Google·네이버로는 미검증 (이 환경에서 차단)

### 2026-11-23 — 매집·바닥 다지기 탐지, 테마별 주식, 챗봇 오른쪽 아래로 (commit `ad4bbf6`)
- **매집 탐지** (사이드바 "매집 탐지", `services/accumulation.py`)
  - 급등 전 흔한 "몇 주~몇 달 좁은 횡보 + 조용한 거래량 증가" 패턴을 국내 전 종목(일반 주식, 스팩 제외)에서 100점 점수로
  - 요소: 횡보 25(60일 가격 범위) · 변동성 축소 15(최근 20일 변동폭 / 그 전 40일) · OBV 매집 20(가격 제자리 + OBV 증가) · 거래량 꿈틀 15(5일 거래량 1.5배, 가격 ±8% 안) · 저점 상승 10 · 바닥권 15(200일 범위 아래 35%)
  - 제외: 최근 20일 이미 +25% 이상(출발함), 20일 평균 거래대금 1억 미만, 상장 120거래일 미만
  - **검증**: 과거 각 날짜에 그날까지 데이터로만 점수 → 이후 20거래일 안 +20% 도달률을 점수 구간별(50/60/70/80+)로 전체 평균과 비교("기준 대비 n배"). 1.3배 이상이면 의미 있는 신호, 1.1 미만이면 "믿지 마세요" 표시
  - 미래 데이터 미사용 테스트: 이후 가격을 바꿔도 그 날까지 점수 동일 확인. 가짜 데이터에서 바닥 다지기 패턴 65점 / 무작위 15점
  - KIS 일봉 200개 × 약 2,500종목 → 실서버 7~10분 (모의서버는 1시간+). 백그라운드 우선순위라 화면 조회는 안 느려짐
  - 실행: 국내 거래일 16:30 이후 하루 1회 (오늘 결과 있으면 건너뜀), 결과가 아예 없으면 서버 시작 2분 뒤, 화면의 "지금 다시 계산"
- **테마별 주식** (사이드바 "테마별 주식", `services/themes.py`)
  - 테마 분류는 네이버 증권 테마 화면(KIS 에 테마 없음)을 하루 1번 읽어 저장. 종목코드는 KIS 종목마스터로 확인한 것만 (영문 섞인 새 코드 0035S0 형식 지원)
  - 테마별 오늘 평균 등락률·상승/하락 수·+5% 이상 수·주도주는 KIS 멀티종목 시세로 직접 계산 (60초 캐시, 이전 값 먼저 표시)
  - 평균 등락률순(기본)/강세 종목 수순/이름순, 테마 이름 검색. 테마 클릭 → 종목별 현재가·등락률·거래량·매집 점수·다른 테마·관심 추가, 종목 클릭 → 시세·전망 카드
- **챗봇**: 사이드바 메뉴·페이지 삭제 → 모든 화면 오른쪽 아래 떠 있는 버튼 (`components/common/ChatWidget.tsx`, Esc 로 닫기). "매집 종목", "로봇 테마", "삼성전자 테마", "휴림로봇 매집 점수" 질문 추가
- 검증: 네이버 화면 형식의 예시 HTML·가짜 KIS 로 테마 파싱(&amp; 처리, 중복·없는 코드 제거)·스캔·API·챗봇 확인, 가짜 서버로 세 화면 브라우저 확인(콘솔 오류 없음). **실제 네이버·KIS 로는 미검증** (이 환경에서 차단)

### 2026-11-23 — 테마가 안 나오던 문제 수정: 네이버 모바일 API 로 변경 (commit `15eb1d7`)
- 증상: 테마별 주식 화면 "테마 목록을 읽지 못함 (0개)"
- 원인: 네이버가 예전 테마 화면(`finance.naver.com/sise/theme.naver`, `sise_group_detail.naver`)을 새 사이트 `stock.naver.com` 으로 옮김 → 302 이동 후 JavaScript 로 그리는 화면이라 HTML 에 테마 링크가 없음
- 수정: 같은 데이터를 JSON 으로 주는 네이버 증권 모바일 API 사용 (뉴스에 이미 쓰는 `m.stock.naver.com`)
  - 테마 목록 `/api/stocks/theme?page=N&pageSize=100` (전체 개수 totalCount 만큼 페이지), 테마 종목 `/api/stocks/theme/{번호}?page=N&pageSize=100`
  - 덤으로 **테마 설명**과 **종목별 편입 사유**(예: "로봇청소기 핵심부품 공급")를 받아 화면에 표시
- 테마를 받는 동안(서버 시작 1분 뒤부터 1~2분) 화면에 진행 상황 표시, 5초마다 자동 재확인
- **실제 네이버 API 로 확인**: 테마 265개 전부 성공(실패 0), 약 2분, 가장 큰 테마 146종목(페이지 넘김 정상), 로봇 테마 77종목(휴림로봇·코스모로보틱스·빅웨이브로보틱스 0035S0 등)

### 2026-11-23 — md 문서 정리 + "테스트 후 반영" 규칙 (commit `126d328`)
- **규칙 추가**: 수정 → 충분한 테스트 → push → PC·서버에서 pull. CLAUDE.md 에 "테스트 후 반영 규칙"(백엔드 compileall·import, 프론트 `npm run build`, 바꾼 기능 직접 실행, 실행 방법별 영향, 문서 경로 대조, PROGRESS `검증:` 줄·실서버 미검증 표시), PROGRESS.md 맨 위·docs 의 pull 안내에 요약
- **코드와 달랐던 부분 수정**
  - README.md: 가상환경 없이 `pip install` 하던 옛 절차 → 3가지 실행 방법(docs)으로 안내, TOTP 발급 `GET` → `POST /api/auth/setup-totp`, API 키 용도 갱신
  - CLAUDE.md: 없는 `LoadingSpinner` 삭제, `Layout.tsx` 위치(components/common), 빠진 컴포넌트(ChatWidget·Markdown·ThemeToggle·FetchStatus·NewsLink)·`/volume-surge`·`/test/kis`·`/api/health`·`TOTP_ISSUER`, lifespan 의 `flows.load_all`·`market.warm_overview`, setup-cloud.md 안내 추가
  - PROGRESS.md: 실행 방법 표에 클라우드 추가, 학습 모델 파일에 `KRF`·`KRF_base` 추가, 규칙 기반으로 바뀐 챗봇의 옛 이슈(Claude API 과금·10~60초 대기) 해결 처리, 옛 이력에 이후 변경(한국 → 일본 리전, stock_list.json 삭제, 챗봇 교체) 메모
  - setup-cloud.md: 백업 cron 은 서버 시간(기본 UTC) 04:00 = 한국 13:00 임을 명시
  - `start.bat`: 가상환경 없을 때 안내가 없는 "PROGRESS.md 최초 설치" → `docs\setup-local.md`
- 검증: md 에 적힌 파일 경로·md 링크·API 경로·컴포넌트·페이지를 스크립트로 실제 파일·라우트와 대조(없는 것 0), `python -m compileall -q app` · 가짜 KIS 값으로 `import app.main` 성공, `npm run build` 성공. 코드 동작 변경 없음 (start.bat 은 안내 문구만, CRLF 유지)

### 2026-11-23 — 경제 캘린더: FOMC 가 매일 나오던 문제 + 오류 문구의 API 키 노출 (commit `ce27a5f`)
- **증상**: 경제캘린더에 "FOMC 금리결정"이 주말 포함 매일 표시, 실제·예상·이전 값이 전부 "-"
- **원인 1 (FOMC 매일)**: FRED 의 "FOMC Press Release" 발표 일정에는 매일 갱신되는 기준금리 데이터(목표 범위)가 들어 있어 날마다 발표일로 나옴.
  실제로 2026-11 에는 FOMC 회의가 없음(10/27-28 다음 12/8-9). 같은 데이터를 쓰는 **예측 이벤트 경고에도 매일 "FOMC 발표" 경고가 붙고 있었음**
- **원인 2 ("-" 표시)**: 11-21 에 가짜 캘린더(손으로 적은 발표치)를 삭제한 뒤로, Finnhub 경제 캘린더(유료 기능일 가능성)가 실패하면
  FRED 발표 일정으로 대체 — FRED 는 날짜만 있고 발표치·예상치가 없음. 예전에 "잘 나오던" 발표치는 가짜 값이었음 (이번에 바꾸지 않음)
- 수정
  - FRED 목록에서 FOMC 제외 → **연준 공식 일정 페이지**(`federalreserve.gov/monetarypolicy/fomccalendars.htm`)에서 정례 회의 결정일(회의 마지막 날) 파싱, 하루 캐시.
    `*`(경제전망·점도표 동반)는 이름에 표시, 표결만 한 회의(notation vote)·임시 회의 제외, `Apr/May 30-1` 처럼 달이 걸치면 뒤쪽 달
  - 경제 캘린더(Finnhub 실패 시)·이벤트 경고 모두 FRED + FOMC 를 합침. 한쪽만 실패하면 나머지는 표시하고 실패 사유를 errors / `scheduler-status` 의 events.error 에 표시
  - **보안**: FRED·Finnhub(`market_data.py`)·외부 데이터 수집(`extras.py` 의 FRED·Finnhub·DART) 오류 문구가 `raise_for_status()` 그대로라 **API 키가 든 URL** 이 화면·로그·`extras_cache.json` 에 남던 문제 → 상태 코드만 표시
- 검증: **실제 연준 페이지**(이 환경에서 접속 허용 후)로 2021~2027 년 56개 회의 결정일 파싱 확인 (2023 `Jan/Feb 31-1` → 02-01, 2025-08-22 notation vote 제외, 2026 = 01-28·03-18·04-29·06-17·07-29·09-16·10-28·12-09).
  경계값(빈 HTML, 이상한 달 이름, 31일 없는 달, 해 넘김, unscheduled) 확인. 가짜 FRED 서버(FOMC Press Release 를 매일 반환 + CPI·고용·실업수당)로 캘린더·이벤트 경고 확인 — FOMC 는 12-09 하루만,
  미국 12-09 "FOMC 발표일", 국내 12-10 "간밤 FOMC 반영", 11-24 경고 없음. FRED 실패·둘 다 실패(→ 오류, 이벤트는 이전 일정 유지), 오류 문구에 키 없음 확인.
  서버를 띄워 `/api/market/calendar` 응답과 `/calendar` 화면(Playwright, 콘솔 오류 없음), `scheduler-status` events 확인. compileall·import·`npm run build` 성공.
  **실제 FRED·Finnhub 키로는 실서버 미검증** (이 환경에 키 없음)

### 2026-11-23 — 경제 캘린더 "FRED:" 뒤가 빈 오류 + Finnhub 403 안내 (commit `45845a3`)
- **증상** (사용자 PC): `⚠ Finnhub: HTTP 403 … / FRED:` — FRED 오류 이유가 비어 있고 FRED 일정(CPI 등)이 빠짐, 출처가 연준 FOMC 일정만
- **원인**: httpx 의 시간 초과·연결 오류(ReadTimeout·ConnectError 등)는 `str(e)` 가 빈 문자열 → 이유 없이 "FRED:" 만 보임. FRED 전체 발표 일정 조회가 15초를 넘긴 것으로 보임(키 문제면 HTTP 400 문구가 나옴).
  게다가 캘린더는 1시간 캐시라 한 번 실패하면 1시간 동안 그대로 보였음
- 수정
  - `market_data.err_text()`: 시간 초과 → "응답 시간 초과 (ReadTimeout)", 연결 오류 → "연결 실패 (…)" (캘린더·이벤트 경고). `SWRCache` 의 실패 사유도 빈 문자열이면 오류 종류 표시
  - FRED 발표 일정: 대기 15 → 30초, 시간 초과·연결 끊김이면 2초 뒤 한 번 재시도
  - 일부 출처가 일시적으로 실패한 캘린더 결과(`retry: true`)는 **5분** 뒤 다시 받음 (`SWRCache(fresh_for=…)`, 정상은 1시간 그대로)
  - 이벤트 경고 일정: 일시적 실패가 있으면 6시간이 아니라 **10분** 뒤 재시도 (`events.due()`)
  - Finnhub 403 문구: "유료 기능일 수 있음" → "경제 캘린더는 유료 기능이라 무료 키로는 못 받음 (키는 정상, 애널리스트·실적 요인은 무료로 동작)", 401 은 "키가 맞지 않음"으로 구분
- 검증: 가짜 서버로 FRED 시간 초과 1번 → 재시도로 성공(호출 2회, CPI 표시), 2번 → "FRED: 응답 시간 초과 (ReadTimeout)" + retry, 오류 문구에 키 없음, Finnhub 403/401 문구,
  캘린더 캐시(retry 결과는 300초 뒤 백그라운드 갱신, 정상 3600초), 이벤트 재시도 시점(실패 직후 X, 10분 뒤 O, 성공 후 X, 첫 실행 O) 확인.
  서버를 띄워 `/calendar` 화면 확인(콘솔 오류 없음), compileall·import·`npm run build` 성공. **실제 FRED 응답 시간은 실서버 미검증** — pull 후에도 계속 시간 초과면 PC 에서 FRED 접속 확인 필요

### 2026-11-23 — 경제 캘린더: 예상치 삭제, FRED 실제 발표값·이전 대비 변화·해설 추가 (commit `60c682e`)
- 요청: 예상치(컨센서스)는 무료 공식 출처가 없으니 빼고, 올랐나 내렸나와 그로 인해 생길 현상 설명을 볼 수 있게
  - Investing.com 등 수집은 하지 않음 (Cloudflare 봇 차단·이용약관상 자동 수집 금지·형식 변경 위험)
- 백엔드: 캘린더 코드를 `market_data.py` → 새 `services/econ_calendar.py` 로 분리. **Finnhub 경제 캘린더 호출 삭제**(유료라 403, Finnhub 키는 애널리스트·실적만)
  - 실제·이전 값: FRED 시리즈를 **발표 당일 기준(vintage)** 으로 조회 → 그날 시장이 본 숫자(나중 수정치 아님). 전날 기준보다 새 값이 생겼을 때만 '발표됨',
    같은 기간 값이 바뀌었으면 '수정 발표'(GDP 잠정·확정치) — 이전 = 직전 발표치. FRED 에 아직 없으면 "아직 반영 전" 사유 표시
  - 지표: CPI 전년비(CPIAUCSL) · 근원 PCE 전년비(PCEPILFE) · PPI 전년비(PPIFIS) · 비농업 고용 증감(PAYEMS) · GDP 성장률(A191RL1Q225SBEA) ·
    소매판매 전월비(RSAFS) · JOLTS 구인(JTSJOL) · 실업수당 청구(ICSA) · 미시간대 심리(UMCSENT) · FOMC 목표 범위(DFEDTARL·DFEDTARU 결정 전날 vs 다음 날)
  - 변화: 화면 숫자 기준 오름/내림/같음 + 지표별 문구(상승률 확대·증가폭 축소·인하/동결 등). 해설: 지표 설명 + 이번 방향의 일반적인 시장 영향,
    앞으로 일정은 오르면/내리면(FOMC 는 인상/인하/동결) 시나리오. 응답 `disclaimer`: 일반적 경향이며 실제 반응은 예상 대비 결과 등에 따라 다름
  - 발표값 조회 실패는 그 행에 사유 + 상단 ⚠, 결과는 5분 뒤 다시 받음. 발표된 값은 캐시해서 다시 조회 안 함
- 화면(`Calendar.tsx`): 예상·결과 칸 삭제 → 최근 발표(최신순): 날짜·이벤트(기준 기간·지표)·실제·이전·변화 / 향후 일정: 날짜·이벤트·발표 내용.
  행을 누르면 해설. 오늘 날짜는 브라우저 현지 날짜(이전엔 UTC 라 한국 오전엔 어제), 오늘 발표돼 값이 있으면 '최근 발표'로
- 검증: 발표일 기준 조회를 흉내 낸 가짜 FRED 서버(공개일이 있는 시리즈)로 CPI 전년비 313/301→4.0% vs 312/300→4.0% '같음', 소매판매 +0.0%(−0.0 안 나옴) vs +0.5%,
  실업수당 22.8→22.1→23.5만 건, GDP 같은 분기 2.8→3.1 '수정 발표', PPI 미공개 → "아직 반영 전"(캐시 안 하고 다음에 재조회), FOMC 10-28 3.75~4.00→3.50~3.75 '▼0.25%p 인하'·
  변화 없음 '동결'·다음 날 값 없음 → 반영 전, 발표된 값 재조회 안 함, 소매판매 시간 초과 → 그 행 사유 + errors + retry, 키 없음 → FOMC 일정만 확인.
  서버를 띄워(가짜 FRED) `/calendar` 화이트·다크 화면 확인(해설 펼침, 콘솔 오류 없음, 폭 390px 가로 스크롤 없음), compileall·import·`npm run build` 성공.
  **실제 FRED 발표일 기준(vintage) 조회는 실서버 미검증** (이 환경에 키 없음)

### 2026-11-23 — 테마 목록 중복 수정 + 장기투자 추천을 보유 기간 분석으로 (commit `8c88961`)
- **테마 중복** (사용자 화면: 시스템반도체가 여러 번, 같은 숫자): 네이버 테마 목록 API 가 '오늘 등락률 순'·페이지당 최대 100개(300 요청은 빈 응답, 정렬 옵션 없음).
  장중에 1·2·3페이지를 받는 사이 순서가 바뀌어 같은 테마가 두 페이지에 나오고 다른 테마는 빠졌음 (테마 안 종목 목록도 같은 문제)
  - 수정: 테마 번호·종목코드로 중복 제거 + 고유 개수가 전체 개수가 될 때까지 최대 8번 다시 훑음 (`themes._paged`).
    예전 버전이 저장한 중복 파일은 불러올 때 정리하고(`_dedupe`) 빠진 테마가 있을 수 있어 서버 시작 1분 뒤 바로 다시 받음
- **장기투자 추천**: 내일 상승 확률·추천 매입가·단기 근거 대신 **과거 월봉 보유 기간 분석** (`services/longterm.py`, `/api/stocks/recommendations/longterm/horizon`)
  - 데이터: 국내 KIS 월봉(`get_kr_monthly`, 수정주가, 100개씩 나눠 최대 30년) / 미국·지수 yfinance 월봉 전체 기간(배당 포함 수정주가)
  - 모든 달을 '산 달'로 놓고 1·3·5·10년 보유 시: 이익 확률, 나쁜 경우(하위 10%)·보통(중간)·좋은 경우(상위 10%) 수익률 + 지금 가격 기준 예상 가격
  - 보유 기간 제안: 그 기간 '이상' 모든 보유 기간에서 90% 이상 이익 / 손실 구간 0 이 된 가장 짧은 기간 (긴 기간에 다시 손실이 있으면 인정 안 함)
  - 최대 낙폭(언제→언제, 회복까지 걸린 기간 또는 미회복)·지금 고점 대비·연평균·연 변동성, 비교 지수(코스피 / 나스닥 종합 / S&P 500)보다 나았던 비율
  - 장기 점수 = 5년 이익 확률 40 + 지수 대비 30 + 낙폭 20 + 데이터 길이 10 (3년 미만이면 점수 없음). 정렬: 장기 점수·5년 이익 확률·5년 보통 수익률·낙폭 작은 순
  - 화면 위 비교 지수 카드(국내 = 코스피, 미국·ETF = 나스닥·S&P 500), 생존 편향·배당 기준 안내
- 검증: **실제 네이버 API** 로 테마 갱신 → 265개 전부 고유(중복 0), 시스템반도체 1개(59종목), 가장 큰 테마 146종목. 매 요청마다 순서를 섞는 가짜 네이버(최악)로 20번 → 빠짐 0.
  예전 중복 파일 정리·다시 받기 표시 확인. 장기 통계: 매달 1% 상승 20년 → 연평균 12.7%·1년 구간 229개·손실 0, 10년 상승 후 −80% 폭락 → 낙폭·고점·저점·4.6년 회복 정확,
  1년 미만·3년 미만(점수 없음)·0/음수/NaN/inf·빈 목록, 지수 대비 100%, 긴 기간에 다시 손실 나는 경우의 제안 기간 확인, JSON 에 NaN 없음.
  KIS 월봉 페이지 나누기(가짜 `_get`, 2001년 상장 → 309개월 전부, 5회 호출)·yfinance 월봉 모양(MultiIndex, 일부 종목 없음, 1종목) 파싱 확인.
  가짜 KIS·Yahoo 로 서버를 띄워 장기 탭(미국·국내, 정렬, 모바일 390px 가로 스크롤 없음)·테마 화면(실제 네이버 테마 파일) 브라우저 확인, 콘솔 오류 없음.
  compileall·import·`npm run build` 성공. **실제 KIS 월봉·Yahoo 월봉 응답은 실서버 미검증** (이 환경에서 차단)

### 2026-11-23 — 미국 주간거래 가격 · 관심종목 화면 개편 · 경제 캘린더 옛 데이터 · 종목검색 통합 · 테스트 체계 (commit `322a7fb`)
- **브로드컴 304.41 vs 토스 320.53**: 304.41 은 11/20(금) 정규장 종가(그날 −12.19%)로 맞는 값, 320.53 은 토스가 보여주는 **미국 주간거래**(한국 낮, 블루오션) 가격.
  Yahoo 에는 주간거래가 없어서 앱은 금요일 종가만 보였음
  - KIS 해외 현재가(HHDFS00000300)에 EXCD 를 주간거래 코드(나스닥 BAQ · 뉴욕 BAY · 아멕스 BAA)로 조회 (`kis_api.get_us_daytime_price`, `services/us_daytime.py`)
  - 주간거래 시간(`market_calendar.us_daytime_session`): 한국 날짜가 미국 거래일 + 한국 10:00 ~ 미국 04:00 ET(겨울 18:00 · 서머타임 17:00). 그 밖엔 조회 안 함
  - 등락률은 KIS 기준가(직전 정규장 종가) 대비로 직접 계산, 체결 없으면 표시 안 함, 종목별 30초 캐시, 실패는 그 종목에 "주간거래 ⚠ 조회 실패"(사유는 마우스)
  - 관심종목·투자종목·AI 추천·종목탐색 상세·대시보드 빅테크/ETF 에 `주간거래 $320.53 +5.30% 17:31` 배지, 사이드바 "주간거래 중 (~18:00)". **예측 확률 계산엔 안 씀**(거래량 적은 시장)
- **관심종목 화면**: 국내/미국 탭(개수 표시) · 3열 카드(넓은 화면 3 → 2 → 휴대폰 1열) · 카드마다 추천 매입가/목표가(익절)/손절가 3칸 · 상승 확률 막대 ·
  근거는 2줄 요약(펼치면 전체) · 메모·목표 매수가는 카드 안에서 수정. **표 보기**(한 화면에 많이: 현재가·등락·5일·20일·전망·매입가·목표가·손절가·목표 매수가·메모),
  요약 줄(상승/하락 수·평균 등락·상승 확률 55% 이상·목표 매수가 도달), 정렬에 '매입가 근접순' 추가, 탭·보기·정렬 기억, 1분마다 자동 갱신, 삭제는 확인 후
- **경제 캘린더 값이 '-' 로만 보이던 문제**: 업데이트 전 백엔드가 준 예전 형식(발표값·해설 없음) 데이터가 브라우저 저장본으로 남아 있었고,
  캘린더는 staleTime 1시간이라 새로 받지 않았음 (사용자 화면: 실제·이전 '-', 행을 펼치면 빈칸 = 정확히 예전 형식)
  - 수정: 저장본을 불러오면 모두 '오래됨' 표시 → 화면을 열면 항상 한 번 새로 받음 (`api/persist.ts`). 백엔드가 아직 예전 버전이면 캘린더에 "백엔드를 다시 시작하세요" 안내
  - 캘린더 화면 순서: 발표 결과·일정을 맨 위로, 지표 가이드는 접기
- **종목검색 메뉴 삭제** → 종목탐색 상세 카드로 통합 (주간거래·매입가/목표가/손절가·RSI/MACD/이평/볼린저·최근 뉴스). 예전 주소 `/search` 는 종목탐색으로 이동
- **휴대폰(폭 860px 이하)**: 사이드바가 화면을 차지해 본문이 찌그러지던 문제 → ☰ 버튼으로 여닫는 메뉴, 본문 여백 16px
- 공통 부품: `PriceLevels`(매입가·목표가·손절가 — AI 추천도 이걸로), `DaytimePrice`
- **테스트 체계** (CLAUDE.md "테스트 후 반영 규칙" 개정): `bash scripts/check.sh` 한 번으로 백엔드 import → pytest → 프론트 빌드 → 화면 테스트.
  `backend/tests/`(pytest, 외부 API 가짜·메모리 DB): 주간거래(시간 경계·서머타임·추수감사절·변환·캐시·실패 미캐시·원본 미변경) · API 응답 형식(관심종목·투자종목·
  종목 조회·대시보드·AI 추천·장 상태) · 경제 캘린더(발표일 기준 값·반영 전·수정 발표·오류 시 retry·FOMC 파싱) · 기존 핵심(지표 NaN 없음·확률 범위·가격대 순서·미래 데이터 미사용·SWR).
  `frontend/e2e/smoke.mjs`(Playwright, 가짜 API): 화면 19개 시나리오
- 검증: pytest **48개 통과**, 화면 테스트 **19/19 통과**(관심종목 3열·탭·표·설정 기억·메모 저장 PUT·정렬·삭제 확인·390px 1열/가로 스크롤 없음(밝은·어두운)·빈 목록·502 오류 문구,
  사이드바/☰ 메뉴, `/search` → 종목탐색, 상세 카드, 대시보드·AI 추천·투자종목 주간거래, 캘린더 값·해설·예전 형식 안내, 모든 화면 밝은/어두운 모드 오류 없음).
  캘린더 수정은 **고치기 전 코드로 돌리면 화면 테스트가 실패**(1시간 이내 저장된 예전 형식이 그대로 보임)하는 것까지 확인.
  실제 서버(`app.main`, KIS 주소만 가짜 KIS 서버) + 빌드된 화면으로 로그인 → 관심종목 추가(AVGO·NVDA·KO·005930) → 분석: KIS 로 BAQ(AVGO·NVDA)·BAY(KO) 요청 확인,
  AVGO `주간거래 $320.53 +5.30%`, NVDA 는 KIS 오류 문구 그대로 "주간거래 ⚠ 조회 실패", 정규장 시세 실패(이 환경은 Yahoo 차단)여도 주간거래 가격은 표시, 콘솔 오류 없음.
  compileall·import·`npm run build` 성공. **실제 KIS 주간거래 응답(필드 last·base, 모의서버 지원 여부)은 실서버 미검증**

### 2026-11-23 — 다른 추천 사이트 방식 반영: 퀀트 점수 · 시장 상태 · 종목별 예측 적중 기록 (commit `f12a0ea`)
- 조사: Zacks Rank(실적 추정 변경) · Seeking Alpha Quant Rating(가치·성장·수익성·모멘텀·추정 변경 요인 등급, 같은 업종 안 상대 비교) ·
  TipRanks Smart Score(1~10, 애널리스트·내부자 등 + 애널리스트별 적중률 공개) · Danelfin(머신러닝, 약 3개월 시장 대비 확률) · IBD(RS Rating 백분위, 시장 방향 'M', 분산일).
  공통점: ① 내일 방향이 아니라 1~3개월 **시장 대비** 성과를 봄 ② 절대값이 아니라 **전 종목 안 순위** ③ 여러 요인을 합치되 **과거에 맞은 만큼** 비중 ④ 시장 전체 추세가 나쁘면 신호를 덜 믿음 ⑤ 적중 기록 공개.
  이 앱의 '내일 상승 확률'(학습 모델·백테스트·결합)은 이미 있어서, 빠져 있던 ①~⑤를 추가 (유료 데이터·크롤링 없이 KIS·Yahoo 무료 데이터만)
- **퀀트 점수** (`services/quant.py`, 화면 '퀀트 점수', `/api/quant`): 국내 전 종목, 요인 5개(모멘텀 RS · 추세 · 거래량 매집 · 안정성 · 고점 근접)를 같은 날 전 종목 백분위로 →
  요인 비중은 순위 상관(IC)으로 자동 결정 → 종합 점수 1~10·등급 A+~F. **검증**: 앞쪽 날짜로 비중을 정하고(20거래일 겹침 제거) 뒤쪽 날짜에서 점수 구간별
  '20거래일 뒤 그날 전 종목 중간값을 이긴 비율'(기준 50%) · 상하위 차이 · IC 표시. 종목별로 '과거 같은 구간 종목이 시장을 이긴 비율' 표시.
  매집 탐지 스캔이 받는 일봉으로 같이 계산 (KIS 추가 호출 없음), 퀀트 계산이 실패해도 매집 결과는 저장. 관심종목(국내)·AI 추천·종목탐색 상세에 '퀀트 A · 9/10' 배지
- **시장 상태** (`services/market_regime.py`, 대시보드 맨 위, `/api/market/regime`): 코스피·코스닥·S&P500·나스닥 — 50/200일선, 200일선 기울기, 분산일(최근 25일 −0.2%↓ + 거래량↑) →
  상승 추세/상승 압박/하락 추세 + 5년간 상태별 20거래일 뒤 지수 오른 비율. 관심종목·AI 추천·퀀트 화면 위에 그 시장이 상승 추세가 아니면 경고 줄
- **종목별 예측 적중 기록** (`prediction_log.tracks`): 최근 90일 백테스트+실제 예측(같은 날은 실제 우선)의 방향 적중·확신 예측(55%↑/45%↓) 적중 → '예측 적중 61% (23건)',
  10건 미만은 흐리게, 10건 이상인데 45% 미만이면 빨간색 (이 종목은 예측을 덜 믿기)
- 검증: pytest **62개 통과**(+14: 퀀트 8 — 요인 미래 데이터 미사용·추세 지속 가짜 시장에서 모멘텀 IC 양수·상위 구간 > 55% > 하위·**무작위 시장에선 모든 구간 35~65%(꾸미지 않음)**·
  거래대금 부족 제외·빈 입력·2,500종목 4.5초·스캔→파일→API·퀀트 실패해도 매집 저장 / 시장 상태 4 — 상승·하락·압박·분산일로 압박 전환·거래량 없으면 분산일 없음·
  미래 데이터 미사용·검증 표 개수·지수 일부 실패·전부 실패 오류 / 적중 기록 2), 화면 테스트 **23/23 통과**(+4: 퀀트 화면 검증 표·필터·상세 카드, 퀀트 없음 문구,
  대시보드 시장 상태·과거 성과 펼침, 관심종목 퀀트·적중 배지와 시장 경고(국내만)). 실제 서버(`app.main`, KIS 일봉만 가짜 80종목)로 전 종목 스캔 → `/api/quant`
  (요인 비중·뒤쪽 기간 검증·상위 종목) → 관심종목 분석·종목 조회에 퀀트 등급 확인, `/api/market/regime` 은 Yahoo 차단 환경에서 502 + 원인 문구 확인.
  **실데이터(KIS 전 종목 일봉·Yahoo 지수 5년) 결과는 실서버 미검증**

### 2026-11-25 — 전체 점검: 모든 API·버튼 실행해 보고 발견한 문제 수정 (commit `88ad129`)
- 방법: 실제 서버(`app.main`)에 **가짜 KIS 서버(국내·해외 시세·일봉·월봉·순위·수급·지수 전부)** + **가짜 yfinance**(Yahoo 가 이 환경에서 차단)를 붙여
  ① API 89개 호출(정상·잘못된 입력·없는 항목) ② 백그라운드 작업(백테스트 3,840건·테마 124개·전 종목 스캔) 완주 ③ 빌드된 화면으로 로그인 후 10개 화면의 보이는 버튼을 전부 눌러 보는 크롤러 + 챗봇·테마 토글·로그아웃.
  500 오류·화면 깨짐은 없었고, 아래 문제를 찾아 고침
- **로그인 비밀번호가 틀리면 화면이 새로고침돼서 아무 문구도 안 보였음** (전역 401 처리가 로그인 요청에도 /login 새로고침) → 로그인 요청은 제외, 오류 문구 한국어
- **버튼이 실패해도 아무 표시가 없던 곳**: 매집 '지금 다시 계산'·백테스트 실행·테마 다시 받기·투자종목 수정/삭제·관심종목 삭제 등 → 전역 알림(Toast)으로 사유 표시
- **입력 검증 오류가 '[object Object]'로 보임**(422 목록) → 문장으로 (`errMsg`)
- **투자종목**: 수량 0·음수, 평단가 음수가 저장됐음 → 서버에서 거부(422) + 화면 버튼 비활성. 삭제는 확인 후에만, 추가 창 Esc 로 닫기(창이 남아 다른 버튼을 막았음)
- **관심종목·투자종목**: market 값 검증(KR/US), 중복 판단을 '코드'만이 아니라 '시장+코드'로, 없는 항목 삭제 → 404 (예전엔 '삭제됨')
- **종목 조회**: 종목마스터에 없는 코드(주소 직접 입력)도 시세를 받고 예측 기록까지 남겼음 → 404
- **2단계 인증**: 문서는 켜라고 하는데 **켜는 화면이 없었음** → 오른쪽 위 '보안' 버튼(QR → 6자리 확인, 끄기). 이미 켜진 상태에서 다시 등록하면 비밀값이 바뀌어
  **휴대폰 앱 코드가 안 맞아 로그인 불가**가 되던 문제 → 켜져 있으면 거부. `/api/auth/disable-totp`(현재 코드 필요), 휴대폰 분실 시 `create_admin.py --reset-totp <아이디>`
  (계정·관심종목 그대로). `create_admin.py` 같은 아이디 재실행 시 오류 대신 안내
- **시장 상태**: 국내 장중엔 오늘 종가가 아직 없는데 '최신 아님' 경고가 떴음 → 종가가 나온 마지막 거래일 기준 (`last_closed_session`)
- **예측 검증 기록**: 한 번에 200건 → 50건 (화면 길이 1만 px 넘던 것)
- 검증: pytest **77개 통과**(+15: 입력 검증 6·수정/삭제·관심종목 검증·없는 종목 404·로그인 문구·**2단계 인증 전체 흐름**(등록→틀린 코드→켜기→재등록 거부→로그인 코드 요구→끄기)·장중/마감 후/주말/추수감사절 기준일 4),
  화면 테스트 **29/29 통과**(+6: 로그인 실패 문구·새로고침 없음(**고치기 전 코드로 돌리면 실패** 확인), 로그인 성공, 실패 알림, 투자종목 삭제 확인·Esc·수량 0,
  422 문장, 2단계 인증 켜기/끄기·6자리 아니면 확인 불가). 실제 서버(가짜 KIS)로 비밀번호 틀림·수량 0·market XX·없는 항목 삭제·없는 종목 조회·
  2단계 인증 등록→켜기→재등록 거부→코드 요구→끄기, 장중 시장 상태 경고 없음 확인. `create_admin.py` 생성·중복·`--reset-totp`·없는 아이디 확인.
  **실제 KIS·Yahoo 응답은 실서버 미검증** (이번 수정은 외부 API 형식과 무관)

### 2026-11-25 — 회원가입(이메일 인증) · 비밀번호 찾기/변경 · 마이페이지 (commit `99ee384`)
- 계기: Chrome '비밀번호 유출' 경고(Chrome 비밀번호 진단 — 그 비밀번호가 다른 곳 유출 목록에 있다는 뜻, 이 앱 유출 아님)인데 앱에 비밀번호 변경 기능이 없었음
- **회원가입** (사용자 결정: 이메일 인증만 하면 누구나 — `SIGNUP_OPEN=false` 로 막을 수 있음): 로그인 화면 '회원가입' → 이메일 6자리 코드 → 아이디(영문·숫자·밑줄 3~20자)·
  비밀번호(8자↑, 영문+숫자, 아이디 미포함, 입력하는 동안 바로 안내) → 가입하면 바로 로그인. 아이디 대신 인증된 이메일로도 로그인 가능
- **비밀번호 찾기**: 인증된 이메일로 코드 → 새 비밀번호. 가입 여부가 드러나지 않게 항상 같은 답. 이메일 없는 예전 계정은 `create_admin.py --reset-password`
- **마이페이지** (오른쪽 위 내 아이디, 이메일 미인증이면 노란 점): 내 정보 · 이메일 인증/변경 · 비밀번호 변경 · 2단계 인증('보안' 창에서 옮김) · 회원 탈퇴(아이디 입력+비밀번호+2단계 코드, 관심·투자종목 같이 삭제)
- 보안: 코드는 HMAC 해시만 저장, 10분 유효, 5번 틀리면 무효, 같은 메일 60초 재발송 제한, IP 당 1시간 10통. 메일 발송이 실패하면 코드를 지워 바로 재시도 가능.
  **비밀번호를 바꾸면(변경·찾기·서버 명령) 다른 기기의 로그인 토큰은 무효** — 토큰에 비밀번호 버전(pwv). (처음엔 발급 시각 비교였는데 같은 1초 안에 발급된 토큰이 살아남는 문제를
  테스트가 잡아서 버전 방식으로 바꿈). 지금 화면은 새 토큰으로 계속
- 메일: `services/mailer.py`(SMTP, 465=SSL / 그 외 STARTTLS), 네이버 설정 방법 `docs/setup-cloud.md` 7-1. 설정이 없으면 회원가입·비밀번호 찾기만 503 + 안내 (보낸 척 안 함)
- 기타: 상단 바 사용자 이름이 원래 한 번도 안 보이던 문제(`setUser` 를 아무도 안 부름) → `/auth/me` 로 표시. 탈퇴 직후 로그인 화면 안내 문구가 사라지던 문제(로그아웃이 먼저 리디렉트) 수정
- 검증: pytest **97개 통과**(+20 `test_account.py`: 가입 흐름·아이디/비밀번호 규칙 7가지·코드 5번 틀림·다른 메일 코드·만료·메일 설정 없음/가입 닫힘·
  60초 재발송·IP 한도·메일 실패 후 바로 재시도·비밀번호 찾기(없는 메일 같은 답·재사용 불가·예전 토큰 무효)·이메일 없는 계정은 메일 안 감·비밀번호 변경(다른 기기 끊김)·
  예전 계정 이메일 등록·다른 계정 이메일 가로채기 불가·탈퇴(2단계 코드·관심종목 삭제·같은 메일 재가입)·**가짜 SMTP 서버로 실제 발송**(로그인·받는 사람·보내는 주소)·
  틀린 SMTP 비밀번호 문구에 비밀번호 없음·닫힌 포트), 화면 테스트 **36/36 통과**(+7: 로그인 화면 링크, 가입(형식·60초·규칙 안내·확인 불일치·요청 내용·토큰 저장),
  메일 설정 없음 안내, 서버 오류 문구, 비밀번호 찾기→로그인 안내, 마이페이지(이메일 인증·같은 비밀번호 거부·새 토큰), 탈퇴(아이디 불일치·확인 취소·로그인 화면 안내)).
  실제 서버(`app.main`, **업데이트 전 DB 그대로 → 새 컬럼 자동 추가 확인**) + 가짜 SMTP 서버(smtplib 실제 발송, 한글 제목 인코딩)로 가입→이메일 로그인→비밀번호 찾기→
  예전 토큰 401→변경(새 토큰 200·이전 토큰 401)→예전 계정 이메일 인증→탈퇴→로그인 불가, `create_admin.py --reset-password`(짧은 비밀번호 거부·예전 토큰 무효),
  빌드된 화면으로 가입(메일 코드)→마이페이지→로그아웃→이메일로 로그인, 콘솔 오류 없음. **네이버 SMTP 실제 발송은 실서버 미검증**

### 2026-11-25 — 마이페이지 확장 · 휴대폰(문자) 본인인증 · 닉네임 · 로그인 기록 (commit `3be9a6d`)
- **본인인증 = 이메일 또는 휴대폰 중 하나** (사용자 요청): 회원가입·비밀번호 찾기 화면에 [이메일로 인증] [휴대폰으로 인증] 탭. 휴대폰은 문자 6자리 코드
  (번호 입력하면 010-1234-5678 로 자동 하이픈). 서버에 발송 설정이 없는 쪽 탭은 '준비 안 됨'으로 못 누름. 인증한 휴대폰 번호로도 로그인 가능
- 문자 발송: `services/sms.py` — 솔라피(SOLAPI) API (`POST api.solapi.com/messages/v4/send-many/detail`, HMAC-SHA256 서명 — 공식 Python SDK solapi 5.0.3 소스로 형식 확인).
  설정 `SMS_API_KEY`·`SMS_API_SECRET`·`SMS_FROM`(솔라피에 등록한 발신번호), 요금 폭탄 방지 `SMS_DAILY_LIMIT`(기본 하루 50건) + 기존 IP 당 1시간 10건·번호당 60초.
  설정이 없으면 503 + 안내 (보낸 척 안 함), 오류 문구에 키 안 넣음. 코드 저장·검사는 이메일과 같은 `email_codes`(받는 곳 = 이메일 또는 휴대폰 번호)
- **마이페이지 다시 구성** (네이버·토스 등 계정 관리 화면 참고): 맨 위 프로필 카드(닉네임·아이디·이메일/휴대폰/2단계 인증 표시·가입일, 본인인증 안 했으면 경고) + 바로가기 버튼 +
  닉네임 · 본인인증(이메일·휴대폰 각각 등록/변경/삭제 — 삭제는 비밀번호 확인, **하나는 남아야** 함) · 비밀번호 변경 · 2단계 인증 ·
  **로그인 기기·최근 활동**(로그인·실패·비밀번호 변경·연락처 변경 등 최근 30건, 시각·IP·기기(Chrome · Windows 처럼), 최근 7일 로그인 실패 경고, **모든 기기에서 로그아웃**) ·
  **내 데이터 내려받기**(관심종목·투자종목 CSV, 엑셀 한글용 BOM) · 회원 탈퇴. 필요 없던 '비밀번호 변경: 바꾼 적 없음' 줄은 뺌
- **닉네임**: 한글·영문·숫자·밑줄 2~12자, 다른 사람의 닉네임·아이디와 같으면 안 됨(대소문자 무시, 사칭 방지 — 가입할 때 남의 닉네임과 같은 아이디도 막음), admin·관리자 등 금지.
  가입할 때 선택 입력, 오른쪽 위 이름이 닉네임(없으면 아이디). 상단 노란 점 = 이메일·휴대폰 둘 다 미인증
- 모든 기기 로그아웃: 사용자 `session_epoch` + 토큰 `sev` (비밀번호 버전 `pwv` 와 같은 방식). 지금 화면은 새 토큰으로 계속
- 새 API: `/auth/phone/send-code`·`/phone/verify`, `PUT /auth/profile`, `/auth/contact/remove`, `/auth/logout-all`, `GET /auth/activity`. `/signup/send-code`·`/register`·
  `/password/forgot`·`/password/reset` 은 `email` 또는 `phone` 중 하나. `/options` 에 `sms_configured`, `/me` 에 nickname·display_name·phone·phone_verified·verified
- DB: users 에 nickname·phone·phone_verified·session_epoch, 새 테이블 account_events (사용자당 최근 100개) — 기존 DB 는 시작할 때 자동 추가
- 검증: pytest **121개 통과**(+24 `test_account.py`: 휴대폰 번호 정규화 6·잘못된 번호 6, 휴대폰 가입→번호로 로그인(하이픈 유무)→같은 번호 재가입 불가→비밀번호 찾기(없는 번호 같은 답),
  이메일·휴대폰 둘 다/둘 다 없음 거부, 문자 설정 없음 503(메일은 정상), 문자 실패 후 바로 재시도, 마이페이지 휴대폰 등록·남의 번호 거부·마지막 수단 삭제 거부·비밀번호 확인,
  닉네임 규칙·중복·남의 아이디·가입 시 아이디 충돌·지우기, 모든 기기 로그아웃(이전 토큰 401·새 로그인 정상), 활동 기록(순서·IP·기기·실패 수·없는 아이디 기록 안 함·100개 유지·탈퇴 시 삭제),
  **가짜 솔라피 서버로 실제 HTTP 발송**(경로·본문·서명 검증·단문 90바이트 이내)·인증 실패 문구에 키 없음·접수 실패·400·하루 한도·연결 실패),
  화면 테스트 **43/43 통과**(+7: 휴대폰 가입(탭·하이픈·닉네임·요청 내용), 문자 설정 없으면 탭 비활성, 휴대폰으로 비밀번호 찾기, 닉네임(규칙·서버 오류·상단 이름 변경),
  휴대폰 등록→이메일 삭제 가능, 활동 표·실패 경고·모든 기기 로그아웃(취소/새 토큰), CSV 내려받기 내용 — 기존 마이페이지 테스트는 '바꾼 적 없음' 없음 확인 추가).
  실제 서버(`app.main`, **업데이트 전 형식의 DB → 새 컬럼·테이블 자동 추가 확인**) + 가짜 솔라피·가짜 SMTP 로 휴대폰 가입→번호 로그인→이메일 추가(실제 SMTP 경로)→휴대폰 삭제/재등록→
  닉네임→휴대폰으로 비밀번호 찾기→예전 토큰 401→모든 기기 로그아웃→다른 토큰 401→활동 기록 10건, 예전 계정 로그인. 빌드된 화면으로 휴대폰 번호 로그인→마이페이지→닉네임 변경(상단 반영)→
  모든 기기 로그아웃 후 새로고침해도 로그인 유지→휴대폰 가입 문자 발송, 콘솔 오류 없음. **솔라피 실제 발송은 실서버 미검증** (이 환경에서 solapi.com 접속 불가)

### 2026-11-25 — AI 모의투자 · 백테스트 1년 · 경제 캘린더 HTTP 400 수정 (commit `c35db5c`)
- **경제 캘린더 HTTP 400** ("Variable realtime_start can not be after today's date"): 한국 오전 = 미국 전날 밤인데 한국 날짜(11/25)로 FRED 에
  '11/25 기준 값'을 물어서 FRED 가 미래 날짜라며 거부. → 발표 여부·조회 날짜를 **미국 중부 시간(FRED 기준) 날짜**로 판단(`econ_calendar.fred_today`),
  한국 날짜로는 오늘이지만 미국은 아직 전날이면 "미국 현지 날짜로 아직 발표일 전" 으로 표시하고 조회 안 함. 시계 차이로 그래도 같은 400 이 오면 오류가 아니라 '발표 전'
- **백테스트 90일 → 1년(365일)**: 국내 일봉 500 → 800개(학습용 2년 + 1년), 미국·지수 yfinance 2y → 5y. 이미 저장된 날짜는 규칙 점수를 다시 계산하지 않고
  DB 값을 씀(1년치를 매일 다시 계산하지 않게 — 그날 전날까지 데이터로만 정해지는 값이라 같음). 예측 검증 화면 기간 버튼에 180일·365일 추가
- **AI 모의투자 (새 사이드바 메뉴)** — 매집 탐지·퀀트 점수·AI 추천·경제 캘린더(시장 상태·발표 일정)를 합친 'AI 점수'로 가상 자금 운용. 실제 주문 없음
  - AI 점수(0~100) = AI 추천 상승확률 45% + 퀀트 종합 백분위 35% + 매집 점수 20%(40점 넘는 만큼 가산, 제외 조건이면 0). 지수 시장 상태로 주식 비중 상한
    (상승 추세 100%·상승 압박 60%·하락 추세 30%), 다음 거래일에 FOMC·CPI·고용·GDP·PCE 발표(국내는 간밤 결과 반영일)·옵션 만기일이면 새 매수 금액 절반
  - 매수: 점수 ≥ 매수 기준 + 상승확률 ≥ 55%, 점수 순, 총자산 ÷ 최대 보유 종목 수. 매도: 손절(추격 손절)·목표가는 장중 도달 즉시, 점수 < 매도 기준·상승확률 ≤ 40%·최대 보유일은 다음 날 시가.
    수수료·거래세(국내 0.20%)·슬리피지 반영. 시작 자금·최대 종목 수·매수/매도 기준·손절%·익절%·최대 보유일·추격 손절은 사용자가 설정 (범위 밖이면 422)
  - **과거 시뮬레이션**(1개월~2년): 하루씩 **그날 종가까지의 데이터로만** 판단 → **다음 거래일 시가**에 체결. 퀀트 요인 비중도 그날 이미 결과가 나온(20거래일 뒤 날짜 ≤ 그날) 과거로만 정함.
    결과: 최종 자산·수익률·코스피/S&P500 대비·최대 낙폭·승률·손익비·평균 주식 비중·수수료, 자산 곡선(AI vs 지수), 거래 내역(이유), 날짜별 판단 기록.
    대상은 AI 추천 후보(고정 목록) — 지금 점수가 높은 종목을 넣으면 미래를 보고 고른 셈이라 안 넣음. 뉴스·공시는 과거 기록이 없어 빠짐. 한 번에 하나씩 계산(1년 약 1~3분)
  - **실시간 모의투자**(계좌 최대 5개): 만들면 바로 최근 종가로 판단(장중이면 그 자리에서 현재가 체결) → 매 거래일 장 마감 15분 뒤 판단 → 다음 개장 1분 뒤 현재가 체결,
    장중 5분마다 손절·목표가 확인. 학습 모델 포함 AI 추천 확률 + (국내) 전 종목 퀀트·매집 상위 + 내 관심·투자종목까지 검토. '지금 AI 판단 실행'·자동 매매 멈춤·삭제.
    서버가 켜져 있어야 자동 매매됨. 자동 판단 실패는 30분 뒤 다시 (매분 KIS 호출 반복 방지), 같은 날 이미 판단했으면 자동 실행은 건너뜀
  - 새 파일: `services/paper_engine.py`(계산만), `services/papertrade.py`(데이터·실행·자동 운영 `loop`), `models/paper.py`(테이블 4개, 시작 시 자동 생성),
    `api/routes/papertrade.py`(`/api/paper/...`), `frontend/src/pages/PaperTrading.tsx`. 회원 탈퇴 시 모의투자 기록도 삭제
- 검증: pytest **144개 통과**(+23: `test_papertrade.py` 17 — 설정값 범위·AI 점수 가중치·체결 비용/손익 계산·장중 손절/목표 순서(둘 다 닿으면 손절)·추격 손절·
  시장 상태별 비중 상한·이벤트 절반·매도 규칙 3가지·이벤트 날짜(국내 간밤·미국 당일·옵션 만기)·시뮬레이션 회계(현금+보유=자산, 체결가=다음 날 시가)·
  **미래 데이터 미사용(이후 일봉·지수를 바꿔도 그날까지 판단·거래·자산 동일)**·기간 부족 오류·API(시뮬레이션 시작→진행→결과·삭제, 실패 사유, 계좌 생성→판단→체결→손절,
  계좌 5개 제한, 남의 계좌 404, 같은 날 자동 판단 건너뜀)·미완성 오늘 봉 제외 / `test_backtest.py` 3 — 1년 설정, 저장된 날짜 재계산 안 함(값 동일), 미래 데이터 미사용 /
  `test_econ_calendar.py` +3 — 한국 오늘=미국 어제면 FRED 조회 안 함(**고치기 전 코드로 돌리면 실패** 확인), 400 realtime_start 는 오류 아님, FRED 날짜 = 미국 중부),
  `test_account.py` 탈퇴 시 모의투자 4개 테이블 삭제 추가. 화면 테스트 **47/47 통과**(+4: 실시간 계좌(보유·거래 이유·판단 기록·설명), 계좌 생성 요청·422 문구,
  시뮬레이션 결과(요약·그래프 2선·거래·판단 기록·경고)·시작 요청(기간·설정), 계산 중 진행·실패 사유 / 모든 화면·390px 목록에 /paper 추가). 화면 가짜 응답은 백엔드 코드로 실제로 만든 응답.
  실제 서버(`app.main`, KIS·Yahoo 만 무작위 일봉 가짜 함수 — 이 환경은 KIS·Yahoo·FRED 차단)로 로그인 → 국내 1년 시뮬레이션 완주(거래 190건, FRED 키 없음 경고) →
  미국 계좌 생성(하락 추세 → 30% 한도로 2종목 대기 주문, 다음 개장 체결 대기) → 1년 백테스트 완주(60종목 14,885건, 2025-11-25~2026-11-24), 다음 실행은 새 날짜만(계산 약 15초).
  빌드된 화면으로 로그인 → AI 모의투자 두 탭, 밝은·어두운 모드·폭 390px 가로 스크롤 없음·콘솔 오류 없음.
  **실서버 미검증**: 실제 KIS·Yahoo·FRED 데이터로 시뮬레이션·실시간 계좌 (아래 알려진 이슈)

### 2026-11-25 — Oracle VM 자동 재시도를 집 PC Docker 에서 (Cloud Shell 이 몇 시간이면 끊김) (commit `f18cc51`)
- 문제: `deploy/oci-launch-retry.sh` 를 Oracle Cloud Shell 에서 돌리면 몇 시간 뒤 세션이 끊기고 브라우저에 '사이트에서 나가시겠습니까?' → 재시도가 멈춤
- 스크립트를 PC 의 Docker(`python:3.12-slim` + `pip install oci-cli`)에서도 돌게 고침: 테넌시를 `~/.oci/config` 에서 읽음, `jq`·`ssh-keygen` 이 없으면
  python(oci-cli 와 같이 설치되는 cryptography)으로 대신, `oci` 가 없거나 API 키 로그인이 안 되면 실제 오류를 보여 주고 멈춤,
  `MICRO=1` 이면 AMD 1GB(VM.Standard.E2.1.Micro — 자리 거의 항상 있음, 느림)로 생성. Cloud Shell 에서는 예전처럼 그대로 동작
- `docs/setup-cloud.md` 에 "PC 에서 자동 재시도" 절차 (API 키 만들기 → `C:\Users\내이름\.oci\config`·`oci_api_key.pem` → `docker run -d --name oci-retry ...` →
  `docker logs -f oci-retry` → 절전 끄기 → 성공 시 SSH 키 `.oci\stock_ssh_key` 를 `.ssh\oracle.key` 로 복사)
- 검증: 이 환경의 Docker 에서 문서의 명령과 같은 `python:3.12-slim` + oci-cli 3.96.3 설치 → 가짜 API 키 config 로 실행해 테넌시를 config 에서 읽고
  "Oracle 로그인(API 키) 실패" + 실제 오류 문구 표시 확인 (이 환경은 Oracle 접속이 막혀 시간 초과). 가짜 `oci` 명령으로 jq·ssh-keygen 없는 컨테이너에서
  전체 흐름: 서브넷 → 80/443 규칙 생성·연결(보안 목록 JSON 합치기) → SSH 키 생성(OpenSSH RSA 4096, 공개키 일치 확인) → '자리 없음' 2번 재시도 → 성공 → 공인 IP,
  A1 은 1 OCPU/2GB shape-config 전달·Micro 는 생략 확인, `oci` 없을 때 안내. `bash -n` 문법 확인. 앱 코드 변경 없음.
  **실제 Oracle 계정으로는 실서버 미검증** (알려진 이슈)

### 2026-11-25 — PC Docker 재시도 명령이 Windows 에서 바로 실패하던 문제 (commit `fb2fbb1`)
- 증상(사용자 PC): `set: pipefail: invalid option name` + `syntax error near unexpected token 'else'`. 원인: Windows git 이 받을 때 `.sh` 줄 끝을 `\r\n` 으로 바꿔 저장 → 리눅스 bash 가 못 읽음
- 수정: 문서의 `docker run` 명령이 `tr -d '\r'` 로 정리한 복사본을 실행 (저장소 파일·git 설정은 안 바꿈 — `.gitattributes` 를 추가하면 이미 받은 PC 에서 파일이 '수정됨'으로 보여 pull 이 막힐 수 있음).
  메모장으로 저장한 `.oci\config`(줄 끝 `\r\n`)에서 테넌시를 못 읽던 것도 수정(awk 에서 `\r` 제거). pip 경고 문구도 끔
- 검증: 이 환경 Docker 에서 스크립트를 `\r\n` 으로 바꿔 **예전 명령으로 사용자와 같은 오류 재현** → 새 명령으로 가짜 `oci` 전체 흐름(재시도 2번 → 성공 → IP) 통과,
  `\r\n` config 에서 테넌시 값이 `\r` 없이 넘어가는지(가짜 oci 호출 기록) 확인, 실제 oci-cli 3.96.3 이 `\r\n` config 를 정상으로 읽는지(`validate_config`) 확인.
  `scripts/check.sh`: pytest 144개 통과, 화면 테스트는 1회 '탈퇴' 항목이 일시 실패(같은 시각 Docker 데몬 실행 중 — 이번 변경은 화면 코드와 무관) → 다시 3번 47/47 연속 통과.
  실제 Oracle 계정으로는 실서버 미검증

### 2026-11-25 — AI 모의투자 과거 시뮬레이션 "database is locked" 실패 수정 (commit `d9f0f2e`)
- 증상(사용자 PC): 시뮬레이션 실패 `(sqlite3.OperationalError) database is locked [SQL: SELECT paper_sim ...]` — 몇 분 계산한 결과를 저장하는 순간 실패
- 원인: 백테스트를 1년으로 늘리면서 첫 실행이 기록 약 1만 5천 건을 **한 번에 commit** → commit 동안 DB 가 잠기고, 다른 연결은 기본 5초만 기다리고 실패.
  PC(특히 Docker 의 Windows 폴더)는 디스크가 느려 commit 이 5초를 넘김. 재현: 6만 건 한 번에 commit(11초) 중 다른 저장이 5초 대기 후 같은 오류
- 수정: ① 백테스트 기록을 300건씩 나눠 commit (`backtest.SAVE_CHUNK`, 저장 부분을 `_save()` 로 분리) — 같은 재현에서 최대 대기 0.04초
  ② DB 대기 한도 5초 → 30초 (`database.DB_TIMEOUT`) ③ 시뮬레이션 결과·실패 저장이 잠금이면 5·15·30초 뒤 다시 시도 (`papertrade._save_sim`)
- 검증: pytest **147개 통과**(+3: 백테스트 저장이 나눠 commit 되는지(**고치기 전처럼 한 번에 저장하면 실패** 확인), 다른 연결이 쓰기 잠금을 2.5초 잡은 동안
  시뮬레이션 저장이 다시 시도해 성공(**재시도를 빼면 사용자와 같은 'database is locked' 로 실패** 확인)·잠금이 아닌 오류는 바로 올림, 대기 한도 30초),
  화면 테스트 47/47. 실제 서버(`app.main`, 가짜 KIS·Yahoo, 새 DB)로 **첫 1년 백테스트(14,885건 저장, 저장 단계 약 2분)와 국내 3개월 시뮬레이션 62번을 겹쳐 실행** →
  시뮬레이션 62개 모두 성공(저장 단계와 겹친 9개 포함), API 오류 0, 최대 응답 3.9초. 실제 PC 디스크 속도로는 미검증

### 2026-11-25 — 시뮬레이션 중단 버튼 · AI 모의투자 개선 옵션(학습형 가중치·추세 필터)+기본 방식 비교 · 서버 공개 전 보안 강화 (commit `1537b67`)
- **[중요 버그] 클라우드에서 로그인 직후 다시 로그인 화면으로 튕기던 문제** (서버에 올리기 전에 찾음): Caddy 접속 비밀번호(basic auth)는 브라우저의
  `Authorization` 헤더를 쓰는데 화면이 같은 헤더에 로그인 토큰을 넣어 덮어씀 → 로그인 뒤 모든 API 가 Caddy 401. 실제 Caddy(Docker, 이 저장소 Caddyfile)로 재현.
  → 화면은 토큰을 `X-Access-Token` 으로 보냄 (백엔드는 둘 다 받음 — PC 직접 실행·API 문서도 그대로)
- **과거 시뮬레이션 중단 버튼**: 계산 중 카드의 '중단' (확인 후) → 몇 초 안에 멈추고 '중단' 표시. 서버가 계산 도중 꺼져 '계산 중'으로 남은 기록은 시작할 때 실패로 정리
  (예전엔 지우지도 못했음). `POST /api/paper/simulations/{id}/cancel`
- **AI 모의투자 개선 옵션 (기본 켬, 설정에서 끌 수 있음)** — 근거 없이 "좋아졌다"고 하지 않도록 **같은 데이터로 옵션을 끈 '기본 방식'을 매번 같이 계산해 비교 표·그래프(노란 점선)로 보여줌**
  - 학습형 가중치: 상승확률·퀀트·매집 비중을 고정 45/35/20 대신, 결과(10거래일 뒤 수익률)가 **판단일까지 확정된** 최근 120거래일의 날짜별 순위 상관(IC)만큼 20거래일마다.
    고정 비중과 반반 섞음(짧은 기간에 과하게 맞추지 않게 — 실제 서버 첫 실행에서 '퀀트 100%' 로 몰리는 것을 보고 추가). 셋 다 안 맞으면 고정 비중. 판단 기록에 그때 비중 표시
  - 추세 필터: 50일선 아래 종목은 새로 사지 않음 (판단 기록에 '50일선 아래라 안 삼 — 종목')
  - 실시간 계좌도 같은 옵션 (학습형이면 최근 200일 점수를 같이 계산). 예전에 만든 계좌는 옵션 없음 = 예전 방식 그대로
- **보안 (인터넷 공개 대비)**:
  - 유출된 비밀번호 차단 — 가입·비밀번호 찾기·변경 때 Have I Been Pwned 유출 목록에 있으면 거부, 로그인 때 지금 비밀번호가 목록에 있으면 모든 화면 위에 빨간 경고
    (Chrome '비밀번호 유출' 경고와 같은 종류). SHA-1 앞 5글자만 전송·비교는 서버 안·Add-Padding, 조회가 안 되면 막지 않음. `PWNED_CHECK`
  - 계정별 잠금 — 같은 계정 15분 안 10번 틀리면(IP 를 바꿔도) 그 계정 15분 잠금 (맞는 비밀번호도), 활동 기록 '계정 잠금' + 알림 메일
  - 처음 보는 IP 로그인 알림 메일 (인증된 이메일 + SMTP 설정 시, `LOGIN_ALERT`)
  - 2단계 인증 코드 재사용 불가 (같은 코드·이전 코드 거부 — 켤 때·로그인·끌 때·탈퇴 모두)
  - IP 판단을 X-Forwarded-For **맨 뒤** 값으로 (맨 앞은 접속자가 위조해 IP 차단을 피할 수 있었음)
  - **`/api/stocks/test/kis`(로그인 불필요)가 KIS 접근 토큰 앞 20자를 보여주던 것 제거**
  - Caddy: CSP(`script-src 'self'` 등 — 화면에 스크립트가 끼어들어도 로그인 토큰을 못 훔쳐 감), Permissions-Policy, COOP. 그래서 index.html 의 테마 초기화 스크립트를 `public/theme-init.js` 로 분리
  - `setup-server.sh`: 자동 보안 업데이트(unattended-upgrades), `.env`·`.secret_key`·DB·KIS 토큰 파일 600, SSH 비밀번호 로그인 켜져 있으면 경고,
    접속 비밀번호 12자 미만·확인 불일치 거부, 가입이 열려 있으면 `SIGNUP_OPEN=false` 안내. `docs/setup-cloud.md` 7-0 보안 체크리스트
- 검증: pytest **166개 통과**(+19: `test_security.py` 11 — HIBP 앞 5글자만·패딩 무시·캐시, 조회 실패 시 통과, 유출 비번 로그인 경고·변경 거부·변경 후 경고 해제,
  조회 안 될 때 로그인 정상, IP 바꿔 10번 → 계정 잠금(맞는 비번도 429)·알림 메일·다른 계정 무관, **XFF 위조로 IP 차단 회피 불가(고치기 전 코드로 실패 확인)**,
  새 IP 알림(첫 로그인·같은 IP·끔은 안 보냄), 2단계 코드 재사용 거부, totp_step 범위, KIS 테스트 주소에 토큰 없음, **Basic 인증 + X-Access-Token 로 /me 정상**;
  `test_papertrade.py` +8 — 학습형 비중이 맞히는 신호로 감·0 인 신호 없음, **판단일 뒤에 확정되는 결과를 바꿔도 비중 동일**(이미 확정된 결과를 바꾸면 달라짐 확인),
  안 맞으면 고정 비중, 추세 필터, 시뮬레이션 비중 기록·같은 점수 재사용해도 결과 같음, 중단 API(계산 중 → 중단·끝난 것 409), 기본 방식 비교 결과·옵션 끄면 비교 안 함,
  재시작 뒤 '계산 중' 정리; 기존 '미래 데이터 미사용' 시뮬레이션 테스트가 이제 개선 옵션 켠 상태로 통과). 2단계 인증 테스트는 시각을 고정해 30초 경계에서 흔들리지 않게.
  화면 테스트 **53/53**(+5: 중단 버튼(취소면 요청 안 함)·중단 표시, 비교 표·3선 그래프·옵션 체크·요청 본문, **Caddyfile 의 CSP 를 그대로 걸고 화면 5개·테마·2단계 QR**
  (**예전 인라인 스크립트로 돌리면 실패** 확인), 유출 경고 띠·링크, 토큰을 X-Access-Token 으로만 보냄).
  실제 서버: `app.main`(가짜 KIS·Yahoo) 앞에 **실제 Caddy 2.8 + 이 저장소 Caddyfile**(Docker) — 설정 읽기 정상, 접속 비밀번호 없으면 401, 보안 헤더 전부, Server 헤더 없음,
  XFF 를 매번 바꿔 5번 틀려도 실제 IP 차단, 브라우저로 로그인 → AI 모의투자 1년 시작 → 중단 → 3개월 완주(비교 표) → 2단계 QR, API 401 0건·콘솔 오류 0.
  실시간 계좌 생성 → 학습형 비중으로 판단·주문. **실서버 미검증**: 실제 HIBP(이 환경에서 api.pwnedpasswords.com 차단)·실제 도메인 HTTPS 인증서·알림 메일 실제 발송·
  우분투 VM 에서 setup-server.sh 보안 단계(문법·비밀번호 입력 부분·set -e 동작만 확인)

### 2026-11-25 — 2단계 인증 필수 · 초대 코드로만 가입 · 관리자(초대·회원 차단) · 한 일/할 일 정리 (commit `3a756a5`)
- **정리 문서**: [docs/status.md](docs/status.md) — 지금까지 한 일 / 앞으로 할 일(사용자 할 일 · 2단계 KIS 모의투자 · 3단계 전 보안 · 실서버 확인 목록)
- **2단계 인증(Google Authenticator) 필수** (`REQUIRE_TOTP`, 기본 켬): `get_current_user` = 로그인 확인(`get_user_before_totp`) + 2단계 확인.
  안 켠 계정은 /me·setup/enable-totp·비밀번호 변경·모든 기기 로그아웃만 되고 나머지 API 는 403 + `X-Totp-Required: 1`.
  화면: 로그인·가입 응답의 `totp_setup_required` → `/setup-2fa`(등록 화면), ProtectedRoute·axios 403 처리도 같은 곳으로. 등록하면 첫 화면.
  필수일 땐 마이페이지 '끄기' 대신 '휴대폰 바꾸기'(지우면 바로 재등록 화면). 2단계 등록 시 인증된 이메일로 알림
- **초대받은 사람만 가입** (`INVITE_ONLY`, 기본 켬): `services/invites.py` — 12글자 1회용 코드(헷갈리는 글자 제외, 약 60비트), DB 엔 HMAC 해시·끝 4글자만, 기본 3일(1~14),
  관리자당 사용 가능 10개. 인증 코드 받기·가입 둘 다 초대 코드 확인 (틀린 초대면 메일·문자 안 보냄 + IP 실패 횟수 → 5번이면 15분 차단). 같은 코드 동시 가입은 조건부 UPDATE 로 한 명만
- **관리자** (`users.is_admin`, 관리자가 없으면 init_db 가 가장 먼저 만든 계정을 관리자로): `api/routes/admin.py` — 초대 코드 만들기(코드는 응답에 한 번만)·목록·취소,
  회원 목록(2단계 등록·초대한 사람·최근 로그인), 회원 차단/해제(차단 = session_epoch 갱신으로 모든 기기 즉시 끊김, 나·관리자는 불가). 만들기·차단은 2단계 코드 다시 확인(재사용 불가).
  화면: 마이페이지 맨 위 '관리자 — 초대 · 회원'(`AdminSection`). 서버 명령 `create_admin.py --invite [메모]`, `--admin <아이디>`, 새 계정은 관리자가 없으면 관리자
- 계정 잠금을 DB(`users.locked_until`)에도 저장 → 서버를 다시 켜도 잠금 유지. 로그인 유지 24시간 → 12시간. `--reset-totp` 가 쓴 코드 기록도 지움
- 문서: setup-cloud(7. 접속·7-0 체크리스트·7-1), setup-local·setup-docker(첫 로그인 = 2단계 등록), `.env.example`(INVITE_ONLY·REQUIRE_TOTP), setup-server.sh(두 값을 false 로 두면 경고), CLAUDE.md
- 검증: pytest 175개 (+9 `tests/test_invite_totp.py`: 2단계 등록 전 403+헤더·/me 허용·켜면 같은 토큰으로 통과·휴대폰 바꾸기 후 다시 403·설정 끄면 선택,
  초대 없이/틀린 초대 → 메일 안 감·2단계 재확인·원문 미저장·소문자/하이픈 없이 입력·1회용·만료·취소·register 직접 호출 거부·틀린 초대 5번 IP 차단·10개 한도·INVITE_ONLY=false,
  차단 → 토큰 401·로그인 401·해제, 업그레이드 시 첫 계정 관리자 / `test_security` 계정 잠금이 메모리를 지워도 DB 로 유지),
  화면 테스트 58개 (+5: 비밀번호만 로그인 → 등록 화면 강제 → 켜면 대시보드, 403 X-Totp-Required → 등록 화면(저장된 내 정보가 오래돼도 머묾),
  초대 코드 가입(코드 없으면 버튼 막힘·대문자 변환·요청에 포함·가입 후 등록 화면), 관리자 구역(초대 만들기 2단계 코드·새 코드 표시·목록·차단 버튼), 일반 회원은 관리자 구역 없음),
  `bash scripts/check.sh` 통과. **실서버 확인**: 실제 `app.main`(KIS·Yahoo·메일만 가짜) + 실제 Caddy(접속 비밀번호·CSP) + 빌드된 화면, Playwright 로
  `create_admin.py` 새 계정(관리자) → 비밀번호 로그인 → 등록 화면 강제(관심종목 API 403·`X-Totp-Required: 1`, /paper 로 가도 등록 화면) → QR 비밀값으로 만든 코드로 등록 → 대시보드 →
  마이페이지 관리자 구역에서 새 30초 코드로 초대 코드 만들기 → 다른 브라우저에서 틀린 초대 거부·소문자 초대 + 가짜 메일 코드로 가입 → 등록 화면 →
  관리자가 회원 차단 → 가입자 바로 로그인 화면 → 관리자 코드로 재로그인. DB 기록(is_admin·invited_by·초대 used_by·해시 64자·활동 기록) 확인, API 401 0건·콘솔 오류 0.
  실서버 미검증: 실제 메일 발송(2단계 등록 알림·초대 가입 인증 코드), 실제 Google Authenticator 앱 스캔(같은 RFC 6238 계산으로만 확인)

### 2026-11-25 — 관리자 페이지 분리 · KIS 모의투자 주문 (AI 제안 → 내가 승인할 때만 주문) (commit `b7b4edd`)
- **관리자 페이지 분리** (사용자 요청: 관리자 화면과 일반 화면 따로): 사이드바 아래 '관리자 전용'(관리자에게만 보임) → `/admin` · `/kis` (`AdminRoute` — 관리자가 아니면 첫 화면으로, 서버도 `get_admin`).
  `/admin`: 요약(회원·2단계 미등록·차단·24시간 로그인·7일 로그인 실패·사용 가능한 초대) · 회원 목록 + **회원 상세**(연락처 가림·로그인 IP·최근 7일 실패·쓰는 기능 수·최근 활동 50 — 비밀번호·2단계 비밀값은 안 보냄) ·
  초대 코드 · **전체 회원 보안 기록**(로그인 실패·잠금·비밀번호·2단계·연락처 변경·차단·초대). 새 API `/admin/summary`·`/admin/users/{id}`·`/admin/events`.
  마이페이지의 관리자 구역은 없애고 링크만 (`AdminSection` → `AdminPanels`: InvitePanel·MemberPanel, 활동 이름은 `accountEvents.ts` 로 공통)
- **KIS 모의투자 주문** (사용자 결정: 'AI 가 주문을 제안하고 내가 승인할 때만 주문'): [docs/kis-mock-trading.md](docs/kis-mock-trading.md)
  - `services/kis_order.py`: 모의투자 서버 주문 API (시장가 주문·취소·잔고·일별 체결). **모의투자 주소가 아니면 주문 거부**. 키 `KIS_MOCK_APP_KEY`·`KIS_MOCK_APP_SECRET`·`KIS_MOCK_ACCOUNT_NO`
    (비어 있고 `KIS_IS_REAL=false` 면 시세용 키). `KISClient` 가 키·주소·토큰 파일을 받아 따로 만들 수 있게 바꿈 + POST 지원, 토큰 파일 권한 600
  - `services/kis_trade.py` + `models/kis.py`(kis_trade·kis_orders·kis_log) + `api/routes/kis.py`: 장 마감 15분 뒤 **KIS 실제 잔고를 놓고** AI 모의투자와 같은 판단(`papertrade.analyze_live` 로 분리해 같이 씀) → 제안,
    장중 5분마다 손절·목표 → 매도 제안, 관리자가 2단계 코드로 승인(여러 건 한 번에) → 장중이면 바로·아니면 다음 개장 1분 뒤 주문 → 1분마다 체결 확인
  - 안전장치: 승인마다 2단계(재사용 불가, 2단계 안 켠 관리자는 불가) · 1회 매수 한도 · 하루 주문 횟수 · 하루 손실 한도(넘으면 자동 정지) · 가격 +3%/−6% 넘게 움직이면 매수 안 함 ·
    같은 종목 중복 주문 방지 · 한 제안 한 번만 승인 · 'submitting' 먼저 저장(재시작하면 결과 모름 — 다시 안 보냄) · 앱 기록과 KIS 잔고가 다르면 매수 안 함('기준 다시 맞추기') ·
    긴급 정지(코드 없이, 대기·접수 주문 취소) / 다시 시작(코드) · 15:20 이후 새 주문 안 보냄 · 제안은 다음 거래일 15:30 까지 · 모든 일 감사 로그 · 새 제안·정지 관리자 메일 알림
  - 화면 `/kis`(`KisTrade.tsx`): 상태(운영/정지·오늘 주문·오늘 손익·한도)·긴급 정지·잔고(손절·목표·보유일)·대조 경고·제안 선택 → 승인/거절·주문 전 취소·접수 주문 취소·지금 제안 만들기·최근 판단 기록·설정·주문 기록·감사 로그. 키가 없으면 연결 안내만
- 문서: 새 `docs/kis-mock-trading.md`, setup-cloud(7. 접속 관리자 페이지 · 7-3), setup-local·setup-docker, `.env.example`, CLAUDE.md, docs/status.md
- 검증: pytest 203개 (+27 `tests/test_kis_trade.py` — 가짜 KIS 계좌(FakeBroker)로 승인 2단계 필수·틀린 코드/재사용 거부·주문 수량(1회 한도로 깎임)·1주도 못 사면 막음·하루 횟수·가격 상승/급락·
  같은 종목 두 번 방지·하루 손실 → 자동 정지 + 대기 제안 취소 → 정지 중 승인 불가 → 코드로 다시 시작·잔고 대조 다르면 매수 막음 → 기준 맞추기·매도는 팔 수 있는 수량까지·KIS 거부 문구·
  긴급 정지 시 접수 주문 KIS 취소·보내던 중 재시작 → 결과 모름(다시 안 보냄)·장 마감 뒤 안 체결·장 밖 승인 → 09:01 전엔 안 보내고 09:01 에 보냄·기한 지남·설정 검증(틀린 값은 코드 쓰기 전 422)·감사 로그,
  장 마감 15분 뒤 자동 제안(KIS 잔고 보유 종목으로 판단·예전 제안 만료·제안만 하고 주문 없음·하루 한 번), 손절 매도 제안(중복 없음),
  주문 API: 실거래 주소 거부·요청 본문(CANO·ACNT_PRDT_CD·ORD_DVSN=01)·새 TR → 없는 TR 응답이면 예전 TR·그 외 오류면 주문 다시 안 보냄·잔고 필드 해석·키 설정 / +1 `test_invite_totp`: 관리자 요약·회원 상세(가린 연락처·비밀값 없음)·보안 기록·일반 회원 403),
  화면 테스트 63개 (+7·−2: 관리자 페이지(사이드바 관리자 메뉴·마이페이지 링크·요약·초대 만들기·회원 상세·차단·보안 기록), 일반 회원은 관리자 메뉴·링크 없고 /admin·/kis → 첫 화면·관리자 API 안 부름,
  KIS 승인 흐름(선택·코드 없으면 버튼 막힘·요청 ids/코드·거절·주문 취소·주문 기록·감사 로그), 정지 상태(승인 막힘·다시 시작 코드·대조 경고·기준 맞추기), 긴급 정지·설정 저장, 키 없음 안내(390px 다크), 390px 가로 스크롤),
  `bash scripts/check.sh` 통과. **실서버 확인**: 실제 `app.main`(시세·Yahoo·메일만 가짜) + **가짜 KIS 모의투자 HTTP 서버**(실제 KIS 응답 필드 이름) + 실제 Caddy(접속 비밀번호·CSP) + 빌드된 화면, Playwright 로
  새 관리자 2단계 등록 → 사이드바 관리자 전용 → 관리자 페이지(요약·회원 상세·보안 기록) → KIS 화면. 장 마감 뒤(16:48) 서버가 켜지자 자동으로 토큰 발급·잔고 조회(VTTC8434R) → 제안 2건 →
  틀린 코드 승인 거부 → 새 코드로 1건 승인(개장 대기)·1건 거절 → 시계를 다음 날 09:01 로 옮겨 다시 켜니 자동으로 시장가 매수(VTTC0012U, 본문 CANO 50123456·PDNO·ORD_QTY 39) → 체결 조회(VTTC0081R) → 체결·잔고 일치 →
  긴급 정지 → 코드로 다시 시작, 감사 로그 순서 확인, API 401·5xx 0건·콘솔 오류 0. 이 과정에서 찾아 고친 것: 주문 직후 화면이 20초 캐시된 잔고로 '대조 다름'을 띄움 → 주문·체결 때 캐시 비움,
  제안 뒤 급락한 종목도 매수됨 → −6% 넘게 떨어지면 막음. 전체 테스트를 돌리다 `test_api_live_account_flow` 가 한 번 실패(계좌 상태를 체결 저장 직전에 읽어 보유 종목 없음) → 테스트가 보유 종목까지 기다리게.
  **실서버 미검증**: 실제 KIS 모의투자 서버(TR 번호·잔고/체결 필드·주문 응답), 제안 알림 메일 실제 발송

### 2026-11-25 — 관리자가 누군지 확인하기 (사용자: "관리자 페이지가 안 보인다") (commit `c14f08a`)
- 관리자 = `users.is_admin` 이 켜진 계정 (처음 만든 계정, 관리자가 없으면 서버 시작 때 가장 먼저 만든 계정). 관리자 메뉴는 그 계정으로 로그인해야 보임
- 서버 명령 `create_admin.py --list` (계정·관리자·2단계·차단·가입일 목록 + 누가 관리자인지), `--admin` 성공 문구에 '새로고침' 안내
- 마이페이지 프로필 카드에 '관리자' / '일반 회원' 표시, 일반 회원이면 관리자 확인·변경 명령 안내. setup-local·docker·cloud 에 '관리자 메뉴가 안 보이면' (다시 켜기·새로고침·--list·--admin)
- 검증: pytest 204개 (+1 `test_create_admin_list_and_switch`: 계정 없음 → 1, 첫 계정 관리자 표시, --admin 으로 바꾸면 목록·DB 가 바뀜), 화면 테스트 63개 (관리자/일반 회원 표시·안내 문구 확인 추가),
  `bash scripts/check.sh` 통과, 실제 `create_admin.py` 를 파일 DB 로 실행해 --list → 계정 2개·관리자 first → --admin me → --list 에서 me 로 바뀜 확인

### 2026-11-25 — KIS 모의투자 '잔고를 못 받음: INVALID_CHECK_ACNO' 원인 안내 (commit `e9d5609`)
- 사용자 화면 오류: `KIS VTTC8434R 실패 (HTTP 200, OPSQ2000): ERROR : INPUT INVALID_CHECK_ACNO` = 모의투자 서버가 계좌번호를 거부 (앱키와 짝이 아닌 계좌 / 실전 계좌번호 / 상품코드 / 모의투자 기간 만료)
- `kis_order`: 이 응답이면 `AccountRejected` 로 무엇을 고칠지 설명 — `KIS_MOCK_*` 가 비어 시세용 `KIS_ACCOUNT_NO` 를 빌려 쓰는 중이면 그 사실과 세 줄을 넣으라고,
  모의 계좌를 넣었으면 ①모의투자 계좌번호인지 ②앱키를 그 계좌로 발급받았는지 ③모의투자 기간. `OPSQ2000`(입력값 오류)은 '없는 TR' 목록에서 빼서 주문을 예전 TR 로 다시 보내지 않게
- `/kis/status` 에 `account_source`(어느 .env 값을 쓰는지), 화면 상태 줄에 `계좌 ****1234-01 (.env KIS_MOCK_ACCOUNT_NO)` + 시세용 계좌를 빌려 쓰면 노란 경고, 잔고 오류 문구를 자르지 않음
- 문서: kis-mock-trading.md 문제 해결에 INVALID_CHECK_ACNO 항목
- 검증: pytest 206개 (+2: 실제 오류 문구 그대로 두 경우(시세용 계좌 빌림 / 모의 계좌 거부) 설명·가린 계좌번호·주문은 TR 한 번만, 상태 API 에 오류 문구),
  화면 테스트 64개 (+1: 계좌 출처 표시·경고·오류 안내), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 모의 서버(앱키와 다른 계좌면 실제와 같은 `OPSQ2000 / ERROR : INPUT INVALID_CHECK_ACNO` 응답)로
  ①모의 키 비움+KIS_IS_REAL=false → 'KIS_ACCOUNT_NO 를 쓰는 중' 안내 ②다른 모의 계좌번호 → ①②③ 확인 안내 ③맞는 계좌 → 오류 없음. 실서버 미검증: 실제 KIS 가 다른 원인에도 같은 코드를 주는지

### 2026-11-25 — 계좌를 고쳤는데 '제안 실패: INVALID_CHECK_ACNO' 가 계속 보임 (commit `4c7bc72`)
- 원인: 17:24 자동 제안이 계좌번호 오류로 실패 → 그 오류(last_error)가 다음 제안이 성공할 때까지 남고, 실패한 날은 자동 제안을 다시 안 함(손으로만) → .env 를 고쳐 잔고는 받아져도 빨간 줄이 그대로
- 고침: 잔고가 받아지면 지난 계좌번호 오류를 지우고 오늘 자동 제안을 다시 하게(장 마감 15분 뒤면 1분 안에, 감사 로그 '계좌 확인됨'),
  자동 제안이 실패하면 30분마다 다시 시도(매분은 아님). 화면은 '마지막 자동 제안 실패 — 시각' + '30분마다 다시 · 지금 제안 만들기' 안내
- 검증: pytest 208개 (+2: 실패 → 1분 뒤 안 함 → 30분 뒤 다시 해서 제안, 사용자 화면 상태(오늘 실패 기록 + 잔고 정상) → 상태 API 가 오류 지움 → 다음 1분에 제안 + 감사 로그),
  화면 테스트 64개 (제안 실패 표시 문구 확인 추가), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 모의 서버로 17:49 에 틀린 계좌로 켜기 → 자동 제안 실패(propose_fail) → 맞는 계좌로 다시 켜고 상태 API 호출 → 오류 지움(account_ok) → 1분 안에 자동 제안 2건

### 2026-11-25 — KIS 모의투자 알림을 휴대폰으로 (ntfy) (commit `3831485`)
- 사용자 요청: 제안을 날씨 알림처럼 ntfy 로. 판단: **같은 ntfy 앱 · 같은 방식(JSON POST, weather-app 의 send_ntfy 와 같음) · 주제는 stock_app 전용으로 따로**
  (날씨와 섞이지 않고 주식 알림만 끄거나 소리를 바꿀 수 있음, 주제 이름 하나가 새도 다른 쪽은 안전). 설정 이름도 날씨 앱과 같게 `NTFY_TOPIC`·`NTFY_SERVER` (+ 선택 `NTFY_TOKEN`·`NTFY_CLICK_URL`)
- `services/notify.py`: send(한글 제목 그대로 — JSON), send_bg(실패해도 주문 흐름 계속), status()(주제 이름은 화면·오류·로그에 안 냄), 주제 형식 확인, 401/403 이면 토큰 안내
- 보내는 것: AI 주문 제안(높음, 종목·금액)·손절 매도 제안(긴급)/목표 매도 제안(높음)·정지(긴급) = 푸시 + 메일 / 체결(보통)·안전장치로 안 보냄·KIS 거부·결과 확인 필요(높음) = 푸시만.
  승인은 알림으로 안 되고 앱에서 2단계 코드로만. 화면: 상태 칸에 알림 켜짐/꺼짐·마지막 실패·'알림 시험 보내기'(POST /kis/notify-test)
- 테스트가 PC 의 .env 에 NTFY_TOPIC 이 있어도 진짜 알림을 안 보내게 conftest 가 비움
- 문서: kis-mock-trading.md '1-1. 휴대폰 알림' (주제 만들기·무작위 이름 명령·알림 종류), `.env.example`, CLAUDE.md
- 검증: pytest 213개 (+5 `tests/test_notify.py`·`test_kis_trade`: JSON 본문(날씨 앱과 같은 필드)·토큰 헤더·click·우선순위 1~5·서버 주소 끝 / 정리·403 안내에 주제 이름 없음·잘못된 주제 거부·설정 없으면 안 보냄,
  체결 → '체결' 푸시·가격 급등으로 막힘 → '주문 안 보냄' 푸시, 시험 API 503/200/502·상태 API 에 주제 이름 없음), 화면 테스트 64개 (알림 켜짐 표시·시험 버튼·꺼짐 안내), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 모의 서버 + **가짜 ntfy 서버**로 알림 시험 → 받은 JSON(topic·title·message·priority·tags·click) 확인, 18:43(장 마감 뒤) 자동 제안 2건 → 'AI 주문 제안 2건 — 승인 대기' 푸시 도착, 서버 로그·상태 API 에 주제 이름 0건.
  실서버 미검증: 실제 ntfy.sh 발송·아이폰 ntfy 앱 수신 (이 환경에선 외부로 못 보냄)

### 2026-11-25 — 예측 검증 결과로 지표 비중 조정 · KIS 실시간 웹소켓 현재가 ('다음 할 일 후보' 두 개) (commit `547f6dc`)
- **지표 비중 조정** (`services/factor_weights.py`): 과거 1년 백테스트 기록의 RSI·MACD·볼린저·이평 점수와 다음 날 실제 등락으로 지표별 적중률
  (상승 신호 적중률과 하락 신호 적중률의 평균 — 상승장에서 상승 신호가 저절로 맞는 착시 방지) → 51% 이상 1배 / 46% 이하 0.3배 / 사이는 비례, **줄이기만** (신호 150건 미만은 그대로).
  채택 검증: 날짜마다 그 전날까지 결과가 나온 기록으로만 비중을 정해 그날 확률을 다시 계산(walk-forward) → 원래 비중보다 방향 적중률이 0.3%p 이상 나을 때만(검증 300건↑) 실시간에 씀.
  백테스트가 끝날 때(하루 1번) 다시 계산 → `app/data/factor_weights.json`(git 제외). 실시간 예측(quote.analyze_candles)에만 적용 — 백테스트·과거 시뮬레이션은 원래 비중(미래 데이터 미사용).
  학습 모델을 쓰는 종목은 모델이 먼저이고 모델 입력은 원래 비중 확률. `predict_next_day(weights=)` → `weighted_probability`, method `rules:weighted`, 지표 근거에 '비중 ×0.6' 표시.
  화면: 예측 검증 '지표 비중 자동 조정' 카드(시장별 지표 적중률·비중·날짜별 검증 원래→조정·사용 여부)
- **KIS 실시간 현재가** (`services/kis_ws.py`): 국내 장 시간(08:55~15:35)에 화면·서버가 보는 국내 종목만 KIS 웹소켓(H0STCNT0 실시간 체결가)으로 구독(최대 40, 2분 안 물으면 해제, 아무도 안 보면 1분 뒤 연결 끊음).
  접속키 `/oauth2/Approval`(시세용 키), PINGPONG 응답, 한 메시지 여러 건 해석, 끊기면 5·10·30·60초 뒤 재연결. 받은 값은 서버 메모리(10초 지나면 안 씀).
  `GET /api/stocks/live?symbols=` (KIS 호출 없이 메모리 값 — 화면이 장중 2초마다), `quote.live_prices` 도 5초 안 실시간 값이 있으면 REST 를 안 부름(AI 추천·모의투자 등 KIS 호출 감소).
  화면: 관심종목(카드·표)·종목 상세 카드의 국내 현재가·등락률을 2초마다 바꾸고 '● 실시간 10:15:30' 표시 (전망·확률은 기존 1분·15초 갱신). 장 마감이면 요청 안 함.
  상태 `/api/market/scheduler-status` 의 `kis_ws`. 미국은 아직 REST·yfinance (KIS 해외 실시간은 별도 신청 필요)
- 검증: pytest 226개 (+7 `test_factor_weights.py`: 비중 규칙 경계·확률 식이 analysis 와 같음·거꾸로 맞는 지표만 줄고 채택·잡음/기록 부족은 미채택·
  **미래 데이터 미사용**(뒤쪽 결과를 뒤집어도 앞쪽 날짜 비중 같음 — 전체 기록으로 비중을 정하게 바꾼 코드로는 실패 확인)·모델이 있으면 모델 우선·DB 로 재계산→파일→다시 읽기,
  +6 `test_kis_ws.py`: KIS 예시 형식 46필드 해석·여러 건·다른 TR 무시·구독 TTL/40개·10초 지난 값 안 씀·구독/해제 메시지 형식·PINGPONG 되돌림·장 시간·/stocks/live·live_prices 가 실시간 값이 있으면 REST 안 부름),
  화면 테스트 67개 (+3: 장중 관심종목 실시간 가격·배지·2초마다·없는 종목 그대로, 장 마감이면 실시간 요청 없음, 예측 검증 비중 카드 — 실제 백엔드 응답으로 만든 가짜 데이터), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + **가짜 KIS 웹소켓 서버**(0.5초마다 체결가 밀어 줌) + 가짜 KIS(접속키): 접속키 발급 → 연결 → 2종목 구독(H0STCNT0, 접속키 포함) → PINGPONG 응답 → /stocks/live 가 2초마다 새 가격(70,440 → 70,520 → 70,600) → 2분 뒤 구독 해제 2건.
  가짜 일봉으로 1년 백테스트 14,910건 → 비중 계산(무작위 데이터라 적중률 약 50% → '조정해도 비슷함 — 원래 비중', 과적합 안 함 확인), 국내 RSI 0.3배 채택 상태로 /stocks/kr/005930 → method rules:weighted · 원래 56% → 조정 57% · RSI 근거에 '비중 ×0.3'.
  **실서버 미검증**: 실제 KIS 웹소켓 주소(ops.koreainvestment.com:21000/31000)·접속키·체결가 필드 순서, 실제 백테스트 기록에서 어떤 지표가 줄어드는지

### 2026-11-25 — 전체 점검 (문서·모든 API·주요 버튼 흐름) 후 고친 것 (commit `3388e28`)
- 사용자 요청: PROGRESS.md 와 md 문서를 보고 전체 테스트 후 고칠 부분 자동 수정
- 점검 방법: ① `bash scripts/check.sh` ② 문서에 적힌 파일 경로·링크·API 경로·환경변수·`create_admin.py` 옵션을 실제 코드와 자동 대조(스크립트)
  ③ 실제 `app.main` + 가짜 KIS·KIS 모의 서버·KIS 웹소켓으로 **GET 라우트 전부** 호출(500 오류 0건, 502 는 가짜 서버에 없는 KIS 시세라 이유 문구가 정상 표시)
  ④ 주요 버튼 흐름(관심·투자종목 추가·수정·분석, 챗봇 5가지 질문, 과거 시뮬레이션 1개월, 실시간 모의계좌, KIS 제안, 알림 시험, 초대 코드, 모든 기기 로그아웃)
- **고친 버그**
  - **관심종목·투자종목 분석에서 국내 종목이 빠짐** — 직전 작업(실시간 웹소켓)에서 '실시간 값이 있으면 REST 생략' 코드가 `live_prices` 뿐 아니라 `analyze_items` 에도 들어감
    → 장중에 실시간 가격이 들어온 종목은 '분석 결과 없음'. `analyze_items` 원래대로 + 테스트(고치기 전 코드로 실패 확인)
  - **KIS 연결 오류 문구가 비어 있음** — '지금 제안 만들기'가 "처리 실패: " 만 표시 (httpx 연결 오류는 문구가 빈 문자열).
    `kis_api` 가 네트워크 오류를 `KISConnectionError`("KIS 토큰 발급 연결 실패 (ConnectError) — 인터넷·방화벽·KIS 점검 시간 확인")로 바꿈
  - **주문을 보낸 뒤 응답을 못 받으면 'KIS 거부'로 기록되던 것** — 실제로는 들어갔을 수 있음 → '결과 모름' + 긴급 휴대폰 알림, 그날 같은 종목 주문 막음.
    연결 자체가 안 된 경우만 '주문은 안 들어감'
- **문서**: README(2단계 인증이 '선택·API 로 켬'으로 남아 있던 것 → 필수·화면 등록, 초대 가입·관리자 확인 명령, KIS 모의투자·ntfy, 문서 목록),
  `.env.example`(빠져 있던 `PWNED_CHECK`·`LOGIN_ALERT` 설명, 초대 코드 만드는 곳 '관리자 페이지'로), docs/status.md(할 일에 휴대폰 알림, 미검증 목록에 KIS 모의 서버·웹소켓·ntfy),
  kis-mock-trading.md(결과 모름 경우), CLAUDE.md
- 검증: pytest 229개 (+3: 실시간 값이 있어도 분석 목록에서 안 빠짐, 네트워크 오류 종류별 문구·maybe_sent, 보낸 뒤 응답 없음 → 결과 모름·같은 종목 막음·연결 실패 → 안 들어감),
  화면 테스트 67개, `bash scripts/check.sh` 통과, 문서 대조 스크립트 남은 항목 0 (외부 사이트 주소 오탐 제외).
  **실서버 확인**: 고친 뒤 가짜 웹소켓이 삼성전자 실시간 가격을 보내는 중에 관심종목·투자종목 분석 정상(오류 없음, 상승 확률 표시), KIS 에 못 닿을 때 '지금 제안 만들기' 문구 정상

### 2026-11-25 — 미국 현재가를 KIS 해외 현재가로 (Yahoo 는 KIS 가 실패한 종목만) (commit `44c0ff1`)
- 사용자 질문 '해외 주식은 왜 Yahoo?' → 일봉(수년 치·여러 종목 한 번에)·지수·환율·배당 포함 월봉은 Yahoo 가 편해서 그대로 두고, **현재가만 KIS** 로 (사용자 선택)
- `quote.us_live_prices`: KIS 해외 현재가(HHDFS00000300, 거래소 코드는 종목마스터 NAS/NYS/AMS) → 가격·등락률·거래량, `source: "KIS"`.
  같은 종목은 정규장 중 실서버 10초·모의서버 60초(초당 2건 제한 — 국내 시세가 밀리지 않게)·장 밖 10분 동안 다시 안 물음.
  KIS 가 실패한 종목만 yfinance 1분봉(최대 15분 지연)으로 받고 `source: "Yahoo (KIS 실패)"`·`kis_error` 를 남김 (숨기지 않음), 둘 다 실패하면 오류
- 쓰는 곳: `live_prices`(AI 추천 15초 갱신·종목 조회 카드·AI 모의투자 체결·손절 확인), `analyze_items`(관심종목·투자종목 — 현재가를 오늘 봉에 반영해 확률도 그 가격으로, `price_source`)
- `get_us_stock_price`: 등락 부호(sign 4·5 = 하락) 처리, output 이 목록으로 와도 읽음
- 화면: 관심종목(카드·표)·투자종목에서 KIS 를 못 받아 Yahoo 가격일 때만 'Yahoo·지연 가능' 표시
- 검증: pytest 235개 (+6 `tests/test_us_live.py`: KIS 우선·거래소 코드·Yahoo 는 실패 종목만·출처 표시·0원/둘 다 실패 이유·캐시 시간·live_prices·관심종목 분석이 KIS 가격으로 오늘 봉 반영·둘 다 실패면 'Yahoo (KIS 실패)'·하락 부호),
  화면 테스트 68개 (+1: Yahoo 대체 가격만 표시), `bash scripts/check.sh` 통과, 테스트가 실제 KIS 를 부르지 않는지 출력으로 확인.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS(해외 현재가 실제 응답 필드 last·diff·rate·sign)로 관심종목 AAPL → 321.45·출처 KIS (요청 EXCD=NAS·SYMB=AAPL·TR HHDFS00000300),
  TSLA(가짜 KIS 가 일부러 실패) → 일봉 값·출처 'Yahoo (KIS 실패)'·로그 '미국 현재가 KIS 실패 1종목 → Yahoo', 종목 조회 AAPL 321.45.
  **실서버 미검증**: 실제 KIS 해외 현재가가 무료 계정에서 실시간인지(지연 시세일 수 있음)·거래소 코드가 다른 종목(ETF 등)

### 2026-11-26 — 미국 프리마켓·애프터마켓 가격 표시 (관심종목·투자종목·AI 추천·종목 조회) (commit `a9c8fcf`)
- 사용자 제보: 미국 애프터마켓인데 화면엔 종가가 보임 → 원인: KIS 해외 현재가(HHDFS00000300)는 정규장 마지막 가격만 줌. 시간외 가격은 대시보드 빅테크·ETF(`ext`)에만 있었음
- `market_calendar.us_ext_session()`: 프리마켓 04:00~09:30 ET · 애프터마켓 16:00~20:00 ET (미국 거래일만) + 한국시간 표기. `market_status("US").extended`
- `us_daytime`: 주간거래가 아닐 때 프리·애프터마켓이면 Yahoo 5분봉(prepost)에서 **오늘 그 시간대의 마지막 체결**을 `daytime` 자리에 `label: 프리마켓/애프터마켓` 으로 붙임
  (등락률 = 행의 현재가(KIS 정규장 종가) 대비, 종목별 60초 캐시). 그 시간대 체결이 없으면 안 붙임(전날 애프터마켓 값을 프리마켓처럼 쓰지 않음).
  yfinance 는 실패해도 빈 표를 주므로 빈 응답·봉 없는 종목은 '조회 실패'로 표시 (실패는 캐시 안 함). 표시 전용 — 예측 확률·매입가 계산엔 안 씀.
  대시보드 빅테크·ETF 는 원래 `ext` 가 있어서 `extended=False` (두 번 안 보이게)
- 화면: 배지 이름이 label 대로(주간거래/프리마켓/애프터마켓), 표 보기는 '프리/애프터/주간', 사이드바 미국 상태 아래 '애프터마켓 중 (~10:00)'
- 검증: pytest 252개 (+15: 시간대 경계(16:00·20:00·04:00·09:29·추수감사절·토요일·서머타임), Yahoo 5분봉에서 오늘 시간외 마지막 값·정규장 기준가·체결 없는 종목 빠짐·
  전날 애프터마켓 무시, 빈 응답/봉 없는 종목 = 오류, 행 종가 대비 등락률, 캐시·실패 미캐시, 대시보드는 extended=False, market/status 의 extended),
  고치기 전 코드로 새 테스트가 실패하는 것 확인, 화면 테스트 69개 (+1: 관심종목 카드·표·사이드바 애프터마켓), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS(해외 현재가 = 정규장 종가 304.41) + 가짜 Yahoo 5분봉(오늘 19:15 ET 307.5)으로 지금(미국 애프터마켓 시간)
  관심종목 AVGO → 현재가 304.41 + 애프터마켓 307.50 (+1.02%, 한국 09:15), 시간외 체결 없는 AAPL 은 표시 없음, 종목 조회 같음, 빅테크 구역엔 안 붙음,
  `/market/status` US extended = 애프터마켓 06:00~10:00. 빌드 화면에서 로그인 → 관심종목 미국 탭 배지·사이드바 '애프터마켓 중' 확인.
  **실서버 미검증**: 이 환경은 Yahoo 가 막혀 실제 5분봉 prepost 응답으로는 확인 못 함 (대시보드 시간외와 같은 호출 방식)

### 2026-11-26 — 프리·애프터마켓엔 현재가 자리에 그 가격 (종가 대신) (commit `36ebddc`)
- 사용자 의견: 애프터마켓이면 종가 $149.30 -3.91% + 배지 대신 '애프터마켓 $151.68 +1.59%' 만 보이는 게 맞음 (토스처럼) — 동의
- 화면만 바꿈 (서버 응답은 그대로 `daytime{label: 프리마켓/애프터마켓}`): `DaytimePrice.extPrice()`·`SessionTag`.
  관심종목 카드·표(등락률 칸도 시간외 기준), 종목탐색 상세 카드, AI 추천 카드의 현재가·등락률 자리에 '애프터마켓/프리마켓' 표시 + 그 가격·종가 대비 등락률.
  정규장 종가·그날 등락률은 표시(배지)에 마우스를 올리면 보임. 주간거래는 예전처럼 따로 배지 (요청 범위 밖)
- 그대로 둔 것: 투자종목(평가 손익이 정규장 종가 기준이라 섞이지 않게 배지로 따로), 상승 확률·추천 매입가·'현재가 대비 %'는 정규장 종가 기준
- 검증: 화면 테스트 69개 (애프터마켓 테스트를 '현재가 자리 = $307.50, 종가 $304.41·-12.19% 안 보임, 표·종목탐색·AI 추천도 같음, 마우스 올림 안내에 종가'로 강화 —
  고치기 전 화면으로 돌려 실패 확인), `bash scripts/check.sh` 통과 (pytest 252개).
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 종가 + 가짜 Yahoo 시간외 5분봉 + 빌드 화면에서 로그인 → 관심종목 AVGO 현재가 자리 '애프터마켓 $307.50',
  종목탐색 NVDA 상세 API 응답 = 현재가 180.2 + daytime 애프터마켓 181.5 (+0.72%) → 화면은 현재가 자리에 '애프터마켓 $181.50' (같은 응답 모양을 화면 테스트로 확인;
  이 환경은 실제 KIS 가 막혀 PER/PBR 조회가 시간 초과까지 기다려 상세 응답이 4분 걸림 — 실제 PC 에선 해당 없음)

### 2026-11-26 — KIS 잔고 대조: 체결 중 '기준 맞추기'가 수량을 두 번 더하던 버그 + 기준 맞추기 2단계 코드 없앰 (commit `12c1d87`)
- 사용자 화면: 삼립 앱 36 / KIS 24, 인크로스 앱 185 / KIS 183 (보유일 0) + '다를 때마다 2단계 코드가 불편'
- 원인: KIS 잔고에는 체결이 바로 들어오는데 앱 기록은 1분마다 체결 내역으로 반영 → 그 사이 화면에 '다릅니다' → 기준 맞추기를 누르면
  잔고(이미 일부 체결 포함)를 기록으로 삼고, 다음 체결 확인 때 그 체결을 **또 더함** (36 = 먼저 들어온 12 + 주문 24, 185 = 2 + 183)
- 고침 (`kis_trade._sync_fills`): 화면 상태(overview)·매수 직전 대조 전에 체결 내역을 먼저 기록에 반영 / 기준 맞추기 때는 오늘 주문의 체결을 '반영됨'으로만 표시(apply=False)하고 잔고를 기록으로 →
  두 번 안 더함 / 아직 체결 중인 주문이 있는 종목의 차이는 `pending`('(체결 중)', 1분 안에 저절로 맞춰짐 안내, 매수는 그래도 막음)
- 기준 다시 맞추기는 주문을 보내지 않고 앱 기록만 바꿔서 **2단계 코드 없음**(확인 창만, 관리자만) — 사용자 결정. 승인·다시 시작·설정은 그대로 2단계
- 이미 틀어진 기록(삼립 36 등)은 pull 후 '기준 다시 맞추기'를 한 번 누르면 KIS 잔고로 맞춰짐
- 검증: pytest 256개 (+4 `test_kis_trade.py`: 체결 중 기준 맞추기 → 나머지 체결 후 앱=KIS, 체결 확인 전에 화면을 열어도 경고 없음, 잔고만 먼저 바뀐 종목 = pending·직접 산 종목은 아님,
  앞 주문 체결 직후 다음 매수가 '기록 다름'으로 안 막힘 — 고치기 전 코드로 4개 모두 실패 확인), 화면 테스트 70개 (+1 체결 중 안내, 기준 맞추기 코드 칸 없음·코드 안 보냄), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 모의투자 서버(주문을 절반만 먼저 체결하게 바꿈)로 코드 없이 기준 맞추기 200 → 삼성전자 18주 승인 → 9주 체결 상태에서 화면 경고 없음 →
  체결 중 기준 맞추기 → 나머지 체결 후 화면 앱 = KIS = 18주·경고 없음·주문 filled 18/18.
  **실서버 미검증**: 실제 KIS 모의 서버에서 잔고와 체결 내역 중 어느 쪽이 먼저 바뀌는지 (어느 쪽이든 1분 안에 맞춰지고, 체결 중이면 '(체결 중)'으로 표시)

### 2026-11-26 — 종목탐색 미국 표(거래대금·급등·급하향·거래량 급증)에도 프리·애프터마켓 가격 (commit `1aac622`)
- 사용자 제보: 종목탐색 상세 카드는 '애프터마켓 $151.58' 인데 아래 표는 엔비디아 $149.30 (종가) 그대로
- `stocks._us_screener_sync`: Yahoo 스크리너 시세의 preMarketPrice·postMarketPrice·Time 을 행의 `_ext` 로 보관 (추가 호출 없음)
- `us_daytime.attach_screener`: 응답 때 지금이 프리/애프터마켓이고 그 시각이 오늘 그 시간대면 `daytime` 으로 (정규장 종가 대비), 시세에 없으면 앞쪽 30종목만 5분봉으로.
  캐시된 행은 안 바꾸고 `_ext` 는 응답에서 뺌. 화면(Screener.tsx): 관심종목과 같이 현재가·등락률 자리에 '애프터마켓' + 그 가격
- 검증: pytest 260개 (+4: 시세 값 사용·어제 값 무시·없으면 5분봉·원본 안 바뀜·장 밖이면 없음·5분봉은 30종목까지·yf.screen 필드 보관·라우트 응답에 _ext 없음 — 고치기 전 코드로 실패 확인),
  화면 테스트 70개 (애프터마켓 테스트에 종목탐색 표: 엔비디아 $151.68 +1.59%, 시간외 없는 마이크론은 종가), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 yf.screen(엔비디아 postMarketPrice 151.68)·가짜 5분봉, 시간대는 19:40 ET 로 고정(점검 시각에 애프터마켓이 끝나서) →
  /stocks/screener/us/trading_value 엔비디아 149.3 + 애프터마켓 151.68(+1.59%, 5분봉 안 부름), 브로드컴은 5분봉 307.5, 마이크론은 5분봉 없음 → 오류 표시(화면은 종가)
  **실서버 미검증**: 실제 Yahoo 스크리너 응답에 postMarketPrice·preMarketPrice 가 오는지 (안 오면 앞쪽 30종목만 5분봉으로 표시)

### 2026-11-26 — KIS 모의투자: 장중 실시간 감시 · 승인한 매수는 조건 맞으면 지정가 · 자동 손절 · 급변 매수 자동 취소 (commit `09b9735`)
- 사용자 지적: '시장 마지막 가격으로 하루 한 번만 판단하는 건 틀린 방식 — 주식은 장중에 계속 바뀌고 대형 악재·호재로 급등락이 나올 수 있다'.
  사용자 결정(2026-11-26): **손절 매도와 매수 취소는 승인 없이 자동 + 휴대폰 알림**. '무엇을 살지'(AI 판단)는 하루 한 번 그대로 (AI 가 일봉으로 만들어지고 검증됨 — 단타는 비추천으로 설명)
- `kis_trade.watch()` (loop 안 5초마다, 장중 09:01~15:20): KIS 실시간 체결가(kis_ws 구독) → 없으면 REST 멀티종목 시세(15초), 못 받은 종목은 판단 안 함
  - **자동 손절**: 보유 종목이 손절가 이하 → `source="stop"` 시장가 매도 (승인 없음, 하루 주문 횟수에 안 막힘, 긴급 정지 중엔 안 함·하루 손실 한도 정지 중엔 함, 2분 뒤 재시도·하루 3번, 파는 중·결과 모름이면 안 함)
  - 목표가 도달 = 매도 **제안** (예전대로 승인 필요, 거절하면 그날 다시 안 물음)
  - **급변 → 매수 자동 취소**: 제안가 −6%(허용×2) 넘게 하락 · 10분 안 최고가 대비 −3% 넘게 급락 → 승인 대기·조건 대기 매수 취소, 접수된(안 체결) 매수는 KIS 취소. 정지 중이면 접수된 매수도 취소
  - **승인한 매수 = 조건부**: 개장 5분 뒤부터, 제안가 +3% 이하(넘으면 막지 않고 **기다림**), 코스피·코스닥 −2% 이내(못 받아도 기다림), VI·거래 정지 아님(주문 직전 REST 현재가 `vi_cls_code`·`temp_stop_yn`)
    → **지정가** = 현재가 × 1.003 을 호가 단위로 올림 (`kis_order.order(price=)` ORD_DVSN 00, `tick_size`/`tick_up`). 기다리는 이유는 주문 메모에, 감사 로그는 이유가 바뀔 때만
  - 지정가를 KIS 에 미리 걸어 두지 않고 앱이 보다가 보냄 → 서버가 꺼지면 '안 사는 쪽'
- 새 한도 3개 (화면 설정에 자동 표시): 10분 급락 → 매수 취소(3%), 지수 하락 → 매수 보류(2%), 매수 지정가 여유(0.3%). 업데이트 전 DB 는 `_limits()` 가 기본값으로 채움
- `cancel_sent` 고침: 취소 전에 들어온 체결을 먼저 기록하고 취소 요청 시각(`cancel_req`)을 남겨 체결 내역에 반영되면 cancelled/partial — 예전엔 바로 'cancelled' 로 바꿔 **일부 체결분이 앱 기록에서 빠질 수 있었음**
- 새 컬럼 `kis_orders.limit_price`·`cancel_req` (init_db 자동 ALTER), 체결 내역 `cncl_cfrm_qty`
- 알림(ntfy): 자동 손절 매도(긴급) · 매수 자동 취소(높음) · 조건 충족 매수 주문(보통) · 자동 취소 실패(긴급) — 기존 제안·체결·막힘·정지에 더해
- 검증용 시뮬레이션: AI 모의투자 과거 시뮬레이션에 **급변 보호**(`entry_guard`, 기본 켬, 시뮬레이션만) — 시가 +3% 넘게 출발하면 저가가 +3% 까지 올 때 그 값에 삼, −6% 넘게 출발하면 안 삼.
  결과에 '안 산·기다렸다 산 매수' 건수, '기본 방식' 비교에서 같이 꺼짐. 10분 급락·VI·지수 보류는 일봉으로 알 수 없어 시뮬레이션에 없음
- 화면(KisTrade): 설명 문구, 상태 줄 '실시간 감시 5초마다 · N종목 (실시간 체결가 N · REST N · 가격 못 받음 N) · 지수', 자동 규칙 3칸(현재 한도 값으로), '자동 손절'·'장중 목표가' 표시,
  지정가·시장가 표시, 정지 중 '손절 자동 매도는 계속' 여부
- 문서: kis-mock-trading.md (왜 나눴나 · 2-1 장중 감시 규칙 표 · 알림 · 안전장치 · 미검증 항목), CLAUDE.md
- 검증: pytest 277개 (+21 `test_kis_trade.py` 19: 비싸면 기다렸다 내려오면 지정가 71,800 · 급락 자동 취소 · 개장 5분 전 매수 대기/매도는 09:01 · VI·지수 −2.4%·지수 못 받음 대기 ·
  10분 급락 → 조건 대기·접수된 매수 취소(KIS 취소, 알림 1번) · 15분에 걸친 하락은 아님 · 자동 손절(시장가·알림·두 번 안 팖·접수 중 재전송 안 함) · 긴급 정지 중엔 손절 안 함/손실 한도 정지 중엔 함 ·
  손절은 하루 횟수에 안 막힘·2분 뒤 재시도 · 목표가는 제안·거절하면 다시 안 물음 · 가격 못 받으면 판단 안 함 · 손실 한도 정지 → 걸린 매수 취소 · 일부 체결 후 취소 = partial·5주 보유 ·
  예전 DB 한도 기본값 · 실시간→REST 순서·15초·오래된 값 버림 · 지수 둘 중 나쁜 값·60초 캐시·실패 None · 경계값(+3.0% 허용·−2.0% 보류·09:05·−6.0%) · 호가 단위·지정가 요청 형식 /
  `test_papertrade.py` +2: guarded_entry 경계 · 급변 보호 시뮬레이션이 규칙 밖에서 안 삼), 화면 테스트 70개 (감시 줄·자동 규칙·조건 대기 이유·지정가·자동 손절/급변 취소 기록·
  긴급 정지 중 문구 · 시뮬레이션 급변 보호 옵션·결과 건수·실시간 계좌엔 옵션 안 보임), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 서버(실제 TR·필드 이름: 현재가 vi_cls_code·멀티종목·업종지수·잔고·주문·취소·체결 cncl_cfrm_qty) + 가짜 ntfy, 실제 장중 시각(11/26 10:55 KST):
  73,000원(+4.3%)에 승인 → 기다림 → 71,000원 → 지정가 71,300원 14주(ORD_DVSN 00) · 000660 180,000원(손절 186,000) → **6초 안에** 승인 없이 시장가 10주 ·
  NAVER 접수 후 200,000 → 193,000 → 자동 취소(KIS 취소 확인) · 코스닥 −2.5% → 매수 보류 · 푸시 5건(매수 주문·자동 손절·체결 2·자동 취소) · 웹소켓 없이 REST 로 동작 ·
  빌드된 화면을 그 서버에 붙여 /kis 열기(콘솔 오류 0) · 서버 로그 Traceback 0
  **실서버 미검증**: 실제 KIS 모의 서버의 지정가 주문·취소 후 체결 내역 값(`rmn_qty`·`cncl_cfrm_qty`), 현재가 `vi_cls_code` 실제 값(VI 때), 장중 실제 웹소켓 체결가로 감시되는지

### 2026-11-26 — KIS 화면: 안전장치·매매 규칙 칸 정렬 · 잔고 조회 EGW00215 재시도 · 실시간 연결 상태 표시 (commit `ddf866c`)
- 사용자 화면 제보: ① 설정 칸이 라벨 길이(범위가 붙어 두 줄이 되는 것) 때문에 입력칸 높이가 들쭉날쭉 → '주문 한도 / 장중 감시 규칙 / AI 매매 규칙' 3묶음,
  이름·범위를 각각 한 줄로 나눠 같은 줄 입력칸 위치가 같게 (매매 규칙 범위는 서버 `param_meta` 로 — 화면에 숫자를 따로 적지 않음)
  ② '잔고를 못 받음: KIS VTTC8434R 실패 (HTTP 500, EGW00215) 원장에서 허용 가능한 초당 거래건수를 초과' → `kis_api._request` 가 EGW00215 를 **조회(GET)만** EGW00201 처럼 기다렸다 재시도 (주문 POST 는 다시 안 보냄)
  ③ 감시 줄이 '실시간 체결가 0 · REST 3' → 왜 실시간이 안 되는지 보이게 `watch.ws`(kis_ws 연결·마지막 오류) 를 상태에 넣고 '실시간 체결가 연결 안 됨 (이유) — REST 시세(15초)로 감시 중' 표시
- 검증: pytest 279개 (+2: EGW00215 조회는 재시도·주문은 1번만(고치기 전 코드면 조회도 실패), 상태에 ws·param_meta), 화면 테스트 70개 (설정 묶음 3개·묶음마다 첫 줄 입력칸 높이 같음·범위 '1 ~ 15'·실시간 연결 안 됨 이유),
  `bash scripts/check.sh` 통과, 스크린샷으로 설정 칸 정렬 확인. **실서버 미검증**: 사용자 서버에서 웹소켓이 왜 0 인지 (이번 표시로 이유 확인 필요)

### 2026-11-26 — 휴대폰 알림을 누르면 웹 화면(그 주문 위치)으로 · KIS 화면 휴대폰용 카드 보기 (commit `5cc9ca1`)
- 사용자 요청: ntfy 알림을 누르면 (앱은 아니어도) 웹 홈페이지로 가서 보게 + 모바일용 화면
- 알림 링크: `notify.app_url(path)` = 사이트 주소(`NTFY_CLICK_URL` 의 주소 부분 → 없으면 클라우드 `DOMAIN` → https://DOMAIN) + 경로.
  KIS 알림은 모두 `/kis?order=번호`(제안·정지는 `/kis`), 알림 시험도 `/kis`. `docker-compose.cloud.yml` 이 `deploy/.env`(DOMAIN) 를 backend 에도 넘김 → 클라우드는 설정 없이 동작 (update.sh 의 `up -d --build` 로 적용).
  예전처럼 NTFY_CLICK_URL 에 경로까지 넣었으면 경로 없는 알림은 그 주소 그대로. 상태 `notify.link` → 화면 '알림을 누르면 주소…' / 없으면 노란 안내
- 로그인이 풀린 채 링크를 열면 `/login?next=원래 주소` → 로그인 후 그 화면으로 (`safeNext`: 사이트 안 경로만 — `//evil.com`·`/\\`·https:// 거부 = 다른 사이트로 보내는 주소 조작 방지)
- KIS 화면 `?order=번호`: 그 주문(진행 중 목록, 끝난 주문이면 주문 기록)으로 스크롤 + 파란 테두리 강조
- 휴대폰 폭(640px 이하, `useNarrow`): 잔고·제안·주문 기록·감사 로그를 표 대신 카드, 자동 규칙은 접기, 설정은 요약 + '설정 보기·바꾸기'(펼치면 2열, 이름 두 줄 높이 고정), 승인 줄은 화면 아래에 붙음
- 검증: pytest 281개 (+2 `test_notify.py`: 주소 모르면 링크 없음·DOMAIN·NTFY_CLICK_URL 우선(경로 무시)·예전 경로 설정 유지·이상한 DOMAIN 거부·KIS 알림이 /kis?order=번호),
  화면 테스트 74개 (+4: 390px 알림 링크 → 그 주문 카드 강조·화면 안·표 없음·규칙/설정 접힘·설정 2열 높이·휴대폰 승인 / 끝난 주문은 기록 카드 강조 / 로그인 풀림 → 로그인 → 그 화면 / next=//evil.com → 첫 화면),
  `bash scripts/check.sh` 통과. **실서버 확인**: 실제 `app.main` + 가짜 KIS·가짜 ntfy, `DOMAIN=mystock.duckdns.org` 로 켜서 알림 시험 click = https://mystock.duckdns.org/kis,
  주문 알림 click = …/kis?order=5 → 빌드된 화면을 390px 로 그 주소 열기: 주문 기록의 #5 카드 강조·화면 안 (처음엔 기록 쪽 강조 표시가 빠져 있던 것을 여기서 찾아 고침), 콘솔 오류 0 · Traceback 0
  **실서버 미검증**: 실제 휴대폰 ntfy 앱에서 알림을 눌렀을 때 브라우저가 열리는지 (Caddy 접속 비밀번호 → 앱 로그인 → 그 화면)

### 2026-11-26 — 휴대폰 화면 다듬기 (전 화면 390px 점검) (commit `3fdfc44`)
- 사용자 요청: 모바일에서 UI 적으로 고치는 게 나은 곳을 찾아서 고치기. 12개 화면을 390px 로 캡처해 보고 고친 것:
  - **경제 캘린더**: 표에서 이벤트 이름이 한 글자씩 세로로 쪼개짐 → 휴대폰은 일정 1개 = 한 칸 (이름·날짜 / 실제·이전·변화, 누르면 해설)
  - **AI 모의투자**: 거래 내역 '매/수' 세로 쪼개짐·보유 종목 표 오른쪽 잘림 → 카드 (거래 = 구분·종목·수익률 / 시각·수량×가격·손익 / 사유)
  - **투자종목**: 수량·평단가·수익률·평가손익·오늘 손익 5칸 고정이라 오른쪽이 잘림 → 폭에 따라 줄바꿈 (휴대폰 3+2칸)
  - **대시보드**: '새로고침' 버튼이 새/로/고/침 세로 → 한 줄 고정 · 빅테크 이름 '브/로드컴' → 종목코드 아래 한 줄
  - **예측 검증**: '예측 방식별 적중률' 6칸 표 제목이 세로로 쪼개짐 → 방식별 카드 (2열 수치)
  - **종목탐색 표**: 이름 '삼성전/자'·'거래대/금' 두 줄, 카드 밖으로 잘림 → 칸 여백 줄이고 한 줄, 빈 칸·추세 아이콘·'관심' 글자 숨김(별 아이콘만), 넘치면 표 안에서만 가로 스크롤
  - **챗봇 버튼**: 54px 가 내용 오른쪽(손절가·버튼)을 가림 → 휴대폰은 44px·가장자리(아이폰 아래 안전 영역 고려), 페이지 아래 여백 72px, 챗봇 창은 화면 폭에 맞춤
- 공통 `components/common/useNarrow.ts` (640px 이하) 를 캘린더·AI 모의투자·예측 검증이 같이 씀
- 검증: 화면 테스트 75개 (+1 '휴대폰 390px': 캘린더 표 없음·이벤트 이름 폭 120px↑·눌러서 해설 / 새로고침 버튼 높이 / 투자종목 '오늘 손익' 칸이 화면 안 / AI 모의투자 표 없음·챗봇 버튼 ≤46px /
  예측 방식 카드 / 종목탐색 이름 한 줄·표가 카드 안 / 빅테크 이름 안 잘림 · 각 화면 가로 스크롤 없음, 기존 '모든 화면 — 모바일' 을 12개 화면으로 늘리고 스크린샷), pytest 281개, `bash scripts/check.sh` 통과.
  고친 뒤 12개 화면 390px 스크린샷을 다시 보고 확인 (API·백엔드 변경 없음 — 화면 배치만)

### 2026-11-26 — Oracle VM 자동 재시도: '응답 시간 초과'에서 멈추던 것 (commit `27e68f2`)
- 사용자 제보: `deploy/oci-launch-retry.sh` 340번째 시도 뒤 `다른 오류 — 중단: "The request timed out. The request may have reached the service and the operation may have completed."`
  → 예전엔 '자리 없음'·429·한도 초과 말고는 전부 중단. 이 오류는 VM 이 실제로 만들어졌을 수도 있는 경우
- 고침: 매 시도 전에 이름(`stock-app`)으로 지워지지 않은 VM 이 있는지 먼저 확인(`find_existing`, TERMINATING 제외) → 있으면 그 VM 으로 공인 IP 단계 (두 번 만들지 않음 — A1 은 무료 한도 안에서 여러 개 만들어질 수 있어서).
  시간 초과·연결 끊김·5xx·InternalError(자리 없음 문구가 아닌 것)는 60초 쉬고 다시, 연속 10번이면 중단. 자리 없음이 오면 연속 횟수 초기화. 그 밖의 모르는 오류는 예전처럼 바로 중단
- 문서: setup-cloud.md (PC 자동 재시도 — 이 오류가 나와도 그대로 두면 됨, 예전 스크립트로 멈췄으면 pull → docker rm → 다시 실행)
- 검증: `bash -n` + 가짜 `oci`·`sleep` 명령(PATH 앞에 둠, 실제 OCI 응답 문구)으로 4가지: ① 자리 없음 → 시간 초과(실제로는 생성됨) → 다시 안 만들고 그 VM·IP (launch 2번) ② 시간 초과 2번(안 만들어짐) → 3번째 성공
  ③ 시간 초과 10번 연속 → 중단(exit 1) ④ 권한 오류 → 바로 중단. `bash scripts/check.sh` 통과 (앱 코드 변경 없음). **실서버 미검증**: 실제 OCI 에서 시간 초과 뒤 instance list 에 바로 보이는지 (안 보이면 다음 시도가 'LimitExceeded' 또는 두 번째 생성 — 1 OCPU/2GB 라 무료 한도 안)

### 2026-11-26 — KIS 모의투자: 장중에도 AI 가 다시 판단해서 좋은 종목이면 매수 제안 (commit `e04abd3`)
- 사용자 요청: "여기도 AI 판단으로 장중 좋은 종목 있으면 제안하게" (KIS 모의투자 'AI 주문 제안' — 예전엔 장 마감 15분 뒤 하루 한 번만)
- `kis_trade.propose_intraday`: 10:00~14:00 를 고르게 나눈 시각(설정 '장중 AI 제안 횟수' `intraday_runs`, 기본 3 = 10:00·12:00·14:00, 0 = 끔, 최대 5)에
  장 마감 후와 **같은 판단 함수**(`papertrade.analyze_live(intraday=True)` → `pe.decide`)로 다시 판단 → **새 매수만** 제안 (`source='intraday'`, 이유 '장중 판단 HH:MM — …', 오늘 15:30 까지 유효, 휴대폰·메일 알림).
  오늘 미완성 봉 = 지금 가격을 종가로, 거래량은 지난 장 시간 비율로 하루치 환산(`project_today`, 최소 10%), 시장 상태(지수)는 확정 종가.
  제외: 보유 · 직전 장 마감 뒤 제안·주문 있었던 종목(어제 저녁 거절 포함) · 오늘 +허용%(3) 넘게 오름 / −허용×2%(6) 넘게 빠짐(`intraday_chase`). 승인 대기·진행 중 매수 = 산 것으로 보고 현금·보유 자리에서 뺌.
  장 마감 후 제안은 만료 안 함. 판단(몇 분)은 잠금 밖 + `schedule_intraday` 가 뒤에서 실행 → 그동안 손절·급변 감시 안 멈춤. 놓친 시각은 한 번으로 합침, 실패해도 그 시각은 다시 안 함
- API: `POST /kis/propose?intraday=true`, 상태에 `intraday {slots, done, running, last, result, error}`. 화면: 장중이면 버튼 '지금 장중 판단', 제안 구역에 오늘 시각(지난 건 줄 긋기)·마지막 결과·실패 사유, 구분 '장중 AI', 설정 묶음 '장중 AI 제안'
- 한계(문서에 적음): AI 는 확정 종가로 만들어지고 검증됨 — 장중 판단은 근사라 덜 검증 (그래서 제안만, 승인 필요). 일봉 시뮬레이션으로는 재현 불가
- 문서: kis-mock-trading.md (2-2 장중 AI 제안 · 하루 흐름 · 미검증), CLAUDE.md
- 검증: pytest 289개 (+8 `test_kis_trade.py`: 제안 시각 나누기·놓친 시각 합침·어제 기록 무시·장 밖/토요일/0=끔 · 추격/급락 경계(+3.0% 허용·−6.0% 허용) ·
  오늘 거래량 환산(절반 시간 → 2배·최소 10%·장 끝/오늘 봉 없음 그대로·원본 안 바꿈) · 새 매수만(보유·제안 중·어제 거절·+5%·점수 낮음 제외, 장 마감 후 제안 그대로, 오늘 15:30 기한, 알림, 다음 판단에서 다시 안 물음, 승인 → 지정가 주문) ·
  승인 대기 매수 몫 현금 예약 · 장 밖·정지 중 거부(진행 중 표시 안 남음) · API `?intraday=true` · 뒤에서 한 번만 실행·설정 0 이면 안 함), 화면 테스트 75개 (장중 제안 줄·버튼 '지금 장중 판단' → `?intraday=true`·설정 묶음 4개·기록 '장중 AI'),
  `bash scripts/check.sh` 통과. **실서버 확인**: 실제 `app.main` + 가짜 KIS 서버(일봉 FHKST03010100 — 오늘 봉 = 지금 가격) + 가짜 지수(Yahoo 막힘), **실제 장중 시각(11/26 14:43 KST)**:
  서버 켜고 20초 뒤 자동으로 놓친 10:00·12:00·14:00 을 한 번으로 실행(약 2분, 25종목) → 'NAVER +5.5% 쫓아가서 안 삼'·'POSCO홀딩스 −7.3% 급락 중' 제외 메모 → '지금 장중 판단' API 72초 → 새 매수 제안 4건(15:30 기한) + 푸시 1건 →
  다시 실행하면 '승인 대기 매수 4건(9,600,000원)은 이미 산 것' · 0건 → 삼성전자 승인(2단계) → 지정가 70,300원 28주(ORD_DVSN 00) → 빌드 화면에 붙여 /kis 열기(장중 제안 줄·버튼·'장중 AI' 표시, 콘솔 오류 0), 서버 Traceback 0
  **실서버 미검증**: 실제 KIS 일봉이 장중에 오늘 봉을 지금 가격으로 주는지(그렇다는 전제 — `_closed_only` 가 그래서 있음), 실제 KIS 로 장중 판단 한 번에 걸리는 시간(일봉 호출 종목당 4번)

### 2026-11-26 — KIS 장중 AI 제안: 하루 3번 → 5분마다 (일봉 하루 한 번 캐시 · 두 번 연속 통과한 종목만) (commit `6a79f45`)
- 사용자 요청: "하루 3번은 너무 적다, 3~5분마다 계속하면 안 돼?"
- 그냥 자주 돌리면 생기는 문제 두 가지를 같이 고침:
  ① 부하 — 예전엔 판단마다 대상 종목 1년치 일봉을 다시 받음(KIS 100~200번, 1~2분). → `papertrade._intraday_stocks`: 지난 일봉은 **하루 첫 판단 때 한 번만** 받아 `_intra` 에 두고,
    판단마다 `quote.live_prices`(웹소켓 → 멀티종목 시세)로 오늘 봉만 고침(종가 = 현재가·고가/저가 넓힘·누적 거래량). 현재가 없는 종목은 뺌, 일봉 실패 종목은 30분 뒤 다시.
    점수는 오늘 행만 계산, 학습형 비중(`_intraday_aw`, 확정 일봉으로)·지수(`_intraday_index`)는 하루 한 번. 날짜가 바뀌면 처음부터
  ② 잡음 — 자주 볼수록 잠깐 튄 가격으로 기준을 넘는 일이 늘어남 → **자동 판단은 두 번 연속 매수 조건을 통과한 종목만 제안** (state `intraday.seen`, 앞 통과가 간격×2.5 안, 한 번 끊기면 처음부터).
    처음 통과한 종목은 '확인 대기'. '지금 장중 판단' 버튼은 바로 제안
- 설정 `intraday_runs`(하루 횟수) → `intraday_every_min` '장중 AI 판단 간격 (분, 0 = 끔)' 기본 5, 0 또는 3~60. 시간 09:30~15:00 (예전 10:00~14:00).
  판단 시작 시각 기준 간격, 앞 판단이 안 끝났으면 안 겹침. 제안이 없으면 판단 기록·감사 로그를 안 남김 (5분마다 쌓이지 않게)
- 상태 `intraday {every, from, to, runs, next, running, last, result, error, notes, waiting, took}`. 화면 '장중 AI 판단' 줄: 간격·오늘 횟수·마지막 결과(걸린 초)·다음 시각·확인 대기 종목
- 검증: pytest 291개 (`test_kis_trade.py` 간격 판단(09:30/15:00 경계·5분·어제 기록·토요일·0=끔·1·2·61 거부·예전 설정 이름 무시) · 첫 통과는 확인 대기·감사 로그 안 남김 → 5분 뒤 제안 ·
  연속 끊김(통과 못 함·20분 빔)이면 처음부터·손으로 누르면 바로 · 예약: 09:30 전 안 함·5분 안 두 번 안 함·몇 초 일찍 허용·진행 중이면 안 겹침·0 이면 안 함·next 시각 /
  `test_papertrade.py` +1: 일봉·지수·비중은 두 번째 판단에서 다시 안 받음·오늘 봉 = 지금 가격·현재가 없는 종목 뺌·일봉 실패 종목만 30분 뒤 다시·날짜 바뀌면 전부 다시),
  화면 테스트 75개 (장중 판단 줄 문구·확인 대기·설정 이름), `bash scripts/check.sh` 통과.
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 서버(일봉·멀티종목 시세) + 가짜 지수, 시계만 오늘 10:00 부터 흐르게(실제 장이 끝나서), 간격 3분: 서버 켜자 자동 판단 1번(일봉 받기 150번 호출, 115초) →
  '확인 대기 4' → 3분 뒤 2번째 판단 **1.1초**·제안 4건 → 3·4번째 1.0~1.1초·0건(이미 제안한 종목 뺌), 일봉 호출은 첫 판단 뒤 0번(멀티종목 시세만), 감사 로그는 제안 때 1줄만,
  빌드 화면을 붙여 /kis '장중 AI 판단 … 3분마다 · 오늘 4번 · 마지막 10:09 … (1초) · 다음 10:12' (콘솔 오류 0), 서버 Traceback 0.
  이 과정에서 고친 것: 예약 시작 시각을 시스템 시계로, 비교는 앱 시계(`_kst`)로 해서 어긋날 수 있던 것 → 둘 다 `_kst()` (실제 운영에선 같은 값이라 영향 없었음)
  **실서버 미검증**: 실제 KIS 로 첫 판단 시간·그 뒤 판단이 몇 초인지, 웹소켓/멀티종목 시세 누적 거래량(`acml_vol`)이 오늘 봉 거래량으로 맞는지
### 2026-11-26 — 투자 대가 포트폴리오 · 가치주 찾기 · 쌍끌이/개미 수급 → AI 추천·퀀트 점수에 반영 (commit `448c063`)
- 사용자 요청: 토스의 '투자 대가의 포트폴리오'·'저평가 성장주/가치주' 같은 기능을 넣고, 대가가 산 종목·가치주를 AI 추천·주식 점수에 반영.
  국내는 외국인·기관 쌍끌이, 개미 투자 동향도
- **투자 대가** (`gurus.py`, 화면 `/gurus`): 버핏·리 루·파브라이·캐시 우드·달리오 등 33명의 SEC 13F 공시 (대가당 최근 8분기).
  CUSIP→티커는 OpenFIGI → 못 찾으면 SEC 공식 회사 목록에서 이름 맞추기. 대가별 비중·신규/추가/축소/전량 매도·최근 1년 추정 수익률(토스 방식),
  '대가들이 산 종목'(보유·이번 분기 산·판 대가 수), **따라 사기 검증**(공시 다음 거래일 종가에 사서 63거래일, S&P500 대비)
- **가치주 찾기** (`fundamentals.py`, 화면 `/value`): 국내 = 네이버 증권 분기 실적으로 TTM PER·PBR·ROE·영업이익률·전년 동분기 성장률·배당을 직접 계산,
  토스식 조건 9개(저평가 성장주·성장 기대주·안정 성장주·아직 저렴한 가치주·고수익 저평가·저평가 탈출·돈 잘 버는 회사·고배당주·흑자 전환).
  미국 = Yahoo 스크리너 조건 8개(Yahoo '저평가 성장주', 미래의 배당왕 = 배당 3년↑ 연속 증가 등)
- **수급 동향** (`flows.py` 확장, 화면 `/flows`): 수급 수집 대상을 추천·관심 종목 → 거래대금 1억↑ 국내 전 종목으로. 쌍끌이(외국인·기관 동반 순매수) 연속 일수,
  외국인/기관/개미 순매수·순매도 상위, 동반 순매도, 날짜별 개인·외국인·기관 합계(개미 동향 막대). 처음 업데이트 뒤엔 `signals.loop` 가 한 번 전 종목 30일치를 받음
- **AI 반영 원칙 — 검증된 것만 점수에, 나머지는 근거로만**:
  ① 퀀트 점수에 일봉 밖 요인 3개 추가 — 가치(E/P·B/P)·수익성(ROE·영업이익률)·수급(전날까지 5일 외국인+기관 순매수 ÷ 거래대금).
  다른 요인처럼 과거 20거래일 뒤 성과와의 순위 상관(IC)이 양수인 만큼만 비중, 검증 날짜 15일 미만이면 0 ('쌓는 중' 표시).
  실적은 **공시 기한 뒤부터** 알려진 것으로 봄(1~3분기 +45일, 4분기 +90일) → 과거 날짜에도 미래 실적 안 씀.
  ② AI 추천 장기 점수 = 기존 점수 + 신호 보정 (`signals.apply_longterm`): 국내 가치·수익성·수급은 퀀트 비중 > 0 일 때만 ±최대 5점,
  미국 대가 신호는 따라 사기 검증 통과(표본 30↑·평균 초과 > 0·이긴 비율 50%↑) 일 때만 0~10점. AI 추천 카드·종목 상세에 대가·PER/PBR/ROE·쌍끌이 배지 + 보정 내역
- 새 파일: `services/gurus.py·fundamentals.py·signals.py`, `routes/signals.py`, 화면 `Gurus·ValueScreens·Flows.tsx`, `SignalBadges.tsx`. 설정 `SEC_USER_AGENT`(선택)
- **실데이터 결과** (이 환경에서 실제 SEC·OpenFIGI·Yahoo·네이버 호출):
  - 13F: 대가 33명 공시 264건, 종목 807개, 처음 수집 약 8분(티커 변환), 그 뒤 34초. 티커 못 찾은 종목 55개(작은 비중)
  - **따라 사기 검증: 855건 — S&P500 대비 평균 −2.15%p, 이긴 비율 42%** (대가 2명↑ 같이 산 종목은 −6.2%p) → 검증 미달이라 **AI 점수엔 안 넣고 근거로만** 표시
  - 국내 재무: 시총 상위 360종목 네이버 분기 실적 31초. Yahoo 일봉으로 만든 퀀트 요인과 합쳐 보니 **가치 요인 IC +0.118 → 비중 약 50%**,
    뒤쪽 기간 검증 상위−하위 +4.3%p (일봉 요인 중엔 안정성만 양수). 실제 KIS 전 종목·수급 요인은 실서버 미검증
- 검증: pytest `test_signals.py` 22개 (13F XML 파싱(옵션·채권 제외·합침)·신규/추가/축소/전량 매도·추정 수익률·오래된 공시 제외 · 따라 사기: 공시 **다음** 거래일 매수·
  보유 끝난 뒤 가격을 바꿔도 결과 같음·기간 안 끝나면 pending·검증 기준·가산점 · 이름 매칭(약어·잘린 이름·클래스 모호·동명 회사) · 네이버 파싱(예상치 제외)·공시 기한·
  **기한 전 날짜는 새 실적을 바꿔도 값 같음** · 조건 검색 · 쌍끌이 연속·문구·순위·개미 합계 · 수급 요인은 **그날 수급을 바꿔도 그날 값 같음** · 전 종목 수집 묶음 저장·덮어쓰기·실패 건너뜀 ·
  퀀트 추가 요인: 날짜 부족이면 비중 0 / 충분하면 비중 · 장기 점수 보정은 비중 > 0 일 때만 · API 9개 경로·404·400·502),
  화면 테스트 +6 (투자 대가 목록·상세·대가들이 산 종목·검증 / 가치주 국내·미국·기억·오류 문구 / 수급 동향 / 추천 카드·종목 상세 배지 / 퀀트 '쌓는 중'),
  퀀트 +1 (저장한 요인 원값으로 다시 계산 — KIS 안 부름·추가 요인 들어감·원값 없으면 안 함), `bash scripts/check.sh` 통과 (pytest 313개, 화면 81개).
  이 과정에서 고친 것: 기존 퀀트 스캔 테스트가 요인 원값 파일을 실제 `app/data` 에 쓰던 것 → 임시 폴더로
  **실서버 확인**: 실제 `app.main`(종목마스터만 작은 목록 — KIS 다운로드가 막혀서) + 위에서 받은 실데이터 → 로그인 → `/api/gurus`·`/gurus/stocks`·`/gurus/buffett`·`/value/KR/…`·
  `/value/US/dividend`(실제 Yahoo)·`/flows/overview`(KIS 막혀 빈 목록 + 안내) 응답 확인, 빌드 화면을 붙여 /gurus·/value·/flows·버핏 상세·검증 탭 열기 (콘솔 오류 0)
  **실서버 미검증**: KIS 로 전 종목 수급 수집(약 1,800번 호출 — 실서버 3~5분, 모의서버는 더 오래)·쌍끌이 목록, 실제 스캔 종가로 계산한 국내 가치주 표, 퀀트 가치·수급 요인 비중
### 2026-11-26 — KIS 모의투자 미국(해외) 주문 + AI 판단 후보 넓히기(가치주·쌍끌이·투자 대가) + 대가·개미 검증 (commit `9fc9e1f`)
- 사용자 질문·결정: "AI 모의투자·KIS 주문에도 투자 대가·가치주·수급이 들어간 거지?" → 확인해 보니 퀀트 점수를 통해 간접적으로만, 후보 목록은 그대로였음.
  결정: ① **KIS 해외(미국) 모의 주문도 지금** ② 대가는 무조건 따라가지 않고 **AI 가 다시 분석해서, 그 방식이 과거 검증을 통과할 때만** 매수 후보로
  ③ 국내 판단 후보에 **가치주 찾기 상위 · 쌍끌이** 추가 ④ '개미만 사는 종목' 감점은 **과거 사례를 보고 맞으면 하고 아니면 안 함**
- **KIS 미국 주문** (`kis_order.us_*`, `kis_trade` 시장별): 국내와 같은 흐름(제안 → 2단계 승인 → 장중 조건 맞으면 지정가 주문, 손절·급변 취소 자동)을 미국 정규장(뉴욕 시각)에.
  처음엔 꺼짐('다시 시작' 2단계 코드로 켬). 모의 서버는 해외 시장가가 없어 매도도 현재가 −1% 지정가. 한도 달러(1회 $1,500 · 하루 손실 $400). 지수 = SPY·QQQ.
  화면 KIS 모의투자 주문에 🇰🇷 국내 / 🇺🇸 미국 탭(`?market=US`, 금액·시간 표시가 따라 바뀜), 휴대폰 알림에 [미국] 표시·`/kis?market=US&order=`.
  구조: `kis_trade` 를 시장 값(ContextVar `mk()`)으로 국내·미국 같은 코드 — 주문·감사 로그에 `market` 칸(예전 행은 KR), 설정 행 id 1 국내 · 2 미국
- **판단 후보 넓히기** (`signals.live_candidates` → `papertrade._live_universe`, AI 모의투자 실시간 계좌와 KIS 주문 둘 다): 후보만 늘고 사고팔지는 AI 점수.
  이유(가치주·쌍끌이·대가 매수)가 판단 사유 끝에 붙음. 국내 = 가치주 조건 상위 10 + 쌍끌이 2일↑ 10, 미국 = 대가가 이번 분기 산 종목(대가+AI 필터 검증 통과 때만)
- **대가 + AI 필터 검증** (`gurus.ai_filter` → `validation_ai`): 대가가 산 종목 중 공시일 종가까지의 데이터로 AI 매수 조건(AI 점수 60↑·상승확률 55%↑·50일선 위) 통과한 것만 샀다면.
  **실데이터 결과: 1,003건 중 AI 통과 157건, 기간 끝난 141건 — S&P500 대비 평균 −4.55%p, 이긴 비율 34.8% → 미달** → 대가 종목은 지금 후보에 안 넣음 (이유로만 표시).
  매일 다시 계산해서 나중에 통과하면 자동으로 후보에 들어감. 화면 투자 대가 → 따라 사기 검증에 표시
- **개인만 순매수 감점 검증** (`flows.retail_check`): 개인 5일 순매수 > 0 이고 외국인+기관 < 0 인 종목을 **다음 날 종가**에 샀다면 20거래일 뒤 같은 날 전 종목 중간값 대비.
  표본 300↑·10일↑·평균 −0.5%p 이하·이긴 비율 47% 이하일 때만 AI 점수 −5. 지금은 수급이 30일치라 판단할 사례가 거의 없어 **감점 안 함** (화면 수급 동향에 결과)
- 검증: pytest **322개** (+9: `test_kis_trade.py` 미국 5개 — 뉴욕 시각·장 시간·추수감사절 휴장·달러 표시·달러 한도 / 처음 꺼짐 → 2단계로 켜기·국내와 주문·로그 분리 /
  지정가 매수(200×1.003=$200.60·한도 $1,500 → 7주)·체결 반영·손절 −1% 지정가 매도($178.20)·로그 달러 / 해외 주문 body·잔고(거래소별 합침, BRK/B→BRK-B)·체결(취소 줄 합침·거부)·호가 단위 /
  실거래 서버 거부 · `test_signals.py` +4 — AI 필터는 공시 뒤 폭락으로 바꿔도 같은 판단·일봉 60개 전엔 안 함 / 개인만 순매수 검증 활성·반대면 비활성·신호 당일 종가 안 씀(쓴 날짜 추적) /
  후보: 국내 가치주·쌍끌이·감점(검증 때만), 미국 대가(검증 때만) / 감점·이유가 판단 사유에), 화면 테스트 **82개** (+1 KIS 국내/미국 탭: market=US 로 물음·꺼짐 안내·달러·주소 기억,
  투자 대가 'AI 필터 검증' 칸, 수급 동향 '개미만 사는 종목' 칸), `bash scripts/check.sh` 통과. 이 과정에서 고친 것: 장중 판단 요청 테스트가 market 이 붙은 주소도 받게
  **실서버 확인**: 실제 `app.main` + 가짜 KIS 해외주식 서버(토큰·해외 현재가·주문·잔고·매수가능금액·체결) + 시계만 뉴욕 화요일 10:30 → 미국 탭 꺼짐 → 2단계로 켜기 →
  미국 제안 승인 → 지수 확인 후 **VTTT1002U · NASD · 지정가 $200.60 × 7주** → 체결 반영(앱 기록 = 잔고, 손절 $186) → 가짜 가격 $180 → 15초 안에 승인 없이 **VTTT1001U $178.20 지정가 매도** → 체결·보유 0,
  국내 탭·국내 로그엔 미국 주문 없음, 빌드 화면을 붙여 /kis?market=US 열기(달러·뉴욕 시각, 콘솔 오류 0).
  이 과정에서 고친 것: 미국 감시 가격을 화면용 공유 캐시(모의 키·장 밖이면 1~10분)에서 받아 손절이 늦던 것 → KIS 해외 현재가 15초마다 직접
  **실서버 미검증**: 실제 KIS 해외주식 모의투자 (TR·필드·체결 조회 날짜 기준·모의투자 해외 거래 신청 필요 여부)
### 2026-11-26 — 대가 최신 매매(Form 4·13D/13G·ARK 매일) · 한국은행 금통위 캘린더+뉴스 · AI→KIS 반영 규칙 · 백엔드 점검 (975a9c2)
- 사용자 요청: ① AI 추천에 들어가는 기능이면 KIS 모의투자에도 알아서 넣기 ② 투자 대가는 13F 만? 더 최신은 ③ 경제 캘린더에 오늘 한국은행 금통위 같은 우리나라 일정·뉴스
  ④ 모의투자에 수급·가치주 등이 다 들어가나 ⑤ 백엔드 전체 점검·버그 찾기
- **규칙** (CLAUDE.md 'AI 기능 반영 규칙'): AI 판단에 들어가는 신호를 만들면 AI 모의투자·KIS(같은 `analyze_live`)에도 넣을지 따져서 넣음 — 후보·이유는 바로, 점수는 과거 검증 통과 때만.
  이번에 적용: 미국 가치주 조건 상위 종목을 미국 판단 후보에 추가(국내는 이미 들어감), 한국은행 금리 결정일을 국내 이벤트(경고·새 매수 절반)에
- ④ 답: 국내 = 가치주 상위·쌍끌이 후보 + 퀀트 점수(가치·수익성·수급 요인은 검증된 만큼 비중) + 개인만 순매수 감점(검증 통과 때) + 금통위 이벤트, 미국 = 가치주 상위 후보 +
  대가(13F·최근 공시) 후보(검증 통과 때). 넣지 않은 것: 장기 보유 분석(기간이 다름), 미국 프리·애프터마켓 가격(표시 전용)
- **대가 최신 매매** (`guru_recent.py`): Form 4(2영업일 안) · 13D/13G(5%↑ 지분) · ARK 매일 보유 변화. 대가 상세에 '13F 이후 최근 매매' 표, 목록에 '13F 이후 공시 N건',
  대가들이 산 종목에 '최근 공시로 산' 정렬, AI 추천·종목 상세에 '대가 최근 매수' 배지. **실데이터**: 버핏 11/16 13G/A 델타항공 지분 7%대→9.8%, 아이칸 11/17 Form 4 CTRI 매도,
  나이그렌 CDW 새 5%, ARK 11/25 보유(TSLA 10%…) 등 33명 중 18명에 최근 공시. **최근 공시 따라 사기 검증: 76건 S&P500 대비 −0.1%p·이긴 비율 42% → 미달**(+AI 필터 3건뿐) → 후보엔 안 넣고 이유로만
- **한국은행 금통위** (`bok.py`, 한국은행 홈페이지): 경제 캘린더에 🇰🇷 일정·결과(오늘 11/26 **3.00%→3.25% ▲0.25%p 인상**, 결정문)·해설, 발표일 앞뒤 일정엔 **관련 뉴스**(한국어, 믿을 만한 언론사만)
- **백엔드 점검에서 고친 버그**:
  1. 탈퇴 뒤 다른 사람이 **같은 아이디로 가입하면 예전 토큰(12시간)으로 새 계정에 들어갈 수 있던 것** → 토큰에 계정 번호 + 가입 때 session_epoch (SQLite 가 지운 번호를 다시 써서 번호만으론 부족)
  2. 없는 아이디는 비밀번호 확인을 건너뛰어 **응답 시간으로 가입된 아이디를 알 수 있던 것** → 같은 시간 걸리게
  3. 뒤에서 도는 작업(알림 메일·테마/백테스트/매집/대가 다시 받기·모의투자 판단)을 참조 없이 시작 → 드물게 중간에 사라질 수 있던 것 → `core/bg.spawn`
  4. 재무(네이버)·전 종목 수급(KIS)이 실패하면 **30분마다 전 종목(약 1,800번)을 다시 부르던 것** → 실패한 종목·수급 전체 수집은 하루 한 번
  5. 대가 최근 공시 받다 SEC 가 한 건 시간 초과(504)면 **최근 매매 전체가 빠지던 것** → 그 공시만 다음에 다시 / Form 4 티커 'N/A'·'NONE' 거름
  6. 챗봇 '이벤트' 답에서 한국 일정도 '미국'으로 표시하던 것 / 안 쓰는 import 15개 정리
  점검 방법: ruff 정적 분석(정의 안 된 이름·안 쓰는 import·참조 없는 작업·변하는 기본값·반복문 안 함수 등) + 로그인·권한(관심·투자종목·모의투자 계좌가 남의 것이면 404 — 이상 없음)·
  KIS 주문·스케줄러·백그라운드 채우기 코드 읽기. 시간대: 세 실행 방법 모두 한국 시간(Dockerfile·cloud TZ=Asia/Seoul)이라 `datetime.now()` 는 문제 아님
- 검증: pytest 337 통과 (+ `test_bok.py` 5 — 일정·이력·결정문(인상·'현 수준(…)에서 유지') 파싱, 결정일 결과(발표 전·안 올라옴·메인 결정문·동결), 캘린더 이벤트·뉴스(믿을 만한 언론사·7일·먼 일정 제외·실패),
  국내만 경고·모의투자 이벤트, 페이지가 바뀌면 오류 / `test_guru_recent.py` 6 — Form 4 장내 매매만·자기 회사·보고자 아님, 13G 파싱·지분율 변화, 공시 목록, ARK 하루 변화(신규·전량·5% 미만 무시),
  결과에 붙이기·90일·신호, 티커 정리 / 계정 +2(같은 아이디 재가입 토큰·없는 아이디 시간) / 신호 +2(미국 가치주 후보·재시도 폭주 방지)),
  conftest 가 한국은행·Google 뉴스·Yahoo 스크리너 실제 접속을 막음(새 기능 테스트가 실제 인터넷을 부르던 것 발견), 화면 테스트 +1(캘린더 🇰🇷 금통위·뉴스·http 링크만)·대가 최근 매매 표·검증,
  `bash scripts/check.sh` 통과 (pytest 337 · 화면 83/83).
  **실서버 확인**: 실제 `app.main` + 실제 한국은행·Google 뉴스·SEC·ARK·Yahoo → 로그인 → `/api/market/calendar`(금통위 3.25% 인상 + 연합뉴스 2건), `/api/gurus/buffett`(최근 13G/A), `/api/gurus/wood`(ARK 11/25),
  `/api/gurus/stocks?sort=recent`, 빌드 화면에 붙여 캘린더·대가 상세 열기(콘솔 오류 0). AI 모의투자·KIS 판단 반영: 함(미국 가치주 후보·금통위 이벤트·최근 공시 후보는 검증 통과 때만)
  **실서버 미검증**: 사용자 PC·서버에서 한국은행·ARK 접속, 13D/13G 옛 글(2024 이전) 형식은 안 읽음(새 XML 만)

### 2026-11-27 — KIS·AI 모의투자: AI 매도 판단(익절 보류·이익 지키기·손절 보류·보유일 연장) + 물타기 (설정에서 켬, 기본 꺼짐) (commit `d71eaa2`)
- 사용자 요청: 익절 15%·손절 −7%·최대 보유일을 고정 숫자 대신 AI 가 판단 — 더 오를 것 같으면 안 팔고, 회복할 것 같으면 물타기, 이익 5%라도 떨어질 것 같으면 팔기
- `paper_engine`: `ai_exit` / `avg_down` 옵션 (clean_params 기본 False). 'AI 강세' = 매수 조건 그대로(점수 ≥ 매수 기준·확률 ≥ 55%) — 종가 판단 때 보유 종목마다 `ai_hold` 기록.
  `live_exit`(장중 현재가 → hard/stop/hold/ride/target) 를 KIS `check_exits`·실시간 계좌 `check_exits` 가 같이 씀, 과거 시뮬레이션 `intraday_exit` 도 같은 규칙.
  강제 손절선 = 첫 매입가 −min(손절%×2, 손절%+10)% (기본 −14%) — AI 가 버티자고 해도 자동 매도. 익절 보류 = 손절가를 '목표가 −손절%' 로 올리고 목표를 +익절/2% 위로.
  이익 +3%↑·확률 ≤ 45% → 매도. 최대 보유일은 AI 강세면 2배까지. 물타기 = 손절선 아래 + 강세 + 하락 추세 아님 → 처음 금액 × 0.5, 종목당 1번, 물탄 뒤엔 손절 보류 없음
- KIS: 손절 보류·익절 보류는 감사 로그(`stop_hold`·`ride`) + 휴대폰 알림, 물타기는 제안 `source='add'`(승인 필요, 장중 AI 제안은 안 함), 체결 때 평균가·손절·목표 다시 계산.
  화면: 설정 카드에 'AI 매도 판단'·'물타기' 체크(2단계 코드로 저장), 켜지면 자동 규칙에 안내, 보유 종목에 'AI 강세 — 보류 가능'·'물타기 N번'·강제 손절선(손절가에 마우스)
- AI 모의투자: 같은 옵션이 '개선 옵션' 체크로 보이고, 과거 시뮬레이션의 '기본 방식' 비교가 이것도 끈 결과 (결과에 손절 보류·익절 보류·물타기 건수)
- **실데이터 검증 (Yahoo 5년 일봉, AI 추천 후보 미국 35·국내 25종목, 같은 점수로 켬/끔, 미래 데이터 없음)** — 수익률 기존 → AI 매도 판단 (→ +물타기):
  미국 2023 4.2% → −1.6% · 2024 4.1% → **16.6%** · 2025 −31.1% → −37.2% (−36.6%) · 최근 1년(2025.12~) −20.1% → −22.7% · 2023.6~지금 −47.2% → −54.9% (−58.2%)
  국내 2023 2.0% → −0.4% · 2024 −2.8% → **−2.1%** · 2025 5.6% → 3.4% · 최근 1년 −3.3% → −9.1% · 2023.6~지금 8.8% → −4.5% (−8.3%)
  → **10개 기간 중 8개에서 더 나쁨 — 검증 미달이라 기본 꺼짐** (켜는 건 사용자 결정). 하나씩 뺀 비교: 손절 보류가 가장 크게 흔듦(미국 2024 +11%p 도움, 2025 −10%p 해침),
  다른 규칙은 ±1~5%p 로 일정하지 않음. **물타기는 거의 안 일어남**(1년 기간 0건 — 7% 빠진 뒤에도 '매수 조건'을 통과하는 경우가 드묾), 긴 기간에선 물타기가 더 나쁨
- ⚠ 검증 중 발견: 같은 조건에서 **기존 방식 자체가 지수보다 크게 못함**(미국 2023.6~지금 −47% vs S&P500 +70%, 국내 +9% vs 코스피 +85%). 미국은 매매가 잦아(3.5년 534번)
  수수료 0.25%×2 가 크게 깎음. 과거 시뮬레이션은 뉴스·학습 모델이 없어 실제 판단과 다르지만, 매수 기준·보유 기간을 다시 봐야 할 신호 → 알려진 이슈
- 검증: pytest 355 통과 (+ `test_ai_exit.py` 11 — 기본 꺼짐·강제 손절 %, 꺼지면 예전 규칙, 손절 보류 한 번·강제 손절, 익절 보류·올라간 손절가는 보류 안 함, 일봉 근사,
  이익 지키기·손절선 아래 판단, 보유일 연장·한도, 물타기 금액·하락 추세 안 함·평균가·1번만, 시뮬레이션 회계·**미래 데이터 미사용** / KIS +6 — 손절 보류 → 강제 손절 자동 매도·알림 1번,
  AI 약하면 그대로 자동 손절, 익절 보류(제안 없음·손절가 올림) → 올린 손절가 자동 매도, 꺼지면 예전 목표가 제안, 물타기 제안 → 승인 → 체결 → 평균가·강제 손절선 → 손절, 장중 제안은 물타기 안 함 /
  AI 모의투자 +2 — 설정 항목·비교, 실시간 계좌 손절 보류 → 강제 손절), 화면 85/85 (+2 — 설정 체크 → 저장 요청·물타기 잠김, 켜진 계좌 안내·표시), `bash scripts/check.sh` 통과.
  과거 시뮬레이션은 실제 Yahoo 데이터로 실제 엔진(`pe.prepare`·`pe.simulate`) 실행. AI 모의투자·KIS 판단 반영: 함(같은 `paper_engine` 규칙 — 옵션으로, 기본 꺼짐).
  **실서버 미검증**: 실제 KIS 모의투자 계좌에서 손절 보류·익절 보류·물타기 주문 (가짜 KIS 로만 확인)

### 2026-11-30 — 투자 대가 'SEC HTTP 403' (13F 하나도 못 받음) 대응 (commit `dc7ef08`)
- 사용자 보고: `실패: SEC 13F 를 하나도 못 받음 — 워런 버핏: SEC HTTP 403 (CIK0001067983.json) / 모니시 파브라이: SEC HTTP 403`.
  이 환경에선 같은 주소·같은 기본 User-Agent 가 200 → 사용자 PC·서버 쪽에서 SEC 가 막은 것 (SEC 는 '이름 이메일' 없는 User-Agent·초당 10회 초과·일부 IP 를 403 으로 막음)
- `gurus._sec_get`: 403·429 면 `SecBlocked` + **SEC 응답 본문으로 원인 구분** (`sec_block_reason`: Undeclared Automated Tool = User-Agent 거부 → `SEC_USER_AGENT` 넣으라고 /
  Request Rate Threshold = 잠시 IP 차단 → 1시간 뒤 자동 재시도 / 그 외 = IP 차단 가능성) + 지금 설정 점검 결과
- 막히면 **그 자리에서 멈춤** (예전엔 33명 × 요청을 계속 보내 차단이 길어짐). 최근 매매(Form 4·13D/13G)도 막히면 받아 둔 것만 저장하고 멈춤. 403 이 아닌 오류(500 등)는 예전처럼 대가마다 따로
- `ua_problem`: `SEC_USER_AGENT` 가 한글 포함·이메일 없음·예시 주소(`@example.com`·`내이메일`)면 문제 설명. 한글·이메일 없는 값은 헤더로 안 보내고 기본값 사용.
  `/api/gurus` status 에 `sec_user_agent {set, problem}` → 화면 '투자 대가'에 노란 안내 줄. 예전 결과가 있을 때도 다시 받기 실패를 빨간 줄로 표시 (전엔 결과가 없을 때만 보임)
- `.env.example` 예시를 `Hong GilDong hong@naver.com` 형식(영문 이름 + 본인 이메일)으로 — 예전 예시 `StockApp 내이메일@example.com` 은 한글이 들어 있었음
- 검증: pytest 360 통과 (+ `test_gurus_sec.py` 5 — 본문별 원인 문구·429, User-Agent 점검·잘못된 값은 기본값, `_sec_get` 403 → SecBlocked, **403 이면 첫 요청 1번에서 멈춤**
  (고치기 전 코드로 돌려 실패 확인), 500 은 33명 모두 시도), 화면 86/86 (+1 — 실패 줄·User-Agent 안내), `bash scripts/check.sh` 통과.
  실제 SEC 로 버크셔 13F 목록 받기 확인(200, 8분기). AI 모의투자·KIS 판단 반영: 안 함 (수집 오류 처리만 — 판단 규칙은 그대로).
  **실서버 미검증**: 사용자 PC·서버에서 실제 403 이 난 원인(User-Agent / IP) — pull 후 '투자 대가' 화면의 실패 문구로 확인

### 2026-11-30 — SEC_USER_AGENT 이메일만 적은 경우 (commit `04ba723`)
- 사용자가 `SEC_USER_AGENT=이메일` 만 넣음 → `_ua()` 가 띄어쓰기 없는 값(이메일만)이면 앞에 `StockApp/1.0 personal-research` 를 붙여 '이름 이메일' 형식으로
- ⚠ 이 환경에서 실제 SEC 비교: 기본값(`… contact@example.com`) = 200, `StockApp/1.0 personal-research <네이버 주소>` = **403 (Undeclared Automated Tool)** (같은 IP·같은 시각).
  SEC 가 User-Agent 내용으로 거르는 기준은 공개돼 있지 않아 원인 확정 못 함 → 사용자에게 먼저 값을 비워(기본값) 다시 받아 보라고 안내. 막힌 걸 피하려고 다른 값으로 자동 재시도는 안 함
- 검증: `test_gurus_sec.py` 5 통과(이메일만 → 앱 이름 붙임), `bash scripts/check.sh` 통과 (pytest 360·화면 86). AI 모의투자·KIS 판단 반영: 안 함(수집 설정만).
  **실서버 미검증**: 사용자 서버에서 어떤 값이 통하는지

### 2026-11-30 — KIS 모의투자 AI 자동 매매 (승인·2단계 없이) + KIS 키 사용 기록 (commit `d400d04`)
- 사용자 요청: "실투자 말고 모의투자는 2차 인증 없이 오로지 AI 만 이용해서 투자" → **사용자 결정 2026-11-30** (예전 2026-11-25 'AI 제안 → 내가 승인' 을 바꿈)
  - 한도 항목 `auto_trade` (기본 **1 = 켬**, 0 = 예전처럼 승인). 켜져 있으면 `propose`(장 마감 후 매수·매도·물타기)·`propose_intraday`(장중 매수 — 두 번 연속 통과는 그대로)·
    `check_exits` 목표가 매도가 처음부터 `approved`(decided_by 없음 = AI) → 기존 장중 조건(개장 5분·제안가 +허용%·지수·VI·급변 취소)과 안전장치(1회 한도·하루 횟수·하루 손실 → 정지)를 거쳐 주문.
    목표가 매도는 바로 submit. 켜기 전 남은 '승인 대기'는 tick 이 `auto_approve_left`(감사 로그 auto_approve). 긴급 정지 중엔 자동 승인·주문 안 함.
  - 알림: 장 마감 후 = 메일+푸시 'AI 자동 주문 N건', 장중 = 푸시 '장중 AI 자동 매수', 주문이 나가면 'AI 자동 매수/매도 주문 — 종목'. 감사 로그에 '— AI 자동 매매 (승인 없이)'
  - 설정 저장·다시 시작(미국 처음 켜기 포함)은 그대로 2단계 코드 (켜고 끄는 건 한 번, 주문마다는 없음). 실거래 서버 주문 불가(`kis_order._guard`)는 그대로
  - 화면: 상태 줄 '운영 중 — AI 자동 매매 (승인 없이 주문)' + 배지, 설명·규칙 문구, 설정 카드 맨 위 'AI 자동 매매' 체크 상자 (숫자 칸 아님)
- 사용자 질문: "오전에 계속 api 받았다고 하는데 보안 괜찮지?" → KIS 토큰 발급 알림으로 보고:
  - 웹소켓 접속키를 메모리에만 둬서 **서버를 다시 켤 때마다 새로 받았음** (오늘 SEC 수정으로 여러 번 재시작 → 발급 여러 번) → `backend/.kis_ws_key.json`(0600, 앱키·주소 해시 확인, 20시간)에 저장해 재사용
  - `kis_api.record_issue` → `backend/.kis_issue_log.json`(최근 50, 시각·종류·서버·이유, 값 없음) → /kis 'KIS 키 사용 기록' 카드: KIS 알림과 비교, 기록에 없는 발급이면 앱키 재발급 안내
  - `.gitignore`·`backend/.dockerignore`·`deploy/setup-server.sh`(chmod 600) 에 새 파일 추가. conftest 가 테스트 중엔 임시 폴더로
- 검증: pytest 367 통과 (+ `test_kis_trade.py` 5 — 기본값 켬·범위, 장 마감 후 자동 승인 → 다음 장중 코드 없이 매도·매수 + 푸시·감사 로그, 목표가 자동 매도 + 켜기 전 제안 자동 승인,
  정지 중 자동 승인 안 함 · 끄면 예전처럼, 장중 자동 매수(두 번 연속 그대로) → 지정가 / `test_kis_ws.py` +2 — 접속키 파일 저장·재시작 재사용·20시간 뒤 새로, 토큰 발급 기록(토큰·키·시크릿 안 적음·50개)).
  기존 승인 흐름 테스트는 kenv 가 자동 매매를 꺼서 그대로 검사. 화면 87/87 (+1 — 자동 매매 상태·규칙 문구·키 기록·체크 끄기 → auto_trade 0 저장), `bash scripts/check.sh` 통과.
  실제 `app.main`(종목마스터 다운로드만 건너뜀 — 이 환경에서 막힘) → 로그인 → `/api/kis/status` 에 `limits.auto_trade=1`·`limit_meta`·`key_log` 확인.
  AI 모의투자·KIS 판단 반영: 판단(점수·후보)은 안 바꿈 — 주문 승인 방식만 (AI 모의투자 실시간 계좌는 원래 자동).
  **실서버 미검증**: 실제 KIS 모의투자 계좌에서 자동 주문이 나가는지, 실제 토큰·접속키 발급이 기록에 남는지 (이 환경은 KIS 접속이 막혀 가짜 KIS 로만 확인)

### 2026-11-30 — 수급 동향: 시장 합계 → 내가 살 종목의 수급 + AI 추천 '관심' 버튼 줄바꿈 (commit `f192b85`)
- 사용자: "주식은 하나만 살 건데 왜 쌍끌이 종목들을 모두 모아서 동향을 보여주는지" → 수급 화면 맨 위를 **종목 1개의 날짜별 외국인·기관·개인 순매수**로
  - `flows.stock_daily`(수량 + 그날 종가 어림 금액, 종가 모르면 None · 쌍끌이 여부) · `flows.collect_one`(아직 안 쌓인 종목은 KIS 에서 바로, 전 종목 수집 중이어도) ·
    `GET /api/flows/stock/{종목}` (국내 아니면 404, KIS 실패 502 — 오류 처리 원칙)
  - 화면: 내 투자·관심 국내 종목 칩 + 검색 + 아래 목록 행을 누르면 그 종목(위로 스크롤, 행 강조) · 처음엔 저장한 종목 → 투자 → 관심 → 쌍끌이 1위 ·
    최근 5일 합계·쌍끌이 일수·신호 배지·'종목 상세' · 종가가 없으면 수량(주)으로 · 시장 전체 합계는 접힌 '참고' 로 내림 · 막대 폭 최대 64px
- AI 추천 카드 '관심' 버튼이 좁은 카드에서 '관/심' 세로로 쪼개지던 것 → 버튼·등락률 줄바꿈 금지, 오른쪽 묶음 안 줄어듦, 이름 줄은 감쌈
- 검증: pytest 368 통과 (+ `test_signals.py` 1 — 날짜별 수량·금액·쌍끌이·종가 없음·기간, 라우트: 쌓인 종목·안 쌓인 종목 KIS 바로 받기·KIS 실패 502·국내 아님 404),
  화면 90/90 (수급 테스트 바꿈 — 관심 첫 종목 수급·목록 클릭 → 그 종목(수량 표시)·시장 합계 접힘 / +3 — 관심 버튼 높이 1490·1100·390px, **고치기 전 코드로 돌려 3개 실패(39px) 확인**),
  `bash scripts/check.sh` 통과, 스크린샷 확인. 실제 `app.main`(종목마스터만 작은 목록) → `/api/flows/stock/005930` = KIS 막혀 502 + 원인 문구, `/AAPL` = 404.
  AI 모의투자·KIS 판단 반영: 안 함 (보여주는 방식만 — 수급 신호·점수는 그대로).
  **실서버 미검증**: 실제 KIS 로 종목 수급 바로 받기(수집 대상 밖 종목)

### 2026-12-01 — 퀀트 점수: 1년 수익률 · 가치·수익성·수급 과거 자료 · 검증 기간 약 1년 (commit `b31d124`)
- 사용자: "PER·PBR, ROE·이익률, 외국인·기관 수급이 안 들어가 있으면 계산하게 · 1년 수익률 볼 방법 · 검증 기간 늘리기"
  - 원래 상태: 세 요인은 계산은 됐지만 과거 자료가 짧아(분기 실적 5개·KIS 수급 30일) 검증 날짜가 모자라 비중 0('쌓는 중')
  - **일봉 약 3년** (`accumulation.QUANT_CANDLES` 750): `app/data/kr_daily.pkl` 에 저장 → 다음 날부터 최근 100개만 받아 붙임 (`merge_daily` — 겹치는 날 종가가 다르면 = 수정주가 바뀜 → 그 종목만 다시).
    처음 한 번 종목당 약 8번 호출(실서버 20~30분), 그 뒤엔 1~2번(예전 2~3번보다 적음). 1년 버전이 아닌 예전 결과면 서버 시작 때 한 번 다시 스캔
  - **1년 수익률**: `quant.factor_frame(long=True)` — RS 3·6·9·12개월(0.4/0.2/0.2/0.2, IBD), 52주 고저, 50/150/200일선. 상장 1년 미만은 퀀트 점수 없음.
    짧은 버전(6개월)은 AI 모의투자 과거 시뮬레이션·대가 AI 필터에 그대로 (그쪽은 일봉을 200개 안팎만 받음)
  - **가치·수익성**: 네이버 연간 실적(최근 3년)도 받음 → 분기 4개가 안 알려진 날은 그날 알려진 최근 연간 실적(결산월 +90일)으로 — 약 2년 전부터 값이 있음
  - **수급**: 새 `flow_history.py` — 네이버 종목별 투자자 매매동향으로 약 2년(520거래일), 처음 종목당 약 9번 요청·그 뒤 20일마다 1번, KIS 값이 있는 날은 KIS 우선
  - 검증: 과거 날짜를 5거래일마다 1개만 씀(메모리), 학습·검증 사이 20거래일 비움은 거래일 기준. 일봉 밖 요인 최소 검증 기간 40거래일
  - 화면: 검증 기간(거래일·개월)·1년 수익률 문구 · 검증했는데 안 맞은 요인은 '(과거에 안 맞음)' · 과거 자료 받는 중 표시
- **실제 네이버 자료로 확인** (시가총액 상위 250종목, 일봉은 KIS 가 막혀 이 확인에서만 네이버 차트 — 앱은 KIS): 검증 기간 2025-11-14~2026-11-03(236거래일, 약 11개월).
  요인 IC: 가치 +0.055 · 안정성 +0.026 · 수익성 +0.010 · 고점 근접 +0.003 · 수급 −0.008 · 모멘텀 −0.010 · 추세 −0.001 · 거래량 매집 −0.043
  → 비중 가치 59% · 안정성 28% · 수익성 11% · 고점 근접 3% · 나머지 0. 처음 보는 기간에서 점수 9~10 구간 시장 이긴 비율 51.9% vs 1~2 구간 48.3% (차이 +1.63%p, 약함).
  대형주 250개만이라 전 종목 결과와 다를 수 있음
- 메모리: 2,500종목×3년 가짜 자료로 퀀트 계산 순간 최대 약 157MB(예전과 비슷), 저장 파일 일봉 45MB·요인 47MB·과거 수급 17MB. `kr_closes` 는 최근 160일만
- 검증: pytest 381 통과 (+ `test_quant_history.py` 13 — 긴 요인 값·미래 데이터 미사용·1년 미만 제외, 표본 날짜, 3년 치 검증 기간·학습/검증 간격, 일봉 이어 붙이기·수정주가 바뀜·겹침 없음,
  새 봉만 받기 호출 수, 연간 실적 공시 기한·묵은 값·미래 미사용·분기 없을 때 대체, 연간 받기·예전 기록 다시 받기·연간 실패해도 분기 저장, 네이버 수급 읽기·페이지 넘기기·오늘 뺌·상장 초기 멈춤,
  과거 수급 저장·KIS 우선, 시작 때 예전 결과만 다시 스캔 / 바꿈: 스캔·API 1년 버전·두 번째 스캔은 새 봉만, 추가 요인 최소 날짜 40거래일, 과거 수급도 실패 종목 그날 다시 안 물음),
  화면 90/90 (퀀트 검증 기간 문구·과거에 안 맞음·받는 중), `bash scripts/check.sh` 통과, 새 테스트는 고치기 전 코드에서 실패.
  실제 `app.main` 에 위 실제 네이버 자료 결과를 넣고 로그인 → `/api/quant` (long·history_days 498·sources) · 퀀트 화면 검증 칸 스크린샷 확인 (콘솔 오류 없음).
  AI 모의투자·KIS 판단 반영: 함 (퀀트 종합 백분위가 AI 점수 35% — 요인 비중은 과거 IC 로만 정해지고 처음 보는 기간에서 검증. 시뮬레이션은 예전 6개월 버전 그대로)
  **실서버 미검증**: 실제 KIS 일봉 3년 받기·이어 붙이기(수정주가 바뀐 종목), 전 종목 네이버 과거 수급(약 2,000종목 × 9번 — 1시간 안팎)

### 2026-12-01 — 문서: CLAUDE.md 'AI 판단 한눈에' (다른 Claude Code 세션에 AI 판단 작업을 넘기려고)
- 사용자: "VS Code 의 Claude Code 에서 AI 판단을 맡길 거라 지금까지 작업을 md 에 반영"
- CLAUDE.md 에 새 절: 판단 흐름(후보 → AI 점수 45/35/20 → 매수·매도 기본값 → KIS 자동 매매·장중 안전장치), 퀀트 1년 버전과 실제 네이버 자료 확인 결과(요인별 IC·비중·검증 구간),
  쌍끌이 확인 결과, 판단을 보는 화면·API, 바꿀 때 지킬 것(실거래 금지·미래 데이터 금지·검증 통과해야 점수·`analyze_live` 한 곳·테스트·기록), 다음 후보
- 검증: 문서만 — 적은 값(WEIGHTS 0.45/0.35/0.2, buy_score 60·MIN_PROB 55·sell_score 45(미만이면 매도)·손절 7·목표 15·보유 20, LIMITS 200만·50만·10번·3%·3%·2%·auto_trade 1,
  LIMITS_US 1,500·400, ai_exit·avg_down 기본 꺼짐, `_guard`), 파일·함수 이름, API 경로(/kis/status·/kis/orders·/kis/log·/quant·/signals/status·/flows/overview·/paper/accounts/{id}·/predictions/review)를 코드와 대조.
  AI 모의투자·KIS 판단 반영: 안 함 (문서만)

### 2026-12-01 — AI 판단 점검: 상승확률에 수급·PER/PBR/ROE · 변형은 검증 성적 순 · 학습형 비중을 오늘 쓰는 신호로 채점 (commit `719ac6d`)
- 사용자: "퀀트처럼 AI 판단에도 PER·PBR·ROE·이익률·외국인/기관 수급이 반영되는지 확인하고, 도움이 되면 넣고, 로직이 제대로인지·최종 반영 비율을 알려 줘. AI 모의투자·KIS 에도"
- **점검 결과 (고치기 전)**: AI 점수 = 상승확률 45 + 퀀트 35 + 매집 20 (학습형 비중이면 IC 로 조정·고정과 반반).
  PER·PBR·ROE·이익률·수급은 **퀀트 35% 안에서만**(IC 양수일 때) 들어가고, 상승확률(학습 모델·규칙)엔 PER·PBR·ROE 없음.
  수급 변형(KRF·KRF_base)은 KIS 30일치뿐이라 학습 838건·**검증 0건 → 한 번도 안 쓰임**, 게다가 그날 수급(저녁 확정)을 써서 장 마감 15분 뒤 판단 땐 늘 빠짐.
  학습형 비중은 과거를 '규칙 점수 확률(실제 적중 48%)·후보끼리 가격 요인만의 퀀트'로 채점하고 오늘은 '학습 모델 확률·전 종목 1년 퀀트(가치·수익성 포함)'를 써서 **다른 신호로 비중을 정하고 있었음**.
  미국 상승확률은 학습 모델이 검증 미달(방향 50.2%)이라 규칙 점수(판정 49.1%) — 동전 수준
- **상승확률 학습 모델** (`ml_model`): 수급 특징값을 **전날까지**로(장중·장 마감 직후에도 쓸 수 있게, 과거 학습도 같은 기준) + `flows.model_series` = KIS 우선 + 네이버 과거 수급 약 2년.
  새 변형 `KRFV`·`KRFV_base` = 수급 + 가치·수익성(E/P·B/P·ROE, `fund_frame` — 그날 알려진 실적만). 변형 고르기 `best()` = 검증 통과 + 특징값이 다 있는 것 중 **검증 판정 적중률 1위**
  (실시간·백테스트 기록 같은 규칙, 예전엔 '수급 포함 우선' 고정 순서). 분석 결과 메모 키에 수급·재무 버전
- **AI 점수 학습형 비중** (`paper_engine.align_past`, `papertrade._adaptive`): 과거 채점을 오늘 신호로 — 확률 = 백테스트의 walk-forward AI 확률(`_past_probs`),
  퀀트(국내) = 전 종목 퀀트 과거 기록(`quant.history` → `app/data/quant_hist.pkl`, 날짜마다 그날까지 결과로 정한 비중). 기록이 모자라면 예전 방식. 판단 기록 메모에 '과거 채점: …'.
  국내 오늘 점수도 전 종목 퀀트 점수가 없는 종목은 퀀트 중립(`_full_quant_only`, 후보끼리 가격 요인 점수를 안 섞음)
- 화면: 예측 검증 '예측 방식별 적중률'에 새 변형 2줄·고르는 규칙 안내. 화면 테스트가 Windows 에서도 돌게 (`spawn("npx")` → node 로 vite 직접)
- 검증: pytest `test_ai_signals.py` 14개 (KIS 우선 수급 병합 · **그날 수급을 바꿔도 그날 행 같음** · 실적은 공시 기한 뒤부터(5/14 vs 5/15) · 변형 목록 · best() 성적 순·미통과 제외·동점 · live_predict 가
  실적/수급 유무에 따라 KRFV_base → KRF_base → KR_base · **퀀트 과거 기록은 뒤 가격을 바꿔도 앞 날짜 같음** · 결과 JSON 엔 안 실음·파일 다시 안 읽음 · align_past 백테스트 확률·가까운 퀀트 기록·10일 넘으면 중립·
  기록 부족이면 예전 방식 · 과거 AI 확률이 맞던 신호면 확률 비중이 커짐 · 메모 문구 · 퀀트 중립 · 백테스트 기록 읽기(시장·기간·종목, 400개씩)), 고치기 전 ml_model 로 돌리면 5개 실패.
  전체 pytest 395개 통과(PYTHONUTF8=1 — Windows 기본 cp949 에서 기존 테스트 1개가 파일 인코딩으로 실패), 프론트 빌드, 화면 테스트 91/91 (+1 예측 검증 새 변형)
  **실제 자료 확인** (KIS 는 사용자 서버와 호출 한도가 겹쳐 안 씀 — 일봉 = 네이버 차트(이 확인에서만), 수급 = 네이버 과거(2024-09~), 재무 = 네이버 분기·연간, 지수 = Yahoo,
  거래대금 상위 198종목, 백테스트와 같은 `_model_stage` walk-forward 최근 1년, 앱 데이터 파일은 임시 폴더로): 판정 적중률(55/45%) — 결합 기준
  KR(장 시작 전) **58.2%** · KRF 58.1% · KRFV 58.1% / KR_base **54.2%** · KRF_base 52.4% · KRFV_base 52.1% (규칙 점수 48.6~48.7%). 모델 단독도 같음(59.7 vs 59.5·59.5, 55.2 vs 54.4·54.1).
  → **수급·PER/PBR/ROE 는 '다음 날 오르내림'엔 거의 도움이 안 됨** (계수 0.001~0.026 — 가격·간밤 미국장 계수 0.1~0.3 의 1/10 이하). 모든 변형이 검증은 통과해서,
  예전 고정 순서(수급 포함 우선)였다면 덜 맞는 KRF·KRFV 를 썼을 것 → `best()` 가 KR·KR_base 를 고름. 수급·가치는 20거래일 단위 퀀트(가치 IC +0.12·수급 +0.10 등)에서 효과가 있어 그쪽 비중으로 반영
  이 과정에서 고친 것: 퀀트 과거 기록이 테스트 중 실제 app/data 에 저장되던 것 → conftest 가 임시 폴더로, `quant_hist.pkl` gitignore
  AI 모의투자·KIS 판단 반영: 함 (판단 함수 `analyze_live` 한 곳 — 상승확률(학습 모델 변형)·학습형 비중·퀀트 중립이 실시간 계좌·KIS 국내·미국에 같이. 과거 시뮬레이션은 그대로(그쪽은 과거·현재 모두 같은 신호라 원래 일관됨))
  **실서버 미검증**: 실제 서버의 다음 백테스트(하루 1회, 시작 20초 뒤)에서 새 변형 학습·채택 여부(`/api/predictions/review` 의 model), 퀀트 다시 계산 뒤 `quant_hist.pkl` 생성, /kis·/paper 판단 기록의 '과거 채점: AI 확률(백테스트)·전 종목 퀀트'

### 2026-12-01 — 문서: CLAUDE.md 줄이기 (요청마다 읽혀서 — 약 78,000자 → 약 13,000자) (commit `53fba70`)
- 사용자: "/usage 가 CLAUDE.md 가 요청마다 11k 토큰이라고 함 — 대부분 작업에 필요한 규칙만 남기고 나머지는 다른 파일로"
- 옮김(내용 그대로): 백엔드 모듈·`main.py` 시작 순서·데이터 흐름·프론트엔드 → `docs/architecture.md`, 환경변수 표 → `docs/env.md`,
  인증·보안·관리자·KIS 주문 결정 → `docs/auth.md`, 'AI 판단 한눈에' → `docs/ai-decision.md`. CLAUDE.md 에 '자세한 내용은 어디에' 표,
  흩어져 있던 코드 규칙(오류 처리·지표값·종목코드·/api·속도·색·버튼 실패 알림)을 한 절로, 인증은 꼭 지킬 4줄, AI 판단 '지킬 것'은 반영 규칙 아래로. README 문서 목록에 새 파일
- 검증: 문서만 — 예전 CLAUDE.md 의 내용 있는 줄 463개가 모두 새 CLAUDE.md·docs 4개에 그대로 있는지 스크립트로 대조(바뀐 건 새 파일 제목 4개뿐),
  적은 경로(`docs/*.md`·`backend/.env.example`·`kis_order._guard`·`_step_up`·`get_admin`·`analyze_live`) 존재 확인. AI 모의투자·KIS 판단 반영: 안 함 (문서만)

### 2026-12-01 — 점검: 메뉴별 신호가 AI 모의투자·KIS 판단에 들어가는지 + 실제 자료로 쓸모 확인 (commit `832669e`)
- 사용자: "AI 추천·퀀트·매집·가치주 등을 다 활용해 판단하나? 적중률 좋은데 안 쓰면 문제, 쓸모없는데 쓰면 빼고, 기능 점검·테스트 후 결과"
- 결론: **판단 코드는 바꾸지 않음** — 아래 변형 5개가 실제 자료 과거 시뮬레이션에서 지금 방식보다 평균으로 나은 것이 없어서 (점수 변경은 검증 통과 때만 규칙).
  메뉴별 쓰임·확인 숫자는 `docs/ai-decision.md` '신호별 쓸모 확인 (2026-12-01)'.
- 기능 점검 테스트 추가 `backend/tests/test_decision_inputs.py` 3개: 국내 판단 행에 기본·퀀트 상위·매집 상위·가치주·쌍끌이 후보가 모두 들어가고
  확률(AI 추천)·전 종목 퀀트 백분위(없는 종목 중립)·매집 점수/제외·이유(tags)·개인만 순매수 감점이 그대로 반영되는지 · 미국 대가 종목은 검증 통과 때만 후보, 점수엔 안 더함 ·
  가치주/쌍끌이 후보 계산이 실패해도 판단은 됨
- 실제 자료 확인 (로컬 `kr_daily.pkl` 국내 1,385종목 약 3년 · `prediction_backtest` walk-forward 1년 · 지수 Yahoo ^KS11):
  - 매집(AI 점수 성분 A) 10거래일 뒤 시장 대비 순위 상관 IC +0.042 (t 11, 620일, 4구간 모두 양수) · 50일선 위만 +0.064 → 판단 성분으로는 쓸모 있음.
    단 같은 변동성 묶음 안에선 IC ≈ 0 — 효과는 '저변동성'(퀀트 안정성 요인 IC +0.12)과 겹침. 매집 메뉴 자체 검증('20일 안 +20%')은 점수 높을수록 적중률이 낮음(lift 0.52→0.34)
  - 상승확률: 규칙 점수(시뮬레이션·미국 실시간) 250종목 1·10·20일 IC +0.001/−0.004/−0.010 (t<1), 55%↑ 종목 시장 이긴 비율 49.3% vs 55% 미만 49.8%.
    학습 모델(국내) 백테스트 29종목: 다음 날 IC +0.035(t 2.2) · 10일 −0.010 → **'다음 날'만 약하게 맞고 보유 기간(10~20일) 순위엔 정보 없음**
  - 퀀트: 처음 보는 기간 80~100점 시장 이긴 비율 78.4% vs 0~20점 35.8% (저장된 검증) — 가장 강한 신호. 수급 요인은 검증 날짜 10일(<15)이라 아직 비중 0 (자동으로 들어감)
  - 과거 시뮬레이션 (`pe.simulate` 그대로, 국내 기본 후보 25종목·무작위 유동 120종목 × 2025-12~2026-11·2024-12~2025-11, 지금 방식 대비 초과수익 평균):
    학습형 엄격(IC≤0 → 0) −2.5%p · 상승확률 빼기 −4.5%p · 55%/40% 조건만 끄기 −2.2%p · 매집 빼기 −2.0%p · 학습형 끔 −0.8%p — 네 칸에서 부호가 오락가락(±20%p), 일관되게 나은 변형 없음
  - 모든 변형이 두 기간 모두 코스피(+33%·+60%)에 크게 못 미침 (지금 방식 −5.5%·+23.2% 등) — 신호 선택보다 매매 규칙(시장 상태 비중·손절·보유일) 쪽 문제로 보임 → 알려진 이슈
- 검증: 새 테스트 3개 통과, 전체 점검 `bash scripts/check.sh` 통과 (pytest 398개 · 프론트 빌드 · 화면 테스트). 확인 스크립트는 앱에 넣지 않음(자료 확인 전용).
  AI 모의투자·KIS 판단 반영: 안 함 (점검 결과 바꿀 근거가 검증되지 않음 — 테스트만 추가)

### 2026-12-01 — 매매 규칙 실제 자료 점검 + 미국 상승확률 학습 모델 USC(시장 상황) 채택 (commit `a8cdcce`)
- 사용자: "매매 규칙도 실제 자료로 점검해줘 + 미국 학습 모델도 채택하면 효율이 좋을 것 같으면 채택해서 만들어줘"
- **미국 USC 추가** (`ml_model.US_CTX`·`us_context`·`US_VARIANTS`, `backtest.US_TRAIN_EXTRA` 77종목, `refresh_ctx` 가 ^VIX·^TNX·^RUT 도 6개월치):
  - 후보 비교 (Yahoo 일봉, 최근 1년 walk-forward): 35종목만으론 어떤 특징을 넣어도 방향 50.0~50.5%(미달). 112종목 + 시장 상황 50.7%(기준 50.5%) 통과, 종목간 상대값은 판정 48.8%로 미달.
    전년(2024-12~2025-11) 52.2%, 최근 두 반기 50.7%·50.8% 도 통과. 시장 대비 방향 ≈ 50%·10일 IC 음수 → 종목 고르기가 아니라 시장 방향 쪽 신호.
  - 실제 백테스트 파이프라인(`_rule_preds` → `_model_stage`, 112종목): USC **채택** — 판정 51.4% > 규칙 50.0%, 방향 50.7% (28,112건). 결합은 판정 2건이라 안 씀 → 모델 단독. 기존 US 는 50.2% 미채택 그대로.
  - **미국 AI 모의투자 시뮬레이션**(pe.simulate, 확률만 walk-forward 모델로, 반기 4구간 × 35·112종목): 규칙 점수 대비 8칸 모두 나음, 평균 +10.7%p
    (예: 2025-06~11 35종목 −17.5% → −3.7%, 2026-06~11 112종목 −23.6% → −7.7%). 기본 특징만인 모델은 섞임.
  - 실시간: 다음 백테스트(하루 1회) 때 USC 가 학습·판정되고 통과하면 `live_predict` 가 자동으로 씀. 시장 상황 지수를 못 받으면 USC 만 빠지고 US·규칙 점수로.
  - 예측 검증 화면 변형 목록에 '미국 + 시장 상황' 줄 추가.
- **매매 규칙 점검** (국내 실제 일봉, 반기 4구간 2024-12~2026-11 × 기본 25·무작위 120종목 = 8칸, 점수 계산은 그날까지 데이터만):
  - 규칙 하나씩 바꾼 21개 변형 — 지금 기본값보다 평균으로 확실히 나은 것 없음 (최고 'AI 매도 판단 켬' +0.2%p·3/8칸, 손절 5% −4.0%p, 10종목 −4.4%p, 시장 상태 비중 끔 −1.9%p). → 기본값 유지.
  - 2년 누적: 지금 규칙 +21.1% / +16.3% vs 같은 종목 똑같이 들고 있기 +100% / +88% · 코스피 +105% (하락 반기 2026-06~11 은 지수 −40.6% 때 −16%로 방어). 평균 주식 비중 32~80%.
  - 구조 변경 '상위 10종목 20거래일 교체(손절·목표·확률 조건 없음, 시장 상태 비중 제한 유지)': 2년 +70.8% / +79.8%, MDD −24% / −10%, 8칸 중 6칸 나음 → **기본값으로 바꾸지 않음**(사용자 결정 필요 — 알려진 이슈).
- 검증: 새 테스트 `backend/tests/test_us_model.py` 7개(시장 상황 열·범위·지수 없으면 None · 뒤 데이터 바꿔도 그날까지 값 같음(미래 데이터 미사용) · 날짜별 특징 연결 ·
  실시간 USC 선택/시장 상황 없으면 US·미채택이면 안 씀 · refresh_ctx 시장 상황 실패해도 지수는 유지 · 백테스트 US·USC 둘 다 학습/시장 상황 없으면 USC 안 저장 · 학습 종목 목록) +
  화면 테스트 1개(예측 검증 USC 줄). 전체 점검 `bash scripts/check.sh` 통과 (pytest 405개 · 프론트 빌드 · 화면 테스트 92/92).
  실제 Yahoo 자료로 `refresh_ctx` → `live_predict` 실행: AAPL·NVDA·JPM 모두 USC·모델 단독 선택, 이유에 실제 VIX 표시 확인.
  확인 스크립트(규칙·모델·시뮬레이션)는 앱에 넣지 않음. 실제 KIS 주문·서버의 하루 1회 백테스트로 USC 가 채택되는지는 **실서버 미검증**.
  AI 모의투자·KIS 판단 반영: 함 (미국 — 상승확률이 `analyze_live` 의 prob 으로 들어감, 시뮬레이션 8칸 모두 개선) · 매매 규칙은 안 함 (단일 변경 중 나은 것 없음, 구조 변경은 사용자 결정)

### 2026-12-02 — 운용 방식: 미국 = SPY 보유 · 국내 = 반반(KODEX 200 50% + AI 10종목 20일 교체) (commit `d7a1e55`)
- 사용자: "지수보다 안 좋으면 지수를 사면 됨 — ETF 계속 들고 있어도 상관없고 AI 가 최대 이익을 추구하게", "100년처럼 불러올 수 있는 데이터를 다 불러와서
  국장·미장 각각 최고 수익 방식을 골라 물어봐 줘" → 결과를 보고 **미국 SPY 그냥 보유 · 국내 반반** 선택 (국장·미장 같이 테스트하고 묻기 — 사용자 규칙)
- 자료·결과 (Yahoo 일봉, 1년 구간씩, 판단은 그날까지 데이터만 — 숫자는 `docs/ai-decision.md` '운용 방식'):
  - 지수 최대 기간: S&P500 1929~2026 · 나스닥 1972~ · 코스피 1998~ — 그냥 보유 연 6.0%/10.3%/9.6% vs 지금 AI 의 시장 상태 비중 조절 4.7%/8.5%/7.6%,
    200일선·10개월선·12개월 모멘텀 타이밍도 그냥 보유와 비슷하거나 낮음 (낙폭만 줄임). 배당·현금 이자 없음
  - 개별 종목 10년(2016-12~2026-11: 국내 24·120종목, 미국 29·95종목)·20년(2006-12~: 국내 18종목, 미국 21·81종목 — 국내 74종목 20년은 계산 중 중단):
    미국은 SPY 보유가 모든 AI 방식보다 연 2~5%p 높음. 국내는 ETF 와 AI 교체가 비슷(10년 ETF 14.0% vs 12%, 20년 7.6% vs 8.3%), 최악의 해는 AI 교체가 작음.
    AI 예전 방식은 모든 칸에서 연 −3~+6% 로 가장 나쁨. 지금 살아 있는 종목만 써서 AI 쪽이 실제보다 좋게 나옴(생존 편향)
  - 10·20년 시뮬레이션용 퀀트 비중 계산 속도 개선은 확인 스크립트에서만 (원본과 결과 같음 확인, 앱 코드 안 바꿈)
- 구현 (`paper_engine`): `STRATEGIES`(ai·etf·half) · `DEFAULT_STRATEGY`(KR half · US etf — 저장값 없는 기존 계좌·KIS 도 바로 적용) · `effective_params`
  (반반이면 AI 쪽 `ROTATION`: 10종목·20거래일·손절 25%·목표/추격/추세 필터/확률 조건 없음) · `CORE_ETF`(069500 · SPY) ·
  decide(ETF 목표 비중까지 현금으로 채움, 반반은 40% 아래일 때만 · ETF 방식은 다른 종목 정리 · ETF 는 점수·보유일로 안 팖) · live_exit/intraday_exit(sym — ETF 는 손절·목표 없음) ·
  simulate 같은 규칙. `papertrade`·`kis_trade` 는 저장된 params 를 `effective_params` 로 읽음, analyze_live·과거 시뮬레이션 후보에 ETF 추가.
  화면: KIS 상태·AI 모의투자 계좌에 '운용 방식' 줄, KIS 설정·계좌 만들기에 방식 고르기 (`components/StrategyLine.tsx`)
- 검증: 새 테스트 `backend/tests/test_strategy.py` 11개(기본값·설정 검사 · ETF 방식 전부 SPY·다른 종목 정리 · ETF 는 점수·보유일·손절로 안 팖 · 반반 50%+10종목·확률 조건 없음·하락장 AI 쪽만 30% ·
  밴드 안이면 안 채움·20일째 매도 · 예전 방식 그대로 · 시뮬레이션 ETF = 그냥 보유와 같음 · 반반 시뮬레이션 ETF 폭락에도 계속 보유 · analyze_live 에 ETF 추가 · KIS 자동 손절이 ETF 는 안 팖·AI 쪽 25% ·
  KIS 제안이 ETF 500만 원·AI 50만 원). 기존 테스트는 conftest 에서 기본 'ai' 로 고정. 화면 테스트 2개 추가(KIS 운용 방식 줄·고르기 저장 / AI 모의투자 계좌 SPY 줄·계좌 만들기 고르기).
  실제 일봉으로 구현 코드(pe.simulate) 확인 2024-12~2026-11: 국내 AI 예전 +34% · 반반 +90% · ETF +123%(그냥 보유 반기 수익과 거의 같음) / 미국 AI −38% · 반반 +4% · ETF +22%(그냥 보유 +25%).
  전체 점검 `bash scripts/check.sh` 통과 (pytest 416개 · 프론트 빌드 · 화면 테스트 94/94). 실제 KIS 모의투자 계좌에서 ETF 를 한도씩 나눠 사는지·미국 보유 종목 정리 주문이 나가는지는 **실서버 미검증**.
  AI 모의투자·KIS 판단 반영: 함 (판단 함수 decide 와 장중 손절이 같은 운용 방식 — AI 모의투자·KIS 국내·미국·과거 시뮬레이션 모두)

### 2026-12-02 — 백엔드 자동 재시작을 app 폴더 변경에만 (`--reload-dir app`) (commit `916ec00`)
- 사용자: "app 폴더만 재시작 되게 바꿔줘" — 위 DB 손상 원인(코드·테스트를 고치는 동안 연달아 재시작되다 백테스트 저장 중 끊김) 줄이기
- `docker-compose.yml`(Docker) · `start.bat`(직접 설치, CRLF 유지) · `docs/setup-local.md`·`CLAUDE.md` 수동 실행 명령에 `--reload-dir app`. 클라우드(docker-compose.cloud.yml)는 원래 --reload 없음
- 검증: 이 PC Docker 백엔드를 다시 만들어 실행 명령에 `--reload-dir app` 확인 · `backend/tests/test_strategy.py` 를 건드려도 재시작 로그 없음 · /api/health 정상 ·
  전체 점검 `bash scripts/check.sh` 통과 (pytest 416개 · 프론트 빌드 · 화면 테스트 94/94). AI 모의투자·KIS 판단 반영: 안 함 (실행 설정만)

### 2026-12-02 — KIS '잔고와 앱 기록이 다름'으로 미국 매수가 막히던 버그 + AI 비중 조절·지수 타이밍 시뮬레이션 (commit `31db3d4`)
- 사용자 화면: "테슬라 앱 0주 / KIS 3주 — 다를 땐 매수 주문을 보내지 않습니다" 가 자꾸 떠서 자는 동안 미국 매매가 안 됨
- 원인: KIS 가 주문 응답엔 주문번호 '0000035736', 미국 체결 내역엔 '35736'(앞 0 없음)으로 줌 → 앱이 체결을 못 찾아 '결과 모름' → 앱 기록 0주 vs KIS 3주 → 이후 매수 전부 막힘
  (12-01 애플 4주도 같은 이유). KIS 모의투자 미국 체결 조회를 실제로 불러 확인.
- 고침 (`kis_trade`): `odno_key`(앞 0 무시)로 체결 맞춤 · '결과 모름' 주문(최근 3일, 주문번호 있음)을 체결 내역에서 다시 찾아 반영(10분마다, 매수 직전엔 바로) ·
  기록에 더하는 건 KIS 잔고와 앱 기록 차이가 그 체결로 설명될 때만 ('기준 다시 맞추기'로 이미 들어간 체결을 또 더하지 않게 — `baseline_at` + 잔고 확인)
- 실제 앱에서: 테슬라 3주·애플 4주를 체결 내역에서 찾음 → 애플은 이전에 기준 맞추기로 이미 기록돼 있어 처음 버전이 두 번 더함(앱 8/KIS 4) → 잔고 확인을 넣어 고치고,
  미국 '기준 다시 맞추기'(주문 안 나감) 1번으로 앱 기록을 KIS 잔고에 맞춤 → 국내·미국 모두 잔고 다름 없음
- 시뮬레이션 (국장·미장 같이):
  - A. AI 비중을 작년 성적으로 조절 (작년 AI 쪽이 ETF 를 이기면 75%/100% · 지면 25%/0% · 최근 2년 합): 국내는 칸마다 고정 반반보다 나았다 못했다 (20년 74종목 7.5→9.4% / 10년 120종목 13.3→9.3%),
    미국은 어느 규칙도 ETF 100%(10년 14.6% · 20년 11.0%)를 못 이김 → 바꾸지 않음
  - B. AI 가 지수만 보고 사고팔기 (지수 다음 날 상승확률 로지스틱, 그날까지 자료로만 누적 학습·20일마다): 미국 S&P500 1995~2026 그냥 보유 연 9.1% vs AI −2.3~+7.6%
    (시장 상황 특징을 넣어도 3.1~7.6%), 국내 코스피 2001~2026 그냥 보유 9.5% vs AI 6.6~10.5% (50%↑ 만 보유가 +1.0%p 지만 낙폭 더 크고 다른 기준은 낮음) → 넣지 않음
- 검증: 새 테스트 `backend/tests/test_kis_fills.py` 7개(앞 0 비교 · 미국 체결 반영 후 다음 매수 안 막힘 · 결과 모름 주문을 나중에 찾아 잔고 맞춤 · 매수 직전 다시 찾음 ·
  기준 맞추기 뒤엔 안 더함 · 기능 전 기준 맞추기(기록 시각 없음)도 잔고로 확인해 안 더함 · 10분 주기) — 고치기 전 코드로 돌려 실패 확인(잔고 확인 없는 버전도 실패).
  가짜 KIS 주문번호를 실제처럼(주문 10자리·체결 앞 0 없음). 전체 점검 `bash scripts/check.sh` 통과 (pytest 423개 · 프론트 빌드 · 화면 테스트 94/94). AI 모의투자·KIS 판단 반영: 안 함 (주문 체결 기록 버그 수정 · A·B 는 검증 미달)
- 실수: 백엔드가 켜진 채 app 코드를 고쳐 자동 재시작으로 테스트 전 코드가 잠깐 돌았음(DB 이상 없음 확인). 두 번째 수정부터는 백엔드를 멈추고 고침

### 2026-12-02 — 장기 AI ('장기적으로 오를까'로 갈아엎기) — 국내 운용 방식 '장기 AI'·'반반(장기)' 추가 (기본값은 그대로) (commit `b5972ff`)
- 사용자 요청: "AI 방식을 갈아엎을 만한 부분 갈아엎어봐, 체크해서 볼 수 있게 — 내일 오를까 말고 장기적으로 오를까, 장기투자 종목 집중"
- 무엇을 엎었나: AI 종목 쪽의 판단 기준을 '다음 날 상승확률 45% + 퀀트 + 매집 점수 · 20거래일마다 교체 · 손절 25%' 에서
  **'장기 순위'(1년 모멘텀(최근 1개월 뺌)·1년 안정성(저변동성)·52주 고점 근접 백분위 평균) 상위 10종목 보유 · 20위 밖으로 밀릴 때만 교체 · 손절·목표가·보유일·시장 상태 비중 제한 없음** 으로
  (`longpick.py` 새 모듈 · `paper_engine` 운용 방식 `long`·`half_long` · `papertrade._live_universe` 국내 전 종목 순위). 고를 수 있게만 넣고 기본값(국내 반반·미국 SPY)은 그대로 — 바꿀지는 사용자 결정.
- 검증 1 — 장기 종목 고르기 8가지 (Yahoo 일봉 2007~2026, 2005년 전부터 거래된 종목 국내 196·미국 227, 매달 상위 10/20 · 2배 순위 밖이면 교체 · 비용 반영, 기준 = 같은 종목 동일 비중):
  - 국내: 모멘텀+안정성+고점 = 동일 비중 대비 연 −1.5~+3.0%p (전체·무작위 60% 표본 4개·매일/매주/매달 점검 16칸 중 14칸 +), 낙폭 −43% vs −53%. 모멘텀 단독·52주 고점 단독은 표본마다 오락가락.
  - 미국: 같은 조합 −5~−7%p (모든 표본), 모멘텀 단독 −3~+4%p (2007~2011 구간 −9~−14%p) → **미국은 통과한 방식 없음 → 장기 AI 는 국내만** (`longpick.MARKETS`).
  - 'AI 학습(6개월 뒤 시장보다 나을 확률, walk-forward 로지스틱)'·'IC 학습 비중': 두 시장 모두 동일 비중보다 못함 → 안 씀.
  - 지금 화면의 장기 점수들: '장기 추천' 탭 점수(변동성 20%↓ +40 · 6개월 상승 +30 …, `analysis.classify_investment_style`) = 국내 동일 비중과 비슷(+0.2~+0.8%p), 미국 −8~−10%p.
    장기 보유 분석 점수(5년 이익 확률·지수 이긴 비율, `longterm.py`) = 국내 −5~−14%p, 미국 −3~+1%p → 둘 다 '오를 종목'을 고르는 힘은 없음 (화면은 아직 그대로 — 알려진 이슈)
- 검증 2 — 앱 판단 엔진 그대로(`pe.simulate`, 1년씩 20칸 2006-12~2026-11, 국내 74종목+KODEX 200 · 미국 81종목+SPY, 지금 살아 있는 종목만이라 종목 쪽이 실제보다 좋게 나옴):
  | 연평균 (최근 10년 · 최악의 해 · ETF 이긴 해) | 국내 | 미국 |
  |---|---|---|
  | 지수 ETF 보유 | 8.7% (13.9% · 0/20) | **10.7%** (14.4%) |
  | 반반(지금: 20일 교체) | 7.8% (11.6% · −8.4% · 8/20) | — |
  | **반반(장기)** | **11.7%** (16.1% · −22.6% · 14/20) | 8.4% (11.0% · 6/20) |
  | 장기 AI 100% | 13.1% (15.9% · −43.6% · 13/20) | 6.6% (8.6%) |
  | AI 20일 교체 100% | 7.6% (9.8%) | — |
  국내는 반반(장기)이 지금 반반보다 연 +3.9%p · 지수 ETF 보다 +3.0%p. 미국은 장기 AI 가 SPY 보다 못함.
- 화면: 운용 방식 고르기(KIS·AI 모의투자 계좌)에 '장기 AI'·'반반(장기)' (모의투자 계좌 고르기엔 '(국내만)'), 운용 방식 줄에 장기 규칙 표시,
  장기 종목·지수 ETF 보유는 손절·목표 칸에 '없음'(손절·목표 없이 계속 보유). 매수 사유 = "장기 순위 n위/전체 — 1년 모멘텀·변동성·52주 고점 대비".
- 테스트 정리: `api_client` 테스트가 실시간 판단 후보(관심·투자종목)를 실제 DB 파일에서 읽던 문제 → 메모리 DB 로 (`conftest`) · 장기 순위 전 종목 표(kr_daily.pkl)도 테스트에선 안 읽음.
- 검증: 새 테스트 `backend/tests/test_longpick.py` 12개(요인 1년 미만·NaN/inf · 순위·거래대금 하한 · 미래 데이터 미사용(뒤 일봉을 바꿔도 그날 순위 같음) · 저장 일봉으로 전 종목 순위 ·
  국내만 고를 수 있음(미국 설정 거부) · 점수·확률·시장 상태와 상관없이 상위 순위 매수 · 20위 안이면 −50%·500일이어도 보유 · 반반(장기) ETF 50% ·
  과거 시뮬레이션에서 손절·목표 매도 없음 · 실시간 국내 전 종목 순위·다른 방식 후보는 그대로 · KIS 설정 미국 거부/국내 저장) · 화면 테스트 1개 추가.
  실제 서버(집 PC Docker, KIS 모의투자 시세) 읽기 전용 판단: 국내 전 종목 순위 766종목(기준일 2026-12-01, 계산 약 12초) · 후보 73 · 반반(장기)이면
  KODEX 200 500만 원 + 장기 순위 1~10위(롯데렌탈·KT&G·지어소프트…) 50만 원씩 주문이 만들어짐 (주문은 안 보냄 · 계좌 설정은 안 바꿈). 전체 점검 `bash scripts/check.sh` 통과 (pytest 435개 · 프론트 빌드 · 화면 테스트 95/95).
  위 검증 1·2 는 실제 Yahoo 일봉 + 실제 국내 일봉 파일. AI 모의투자·KIS 판단 반영: 함 — 같은 `analyze_live`·`decide` 에 운용 방식으로 (고를 때만 동작, 기본값 그대로)

### 2026-12-02 — 국내 기본 운용 방식 = 반반(장기) · '장기투자 추천' 탭을 1년 장기 순위로 (commit `a9992e6`)
- 사용자 결정 (장기 AI 결과를 보고): 국내 기본을 '반반(20일 교체)' → **'반반(장기)'** (KODEX 200 50% + 장기 AI 50%). 미국은 SPY 그대로.
  계좌에 운용 방식을 따로 저장하지 않은 계좌(KIS 국내 포함)는 다음 판단부터 바뀜 — 장기 순위 20위 밖 AI 종목은 팔고 상위 10종목을 1회 한도씩 삼.
- '장기투자 추천' 탭: 사용자가 "1년 말고 더 긴 기간" 을 요청 → 국장·미장 같이 시험 (2010~2026, 5년 자료 있는 종목, 매주 점검·상위 10/20 · 동일 비중 국내 16.5% · 미국 15.8%):
  | 순위 기간 | 국내 10 / 20종목 | 미국 10 / 20종목 |
  |---|---|---|
  | 1년 | **20.9% / 19.8%** | 5.0% / 8.3% |
  | 2년 | 13.2% / 14.8% | 5.5% / 8.3% |
  | 3년 | 16.3% / 13.4% | 7.6% / 10.6% |
  | 5년 | 13.8% / 16.3% | 8.2% / 11.2% |
  | 1+3+5년 | 16.6% / 13.8% | 6.3% / 10.1% |
  → 긴 기간은 국내에서 오히려 나쁨, 미국은 모두 동일 비중보다 못함 → 사용자 결정 '1년 순위'.
  화면: 국내 카드에 '장기 순위 n위 / 전체' 배지(1년 모멘텀·변동성·52주 고점 대비) · 기본 정렬 '장기 순위순' · 순위 상위 10종목을 목록에 더함 (`stocks._kr_long_list`) ·
  예전 '장기 점수'는 '과거 보유 통계'로 이름을 바꾸고 "오를 종목을 고르는 힘은 검증 안 됨" 설명 · 미국은 '과거 통계 점수순' 그대로.
- 검증: 전체 점검 `bash scripts/check.sh` 통과 (pytest 438개 · 프론트 빌드 · 화면 테스트 96/96). `test_longpick.py` 3개 추가(실제 기본값 반반(장기) · 장기 탭 국내 순위 순서·미국 None·단기 탭 그대로 · 상위 종목 추가·순위 실패 시 고정 목록) ·
  `test_strategy.py` 는 반반(20일 교체) 규칙 검사용으로 기본을 고정 · 화면 테스트 1개 추가(장기 순위 배지·순서·미국 배지 없음).
  실제 서버(집 PC Docker)로 호출: `GET /api/stocks/recommendations/longterm` 66초(첫 계산) · 국내 35(고정 25 + 순위 상위 10) · 1위 롯데렌탈(778종목 중) · 미국 25 long_rank 없음 ·
  `GET /api/kis/status?market=KR` 운용 방식 '반반(장기)'(기본). 주문은 보내지 않음.
  AI 모의투자·KIS 판단 반영: 함 — 국내 기본 운용 방식이 바뀜 (탭 순서는 표시 전용)

### 2026-12-02 — 사이트 개편 1단계: 사이드바 14개 → 5개 묶음 · 검증/참고용 표시 · 장기 추천을 기본으로 (commit `1472ecb`)
- 사용자 요청: "앱이 뭔가 잘못된 느낌 — 장투·급등주가 나눠진 것 같지도 않고 기준도 애매함, 필요 없어 보이는 건 지우고 다시 만들어 봐 (판단은 너가, 목적 = 수익률 최대)" · 순서 = 메뉴 정리 먼저 → 급등주
- 판단: AI 판단에 쓰이는 화면(퀀트·가치주·매집·수급·투자 대가·관심종목)은 데이터가 점수·후보로 들어가므로 **지우지 않고 묶음 안 탭으로** 옮김. 테마도 급등주(업종 흐름) 시험에 쓸 수 있어 탭으로 남김.
  - 사이드바: 대시보드(시장 요약·경제 캘린더) · AI 추천 · 종목 찾기(종목 검색·퀀트 점수 ✓검증·가치주 ✓검증·매집 탐지·수급·투자 대가·테마 = 참고용) · 내 종목(관심·투자종목) · AI 모의투자·검증(모의투자·예측 검증)
  - 각 탭 아래 한 줄: 그 화면이 AI 판단에 어떻게 쓰이는지 + 과거 검증 결과 (`components/common/HubTabs.tsx`). 예전 주소(/quant 등) 그대로 열림
  - AI 추천: '장기투자 추천 ✓검증' 을 첫 탭·기본으로, '단기/스윙 추천'은 '참고용' (다음 날 확률 적중 국내 약 56%·미국 약 51%) + 기준 한 줄
- 사용자 질문 "하이닉스·LS ELECTRIC 이 2일 올랐는데": 실제 일봉으로 확인 — 하이닉스 2026-06-22 고점 2,919,000 → 1,284,000(−56%), 삼성전자 −46% · LS ELECTRIC −53% 라
  장기 순위(고점 근접·안정성)에선 300위권. 2일 반등은 장기 순위로 잡는 대상이 아님 → 급등주 쪽(2단계)에서 업종 흐름·거래량 돌파·실적 상향을 국장·미장 같이 시험하기로
- 고침: 탈퇴 직후 로그인 화면 알림이 가끔 사라지던 것(화면 이동 state 와 로그아웃이 겹침) → sessionStorage 예비본 (화면 테스트가 여러 번 중 한 번 실패하던 것)
- 검증: 전체 점검 `bash scripts/check.sh` 통과 (pytest 438개 · 프론트 빌드 · 화면 테스트 96/96, 연속 여러 번 돌려 탈퇴 테스트 확인). 화면 테스트 갱신(사이드바 묶음 5개·예전 메뉴 없음·종목 찾기 탭 7개·퀀트 탭 설명·다른 탭에서 메뉴 켜짐 · 휴대폰 메뉴 · 단기 탭 주간거래) · `E2E_ONLY=이름` 으로 화면 테스트 하나만 돌리기.
  AI 모의투자·KIS 판단 반영: 안 함 (화면 구성만 — 판단 함수·데이터 그대로)

### 2026-12-04 — 사이트 개편 2단계: 급등주 신호 검증(국장·미장) → AI 추천 '단기' 탭을 '급등주 레이더'로 (commit `ffc27ef`)
- 급등주 신호 시험 (다음 날 시가 매수 → 5·10·20거래일 뒤 종가, 같은 날 같은 종목군 동일 비중 대비, 비용 국내 왕복 0.33%·미국 0.6% 반영, 그날 종가까지만):
  | 20거래일 뒤 시장 대비 평균 (이긴 비율) | 국내 2023-11~2026-12, 약 2,700종목(거래대금 10억↑) | 미국 2014~2026, 약 300종목 |
  |---|---|---|
  | 오늘 급등(국내 +15%·미국 +10%) 다음 날 추격 | −5.41% (30%) | +1.38% (46%, 2023~25 만 +) |
  | 거래량 돌파 (60일 신고가·거래량 3배·+5%) | −2.37% (34%) | +0.24% (47%) |
  | 20일 수익률 상위 5% | −2.95% (34%) | +0.27% (45%) |
  | 5일 낙폭 하위 5% (반등) | −1.64% (35%) | −0.09% (45%) |
  | 52주 신고가 + 거래량 2배 | −0.45% (38%) | −0.18% (44%) |
  | 52주 고점 근접 + 20일 상위 20% | **+1.30%** (42%, 2024 −2.4 · 2025 +1.0 · 2026 +2.5) | −0.55% (44%) |
  | 주도 테마(20일 상위 10) 안 강한 종목 | +0.07% (39%) | — |
  → 튼튼한 급등주 규칙 없음. 국내는 급등을 따라 사면 크게 손해 (보통 종목 중간값 −11%). 테마 소속은 지금 기준이라 과거엔 실제보다 좋게 나왔을 수 있음.
- 사용자 결정: 단기 탭 = **급등주 레이더** (오늘 강한 종목·주도 테마·신고가 돌파 + 신호마다 과거 성과·'따라 사면 손해였음' 경고) — AI 매매에는 안 넣음.
  `services/surge.py` · `GET /api/stocks/surge?market=KR|US` (30분 캐시) · `components/common/SurgeRadar.tsx`. 예전 '다음 날 상승 확률' 단기 목록은 화면에서 안 받음(API 는 남김 — 예측 기록용).
  실제 국내 일봉(2026-12-03 기준, 785종목): 주도 테마 보안주(정보) +52% · 공작기계 +51% · 양자암호 +43% … / 오늘 급등 27종목 · 거래량 돌파 10종목 (계산 2.3초)
- 검증: 전체 점검 `bash scripts/check.sh` 통과 (pytest 444개 · 프론트 빌드 · 화면 테스트 97/97). `backend/tests/test_surge.py` 6개(신호 찾기·과거 숫자·거래대금 하한·NaN 없음 · 테마 순위·4종목 미만 제외·테마 안 상위 절반 · 그날 종가까지만·거래정지 제외 · 미국 테마 없음·+10% 기준 · 빈 자료 오류 · API 400/502) ·
  화면 테스트 1개 추가(주도 테마·손해 경고·미국 요청·예전 단기 목록 안 받음) + 미국 주간거래 테스트는 장기 탭으로.
  실제 서버(집 PC Docker) 호출: `GET /api/stocks/surge?market=KR` 3초(785종목·테마 10개·신호 4개) · `market=US` 7초(112종목·신호 3개, 테마 없음). AI 모의투자·KIS 판단 반영: 안 함 (검증 미달 — 표시 전용)

### 2026-12-04 — KIS 지수 ETF(SPY) 가 새벽 내내 5분마다 '안전장치로 안 보냄' + 하루 2주씩만 사지던 문제 (commit `6700edd`)
- 사용자 화면: KIS 미국 '매수 장중 AI SPY — 안전장치로 안 보냄 · 같은 종목 주문이 이미 접수·체결됐거나 결과를 모름 (두 번 주문 방지)' 이 03:58~05:28 5분마다
- 실제 기록(12-02~04): SPY 막힘 126건 · 체결 2건(하루 2주씩) · 종가 판단 매수는 예산이 현금 전부(약 $97k)인데 1회 한도 $1,500 → 2주만 → 같은 날 다시 사는 걸 '두 번 주문 방지'가 막음
  → 목표 비중(100%)까지 몇 달 걸리고, 장중 판단은 막힐 제안을 5분마다 계속 만듦
- 고침 (`kis_trade`): 운용 방식의 지수 ETF(SPY·KODEX 200) 매수만 오늘 앞 주문이 '다 체결'이면 또 보냄 (진행 중·일부 체결·결과 모름이면 그대로 막음 — 다른 종목은 예전처럼 하루 한 번) ·
  장중 판단은 ETF 앞 주문이 승인 대기·진행 중이거나 하루 주문 횟수 한도에 닿았으면 제안을 아예 안 만듦 (판단 기록에 이유 한 줄). 1회 한도·하루 횟수(10건)는 그대로 → 미국 하루 최대 약 $15,000
- 검증: 새 테스트 `backend/tests/test_kis_core_split.py` 5개 (체결 뒤 이어서 삼 · 다른 종목은 하루 한 번 · 앞 주문 진행 중이면 막음 · 장중 제안 안 만듦(막힘 기록 안 쌓임) · 체결 뒤 장중 다시 제안 · 하루 횟수 한도) —
  고치기 전 코드로 돌려 3개 실패 확인. 전체 점검 `bash scripts/check.sh` 통과 (pytest 449개 · 프론트 빌드 · 화면 테스트 97/97). AI 모의투자·KIS 판단 반영: 함 (KIS 주문 흐름만 — 판단 점수는 그대로)

### 2026-12-04 — 운용 방식이 정해진 규칙(반반·반반(장기)·지수 ETF·장기 AI)이면 'AI 매매 규칙' 칸 숨김 (commit `9fcd037`)
- 사용자 요청: "반반(장기)인데 AI 매매 규칙(최대 종목 수·AI 점수·손절·익절·보유일)이 왜 보이나 — 미국(SPY)도" → 그 값은 'AI 종목 매매' 방식에서만 쓰임(`pe.effective_params` 가 덮어씀)
- KIS 설정: 고른 방식(저장 전 선택 포함)이 'AI 종목 매매'가 아니면 AI 매매 규칙·AI 매도 판단·물타기 칸 대신 안내 한 줄 (저장된 값은 그대로) ·
  AI 모의투자 계좌·시뮬레이션: '매매 규칙 (고급 설정)' 버튼도 같은 기준 (개선 옵션 체크는 그대로 — 급변 보호 등은 모든 방식의 매수에 씀)
- 검증: 화면 테스트 2개에 확인 추가 (반반(장기)면 숨김 → 'AI 종목 매매' 고르면 나타남 · 모의투자 기본 방식이면 버튼 없음 → AI 종목 매매면 고급 설정 열림) · 백엔드 449 통과 · 빌드 · 화면 테스트 97/97 (`scripts/check.sh` 통과). 프론트만 바뀜(백엔드 재시작 불필요). AI 모의투자·KIS 판단 반영: 안 함(표시만 바꿈 — 판단 로직·저장값 그대로).

### 2026-12-04 — 대시보드 시장 상태: 코스피·코스닥·S&P 500·나스닥 쉬운 설명 상자 (commit `e6d5411`)
- 사용자 요청: "AI 추천 설명처럼 직관적으로 — 시장 상태 아래에 코스피·코스닥·S&P500·나스닥 이런 거 다 적어 달라"
- `MarketRegime.tsx`: 지수 카드 아래 `regime-explain` 상자 — 지수마다 한 줄(`explain()`): 200일선·50일선보다 몇 % 위/아래, 큰 흐름(200일선) 오르는/내리는 중,
  최근 25거래일 분산일, 며칠째, 상태 조언, 과거 5년 이 상태에서 20거래일 뒤 오른 비율(평소 대비)·평균 수익률. 아래에 '읽는 법'(50·200일선·분산일·상태 기준, AI 매매 비중 상한) 한 단락.
  값은 기존 `/api/market/regime` 응답 그대로 (서버 변경 없음)
- 검증: 화면 테스트 '대시보드: 시장 상태' 에 설명 4줄·코스닥 줄 내용(200일선 4.2% 아래·분산일·오른 비율 48.3%(평소 57.2%))·'읽는 법' 확인 추가 · 백엔드 449 통과 · 빌드 · 화면 테스트 97/97 (`scripts/check.sh` 통과). 화면만 바뀜.
  AI 모의투자·KIS 판단 반영: 안 함(표시만 — 판단에 쓰는 시장 상태 값·비중은 그대로).

### 2026-12-04 — 대시보드 시장 상태에 지수 ETF 추천(매수/분할 매수/관망) + 추천 매수가 (commit `5ed00dd`)
- 사용자 요청: "ETF 에 관심 — 이 설명으로 매수·매도 추천과 추천 매수가를 써 달라, 언제 살지는 알아서"
- 먼저 검증(국내·미국 같이, 2001~2026): 상태로 사고팔기·적립 금액 조절·낮은 지정가 모두 '그냥 보유·지금 가격'보다 못함 → 매도 추천 없음, 추천 매수가 = 마지막 종가 근처.
  숫자는 docs/ai-decision.md '지수 ETF 추천'
- `market_regime`: 지수 일봉 5년 → 전체(검증·장기 수익률은 2000년부터), 상태별 1년 뒤 오른 비율·평균(`up_rate_1y` 등), `hold_cagr`,
  `etf_advice()` → 항목마다 `etf: {symbol, name, currency, action, headline, reasons, buy_price, price_date, buy_note}` (ETF 시세 실패면 매수가만 없음)
- 화면 `MarketRegime.tsx`: 지수 설명 줄 밑에 'ETF 추천 · KODEX 200 (069500) 매수 — … · 추천 매수가 …원 근처 (날짜 종가)' + 이유 목록. 설명의 '과거 5년' → 실제 시작 연도
- 실제 데이터(2026-12-04): 코스피 하락 추세 → KODEX 200 매수(이 상태 1년 뒤 오른 비율 71.3%, 평소 65.7%) · 코스닥 → 관망(25년 연 +0.2%) ·
  S&P 500 상승 압박 → SPY 매수 · 나스닥 하락 추세 → QQQ 분할 매수(64.5% vs 평소 74.5%)
- 검증: 백엔드 단위 테스트 2개 추가(추천 3종·2%p 경계·국내 하락 추세엔 낙폭 안내 없음·10년 미만은 관망 안 함·장중 오늘 값 대신 확정 종가·시세 없음·오류 지수 /
  1년 검증 필드·2000년 시작·미래 데이터) + get_all 에 etf 확인 · 화면 테스트에 ETF 추천 4개·추천 문구·통화별 매수가 확인 · 백엔드 451 통과 · 빌드 · 화면 테스트 97/97 (`scripts/check.sh` 통과) · 실제 서버(Docker 백엔드 재시작 후 /api/market/regime): 4개 지수 etf 추천·매수가 확인, 장중 국내 ETF 는 전날(12-03) 확정 종가
  AI 모의투자·KIS 판단 반영: 안 함(검증에서 시점 맞히기 효과 없음 — 표시 전용).

### 2026-12-04 — 미국 지수 ETF 추천을 ISA 계좌용 국내 상장 TIGER 로 · 대시보드 미국 종목 현재가 하나만 · 미국 ETF 를 빅테크 위로 (commit `a5c7ac1`)
- 사용자 요청: "S&P 500·나스닥은 ISA 에서 TIGER 미국S&P500(360750)·TIGER 미국나스닥100(133690)으로 — 그걸로 추천 매수가, 미국 주요 ETF 먼저,
  주간거래·애프터마켓·종가 3개면 현재가를 모르니 현재가만". 종목코드는 종목마스터(master_cache)에서 확인 — 둘 다 맞음
- `market_regime.ETFS`: SPX → 360750.KS, NASDAQ → 133690.KS (원화). 매수가는 국내 장 확정 종가(`last_closed_session("KR")`). 미국 지수 ETF 이유에 '원화 — 환율도 따라감' 한 줄
- `Dashboard.tsx`: `usNow()` = 주간거래(값 있으면) > 정규장 종가 뒤의 시간외(`extAfterClose` — 애프터마켓, 다음 날 프리마켓) > 정규장 가격 하나만 표시 + 출처·시각 작은 글씨,
  등락률은 마지막 정규장 종가 대비, 마우스를 올리면 셋 다. '미국 주요 ETF' 구역을 '빅테크 동향' 위로
- 검증: 백엔드 test_market_regime 에 TIGER 코드·원화·환율 안내 확인 · 화면 테스트: 브로드컴 주간거래만(종가 숨김·툴팁엔 있음)·애플 애프터마켓·MSFT 프리마켓이면 정규장·구역 순서,
  ETF 추천 매수가 원화 · 백엔드 451 통과 · 빌드 · 화면 테스트 97/97 (`scripts/check.sh` 통과) · 실제 서버: /api/market/regime 에서 TIGER 미국S&P500 24,240원 · TIGER 미국나스닥100 160,615원 (12-03 종가)
  AI 모의투자·KIS 판단 반영: 안 함(표시만 — KIS 미국 계좌의 SPY 보유는 그대로).

### 2026-12-04 — 대시보드 미국 ETF·빅테크 현재가 옆에 원화 환산
- 사용자 요청: "환율 계산해서 원도 붙여 달라" → `Dashboard.tsx` `krw()` = 현재가 × 원/달러(대시보드 매크로의 Yahoo KRW=X, 몇 분 늦을 수 있음), 환율 조회 실패면 원화 안 보임, 툴팁에 쓴 환율
- 검증: 화면 테스트(320.53 × 1475.5 = 472,942원, 3줄 모두 원화) · 실제 서버 global_indices.usdkrw.price 1,316.22 확인 · 백엔드 451 통과 · 빌드 · 화면 테스트 97/97 (`scripts/check.sh` 통과)
  AI 모의투자·KIS 판단 반영: 안 함(표시만).

### 2026-12-04 — 급등주 레이더 종목 이름 잘림 고침 + 급등주 추매·손절 규칙 검증 (commit `298de14`)
- 사용자 요청: 레이더 종목 칸 이름이 '아...'·'케이...'로 잘림 → 칸을 두 줄(이름·가격 / 등락·20일·거래량)로 (`SurgeRadar.tsx`).
- 사용자 질문: "20일 +120% 면 추매만 해도 이득 아닌가, 추매·손절 타이밍 AI" → 국내·미국 같이 검증 (scratchpad `surge_trade.py`·`surge_feat.py`, 그날 종가까지 보고 다음 날부터 일봉 OHLC 체결, 비용 반영, 최대 20일):
  - 국내(2023-11~2026-12, 2,707종목, 지금 상장 종목만): 20일 +100%↑ 다음 날 사서 20일 평균 −5.5%(중간 −15%, 이긴 비율 32%) · 손절 −10% −1.9% ·
    손절+추적 −15% −1.0% · 불타기(절반 → +10% 면 절반 추매)+손절 −0.4%(이긴 비율 13%) · 물타기 −2.5%. 20일 +50%·오늘 +15% 도 모든 규칙 마이너스, 해마다 거의 −.
  - 미국(2014~2026, 323종목 — 지금 살아남은 유명 종목이라 부풀림): 20일 +50% 보유 +6.8%, 오늘 +10% +4.6% — 앞 구간(~2023) 은 −, 2024~26 만 +.
  - 9가지 특징(당일 등락·5일·20일·거래량 배수·52주고점 거리·윗꼬리·5일선 이격·거래대금·시장 20일) 5분위: 국내는 앞·뒤 구간 모두 + 인 칸 없음 → 골라낼 신호 없음.
  - → 급등주 추매·손절 AI 는 만들지 않음 (사용자에게 결과 보고, 결정 대기).
- 검증: 화면 테스트 '급등주 레이더'에 레이더 안 말줄임 잘림 검사 + 긴 이름 종목(fixtures) — 고치기 전 코드로 돌려 실패(이름 3개 잘림) 확인 →
  `bash scripts/check.sh` 통과 (백엔드 462 · 화면 98/98). 백엔드 앱 변경 없음 — `test_kis_ws.py` 가 파일을 인코딩 없이 읽어 Windows(cp949) 직접 설치 환경에서 실패하던 것을 utf-8 로 고침. AI 모의투자·KIS 판단 반영: 안 함 (화면 배치만, 검증한 규칙은 모두 미달).

### 2026-12-04 — 대시보드 '장중 급변': 고점 대비 급락·저점 대비 급등 종목 + 이유 후보(시장·테마·오늘 뉴스) (commit `c94ab98`)
- 사용자 요청: "오전 하이닉스 +4% → 13시 −4%, 이유를 알 수 있나 — 이런 장중 급락·급등도 볼 수 있게"
  (이날 이유: WSJ '오픈AI 4분기 매출 내부 목표 미달' 보도 + 6일 17% 급등 뒤 차익실현·외국인 매도 전환)
- `services/swing.py` + `GET /api/market/swing?market=KR|US` (1분 SWR):
  국내 = KIS 거래대금·하락률·상승률 순위(약 160종목) → `kis_api.get_kr_multi_ohlc`(멀티시세의 시가·고가·저가·전일 종가·거래대금) + `get_kr_index_ohlc`(코스피·코스닥 고가·저가);
  미국 = 앱 추천·대시보드 종목 Yahoo 일봉 마지막 날. 고점 대비 −4% 이하 = 급락, 저점 대비 +4% 이상 = 급등, +2% 넘게 갔다가 0% 아래 = '상승→하락 반전'.
  이유 후보: 지수도 고점·저점 대비 1.5% 넘게 움직였으면 '시장 전체', 아니면 '이 종목만의 이유 가능성' · 같은 테마 3종목 이상 동반 · 그 종목 오늘 뉴스 제목(앞 12종목, 오늘 기사만)
- 화면 `SwingPanel.tsx`(대시보드 시장 상태 아래): 국내/미국, 지수 장중 범위, 급락·급등 두 목록(6개 + 더 보기), 뉴스 링크 새 창
- 실제 데이터 확인(13:36, 컨테이너에서 새 코드 직접 실행): SK하이닉스 장중 +7.0% → −3.3% 고점 대비 −9.6% '상승→하락 반전' + 뉴스 "'오픈AI' 매출 부진 소식에…코스피, 하락 전환",
  코스피 고점 대비 −5.6% → '시장 전체가 같이 밀림'. 미국(12-03): 아이온큐 +20%, MSTR −15.5% (비트코인·양자 암호 뉴스). 국내 4.7초 · 미국 4.8초
- 검증: 백엔드 test_swing.py 11개(측정·잘못된 시세·−4% 경계·반전·양쪽이면 가까운 쪽·거래대금 순·시장/테마 이유·은/는·오늘 뉴스만·가짜 KIS 로 전체 흐름(순위 실패·뉴스 실패)·API 200/400/502·KIS 응답 파싱·지수 부호)
  · 화면 테스트 1개(하이닉스 줄 내용·뉴스 새 창·더 보기·뉴스 실패 표시·폭 390 가로 스크롤·미국 전환) · 백엔드 462 통과 · 빌드 · 화면 테스트 98/98 (`scripts/check.sh` 통과) · 실제 서버(재시작 후 13:55 /api/market/swing): 국내 162종목 급락 20·급등 20, 코스닥 종목은 코스닥 지수로 비교됨 확인, 미국 200
  AI 모의투자·KIS 판단 반영: 안 함(장중 되돌림을 사고팔 근거로 검증한 적 없음 — 표시 전용).
  AI 모의투자·KIS 판단 반영: 안 함 (화면 표시만)

### 2026-12-10 — Oracle VM 자동 재시도: Windows 폴더 연결이 끊겨도 계속 (`deploy/oci-launch-retry.sh`)
- 사용자 제보: PC Docker 로 5848번째 시도(약 6일) 뒤 `다른 오류 — 중단: Invalid value for '--ssh-authorized-keys-file': '/root/.oci/stock_ssh_key.pub': Input/output error`
  → 원인: `~/.oci` 는 Windows 폴더를 빌려 쓰는 것(-v)이라 Docker 가 그 연결을 잃으면 읽기가 실패 (VM 은 안 만들어짐 — 그 전 시도는 모두 '자리 없음')
- 고침: 시작할 때 `~/.oci`(설정·API 키)를 컨테이너 안 임시 폴더로 복사하고 `OCI_CLI_CONFIG_FILE` 로 그 복사본을 씀(`key_file` 경로도 복사본으로 바꿈),
  SSH 공개키도 복사본으로 주문. 새로 만드는 SSH 키는 그대로 `~/.oci` 에 저장(PC 에 남아야 함). Cloud Shell 은 그대로
- 검증: 가짜 `oci` 명령으로 실행 — 첫 시도 '자리 없음' 뒤 원래 `~/.oci` 폴더를 지워도(연결 끊김 흉내) 두 번째 시도에 성공·공인 IP 출력, SSH 키가 없는 처음 실행도 성공,
  고치기 전 스크립트는 같은 상황에서 사용자와 같은 'Input/output error' 로 중단. `bash -n` 문법, `bash scripts/check.sh` 통과 (pytest 381, 화면 90/90).
  AI 모의투자·KIS 판단 반영: 안 함 (서버 만들기 스크립트). **실서버 미검증**: 실제 Oracle·PC Docker 에서는 사용자가 다시 실행해 확인

### 2026-12-16 — PC 앱(exe): Electron '주소 연결형' (`desktop/`)
- 사용자 요청: "컴퓨터 앱으로 쓸 수 있게 exe 로, 지금까지 작업한 것들 + 앞으로 작업할 때 exe 도 같이" → 방식은 사용자가 '주소 연결형' 선택
  (exe 는 창만, 화면·기능은 서버에서 → 서버를 업데이트하면 exe 를 다시 설치하지 않아도 새 기능이 바로 보임. 파이썬·DB·KIS 키는 exe 에 없음 — 클라우드와 KIS 키 충돌 없음)
- `desktop/main.js`: 창(위치·최대화 기억, 한 개만 실행) · 한국어 메뉴(홈·새로고침·뒤로/앞으로·서버 주소 바꾸기·저장된 접속 비밀번호 지우기·확대·개발자 도구·버전) ·
  접속 비밀번호(Caddy basic auth → 비밀번호 창, '기억'은 Windows DPAPI(safeStorage)로만 저장, 서버에서 바뀌면 저장값 지우고 다시 물음, 취소하면 안내 화면) ·
  창 안 이동은 연결한 서버·앱 안내 화면만, 밖 링크(뉴스 원문 등)는 기본 브라우저(http(s)만 — file:·다른 프로그램 주소 무시) · 연결 실패 → 이유·할 일·다시 시도/주소 바꾸기 화면
- `lib.js`(순수 함수 — 주소 정리: 도메인만 적으면 https, 인터넷 http 거부(비밀번호 노출), 이 PC 만 http) · `preload.js`(안내 화면 file:// 에만 window.desktop) · `pages/`(연결 설정·실패·비밀번호, CSP self)
- exe = **포터블** `StockApp-1.0.0-portable.exe` (약 74MB, 설치 없이 실행). 아이콘·버전 정보는 `build/after-pack.js`(resedit, wine 불필요).
  설치형(NSIS)은 제거 프로그램 생성에 32비트 wine 이 필요한데 이 환경 wine 이 바로 멈춰(메모리 오류) 못 만듦 → Windows PC 에서 `npm run dist:setup`
- 앞으로: CLAUDE.md '테스트 후 반영 규칙' 5번 + `docs/desktop.md` — 화면·API 만 고치면 exe 다시 만들 필요 없음, 링크·내려받기·로그인 헤더·Caddy·CSP·포트·desktop/ 를 바꾸면 PC 앱 시험,
  `desktop/` 를 고치면 version 올려 새 exe. `scripts/check.sh` 5단계 = PC 앱 단위 테스트
- 검증: PC 앱 단위 9 (`node --test`: 주소 정리·거부, 같은 사이트·밖 링크·안내 화면 판별, 오류 문구, 설정 저장/깨진 파일, 창 위치) +
  실제 Electron 흐름 10 (`test/app.e2e.js`, xvfb + Playwright, 가짜 서버 = Caddy basic auth 흉내: 처음 실행 연결 설정 → 인터넷 http 거부 → 비밀번호 창 → 틀림 '틀렸어요' → 맞음+기억(auth.bin 평문 아님)
  → 서버 화면엔 window.desktop 없음 → 앱 안 링크 창 안·밖 링크 기본 브라우저(file: 무시) → 서버 꺼짐 안내 → 다시 시도 → 다시 켜면 저장값으로 바로 연결·창 위치 → 서버 비밀번호 바뀜 → 취소 안내), 3번 연속 통과.
  고친 것: 비밀번호 창 위쪽 잘림(높이), 취소 때 서버 401 화면이 안내 화면을 덮던 경쟁(불러오기 끝난 뒤 안내).
  실제 `app.main`(종목마스터만 임시 캐시) + 빌드된 화면을 접속 비밀번호 서버 뒤에 두고 PC 앱으로 열어 앱 로그인 화면·`/api/health` 200·콘솔 오류 없음 확인(스크린샷).
  exe 안 파일 목록·아이콘(7크기)·버전 정보 확인. `bash scripts/check.sh` 통과 (pytest 462, 화면 98/98, PC 앱 단위 9).
  AI 모의투자·KIS 판단 반영: 안 함 (판단 로직 변화 없음 — 화면을 여는 창). PC 앱: 새 exe 1.0.0.
  **실기기 미검증**: 실제 Windows 에서 exe 실행(SmartScreen 경고·DPAPI 저장·작업 표시줄 아이콘)은 사용자가 확인

### 2026-12-16 — PC 앱 1.0.1: Windows 에서 화면 CSS 가 글자로 보이는 문제 → Windows 빌드는 공식 rcedit
- 사용자 제보: PC 앱(1.0.0, 사용자 PC 에서 `build-exe.bat` 로 만듦)으로 이 PC 앱(localhost:5173)을 여니 화면 위에 CSS 코드가 글자로 찍히고 레이아웃이 깨짐.
  크롬은 정상, Docker 화면 서버를 `-V` 로 다시 만들어도 같음, **PC 앱의 개발자 도구까지 같은 증상** → 서버가 아니라 exe 안 브라우저가 기본 화면 규칙(UA 스타일)을 못 읽는 것으로 보임
- 의심: exe 아이콘을 넣는 `build/after-pack.js`(resedit — Linux 에서 wine 없이 만들려고 붙인 단계, Windows 실행은 한 번도 확인 안 함)가 exe 를 다시 써서 구조가 바뀜
  (원본 electron.exe 와 비교: `.rsrc` 크기 변경으로 `.reloc` 위치가 0xb706000 → 0xb703000 으로 옮겨짐). 확정은 아님 (이 환경 wine 이 멈춰 Windows 실행 불가)
- 바꿈: 설정을 `desktop/electron-builder.js` 로 옮김 — Windows(또는 Docker `electronuserland/builder:wine` + `USE_WINE=1`)에서 만들면 Electron 공식 rcedit, Linux 에서만 resedit.
  `build-exe.bat` 의 Docker 경로도 wine 이미지로. 버전 1.0.1
- 검증: PC 앱 단위 9 · 실제 Electron 흐름 10 통과, 설정 파일 읽힘·Linux 빌드 확인(`--dir`), 개발용 화면 서버(vite 5173)를 PC 앱으로 열어 이 환경에선 정상 화면 확인(재현 안 됨).
  `bash scripts/check.sh` 통과 (pytest 462, 화면 98/98, PC 앱 단위 9). AI 모의투자·KIS 판단 반영: 안 함 (PC 앱만). PC 앱: 1.0.1 — 사용자가 Windows 에서 `build-exe.bat` 로 다시 만들어 확인 필요.
  **실기기 미검증**: 이 수정으로 Windows 증상이 없어지는지

### 2026-12-16 — PC 앱: 폴더 방식이 정상 → 기본을 폴더로 + build-exe.bat 가 복사·바탕 화면 아이콘
- 사용자 확인: 1.0.1 (회사 PC 에서 rcedit 로 만듦) 의 `dist\win-unpacked\StockApp.exe` 는 **화면 정상** (1.0.0 portable 은 CSS 가 글자로 보였음)
- 바꿈: `npm run dist` = 폴더(`--win dir`), portable 은 `dist:portable` 로. `build-exe.bat` 가 만든 뒤 `%LOCALAPPDATA%\Programs\StockApp` 로 복사(robocopy /MIR, 관리자 권한 없이)
  + 바탕 화면 바로 가기(PowerShell WScript.Shell, OneDrive 바탕 화면도 GetFolderPath) · StockApp.exe 가 실제로 생겼을 때만 '완료'
- docs/desktop.md·CLAUDE.md 를 폴더 방식으로 + 1.0.0 이 Linux 가 아니라 사용자 PC 에서 만든 것(아이콘 resedit + portable)이라고 바로잡음 — portable·resedit 중 원인은 가리지 않음
- 검증: Linux 폴더 빌드 확인, `bash scripts/check.sh` 통과 (pytest 471, 화면 101/101, PC 앱 단위 9). AI 모의투자·KIS 판단 반영: 안 함. PC 앱: 1.0.1 그대로 (코드 같음 — 만드는 방식만).
  **실기기 미검증**: bat 의 복사·바탕 화면 바로 가기 (이 환경에 Windows 없음)

### 2026-12-16 — PC 앱 빌드: 회사 PC 에서 'Cannot create symbolic link' (winCodeSign) → 아이콘은 npm rcedit 로
- 사용자 제보: `build-exe.bat` 가 winCodeSign-2.6.0.7z 압축 풀기에서 4번 실패 — 압축 안의 맥용 심볼릭 링크를 만들 권한(관리자·개발자 모드)이 없음
- 고침: `signAndEditExecutable` 을 항상 끔(winCodeSign 안 받음) → `build/after-pack.js` 가 Windows·wine Docker 에선 Electron 공식 `rcedit`(npm 4.0.1, rcedit.exe 포함)로,
  Linux 에선 resedit 로 아이콘·버전 정보. rcedit 가 실패해도 경고만 하고 exe 는 기본 아이콘으로 만듦
- 검증: Linux 빌드(`--dir`, resedit) · `USE_WINE=1` 로 rcedit 경로 — 이 환경 wine 이 멈춰 rcedit 실패 → 경고 후 exe 생성·winCodeSign 안 받음 확인, `bash scripts/check.sh` 통과 (pytest 471, 화면 101/101, PC 앱 단위 9).
  AI 모의투자·KIS 판단 반영: 안 함. PC 앱: 1.0.1 그대로. **실기기 미검증**: 회사 PC 에서 rcedit 로 아이콘이 들어간 exe 가 만들어지는지·화면 정상인지

### 2026-12-16 — PC 앱 1.0.1 빌드가 Windows 에서 아무것도 안 만들고 '완료' → 설정 파일 이름 변경
- 사용자 제보: `build-exe.bat` 가 `electron-builder --win portable --x64` 뒤 아무 출력 없이 '완료', dist 폴더 없음
- 원인: 1.0.1 에서 설정을 `desktop/electron-builder.js` 로 옮김 → Windows 는 현재 폴더의 '명령 이름.js'(PATHEXT 의 .JS)를 node_modules 의 진짜 명령보다 먼저 실행 →
  exe 도구가 돌지 않음 (Linux 에선 재현 안 됨)
- 고침: `builder.config.js` 로 이름 바꾸고 `npm run dist`·`dist:setup` 이 `--config builder.config.js` 로 읽음 · `build-exe.bat` 은 dist 에 exe 가 실제로 생겼을 때만 '완료' (아니면 오류)
- 검증: 설정 읽힘·Linux 빌드(`--dir`) 확인, `bash scripts/check.sh` 통과 (pytest 471, 화면 101/101, PC 앱 단위 9). AI 모의투자·KIS 판단 반영: 안 함. PC 앱: 1.0.1 (아직 사용자가 만든 적 없음 — 그대로).
  **실기기 미검증**: Windows 에서 `build-exe.bat` 로 1.0.1 이 만들어지는지·화면이 정상인지

### 2026-12-16 — 매수 추천 메뉴 (`/buy-now`): 장중 AI 판단을 모의투자 밖으로 — 지금 살 만한 종목 + 적정 매수가
- 사용자 요청: "AI 주문 제안 장중 판단을 모의투자만 하지 말고 사이드바에 매수 추천으로 — 사면 좋을 적정가·지금 사면 좋을지, 모든 데이터로 최대한 확률 높게"
- 판단은 새로 만들지 않고 AI 모의투자·KIS 와 **같은 `papertrade.analyze_live`** (모든 신호: 상승확률·퀀트·매집·가치·수급·대가·장기 순위·시장 상태·이벤트) —
  장중 10분마다 지금 가격으로(`intraday=True`), 장 마감 15분 뒤 종가로 하루 한 번. 개인 관심종목·보유 없이(user 0, 빈 계좌)
- 화면 두 목록: ① **AI 가 지금 사는 종목 ✓검증** = 시장별 기본 운용 방식(국내 반반(장기) · 미국 지수 ETF — 10·20년 검증으로 고른 방식)으로 빈 계좌가 지금 사는 종목 (`pe.decide`, KIS 자동 매매 기준과 같음)
  ② **단기 AI 점수 상위 — 참고용** = AI 점수 60↑·확률 55%↑·50일선 위. **이 방식의 과거 시뮬레이션이 지수보다 못했다는 것(국내 20년 연 −3.3% vs KODEX 200 7.6%)을 화면에 그대로 적음** —
  '확률을 최대한 높게'는 검증된 방식(①)을 위에 두는 것으로 반영, 단기 점수로 확률이 높다는 보장은 없음
- 종목마다: 상태(지금 매수 = 적정가 범위 안 / 적정가 대기 = 지정가 / 쫓지 않음 = 오늘 +3%↑ / 지켜보기 = −6%↓ — KIS 장중 규칙과 같은 기준) · 적정 매수가(지지선·ATR, 범위) ·
  목표·손절(그 방식의 매매 규칙, 장기 보유·지수 ETF 는 '장기 보유 · 순위로 교체') · AI 점수·확률·퀀트 등급·장기 순위·이유. 장중은 두 번 연속(10분 간격) 통과해야 '확인됨'
  · 적정 매수가는 참고용이라고 적음 (지수 ETF 검증에서 지정가로 기다리기가 바로 산 것보다 평균 0.1~0.4% 비쌌음)
- `buy_now.py`(서비스·loop) · `api/routes/buy_now.py`(GET /api/buy-now · POST /refresh — 진행 중·2분 안 409) · `analyze_live` 가 화면용 `levels`(추천 매입가 등)도 돌려줌(판단 점수 그대로) ·
  화면 `pages/BuyNow.tsx` + 사이드바 '매수 추천'(묶음 6개). 빈 계좌는 설정 최대 금액으로 — 작은 계좌면 한 주 100만 원대 종목을 건너뛰어 실제 순위와 달라짐
- 고친 것(만들며 찾음): 딱 +3.0% 가 계산 오차로 '쫓지 않음'이 되던 경계(반올림), 시세 서버 응답이 없으면 '판단 중'에 계속 머묾 → 판단 한 번 최대 5분 뒤 실패 사유 표시, 국내 가격 안내가 소수점(원 단위로)
- 검증: pytest `test_buy_now.py` 9 (상태 4종·경계, 미국 기본 = SPY·단기 목록 조건(점수·확률·50일선), 국내 반반(장기) = ETF + 순위 상위 10(비싼 1위 포함·순위 밖 제외),
  장중 연속 통과·끊김, 같은 판단 함수·인자, 실패해도 이전 결과 유지, 시간 제한, 판단 시각(장중 10분·마감 15분 뒤 하루 한 번·토요일), analyze_live 의 levels, API·409·422) ·
  화면 테스트 +3 (사는 종목·상태·확인 중·장기 보유 안내·적정가 / 단기 참고용 경고 / 시장 전환·기억·다시 판단 요청 / 실패 문구 / 390px) + 사이드바·모든 화면 목록에 추가 ·
  실제 `app.main`(종목마스터 임시 캐시): GET·POST·진행 중 409 → 이 환경은 KIS 가 막혀 5분 뒤 '판단이 끝나지 않음' 오류 → 빌드한 화면을 붙여 실패 문구·콘솔 오류 없음 확인. `bash scripts/check.sh` 통과 (pytest 471, 화면 101/101, PC 앱 단위 9).
  AI 모의투자·KIS 판단 반영: 안 함 (같은 판단을 보여 주기만 — 점수·규칙 그대로). PC 앱: 다시 만들 필요 없음 (서버 화면).
  **실서버 미검증**: 실제 KIS 시세로 장중 판단 결과(종목·적정가)가 나오는지 — pull 후 '매수 추천' 화면에서 확인 (서버 시작 3분 뒤 첫 판단, 1~2분)

## 알려진 이슈 / 확인 필요
- [ ] **매수 추천(`/buy-now`) 실서버 미검증 (2026-12-16)** — 실제 KIS 시세로 장중·종가 판단 결과가 나오는지. 판단은 KIS 장중 판단과 따로 10분마다 돌아 KIS 호출이 조금 늘어남(멀티종목 시세 1~2번, 지난 일봉은 하루 한 번 캐시)
- [x] ~~**PC 앱 1.0.0 Windows 에서 CSS 가 글자로 보임 (2026-12-16)**~~ → 1.0.1 폴더(`win-unpacked`, rcedit) 는 정상 (사용자 확인) — 기본을 폴더로. portable 은 미확인
- [ ] **PC 앱(exe) 1.0.0 실제 Windows 미검증 (2026-12-16)** — 이 환경(Linux)에서 Electron 흐름은 시험했지만 Windows 에서 portable exe 실행은 못 해 봄. 처음 실행 때 "Windows의 PC 보호" → 추가 정보 → 실행, 접속 비밀번호 '기억'(DPAPI)이 다시 켜도 유지되는지 확인. 설치형은 Windows 에서 `npm run dist:setup` 으로만
- [ ] **장기 AI 실서버 미검증 (2026-12-02)** — 국내 전 종목 장기 순위(`longpick.kr_table`, kr_daily.pkl 약 3년 일봉)와 KIS 주문은 가짜 데이터·과거 시뮬레이션으로만 확인.
  국내 기본이 반반(장기)라 다음 판단부터 순위 상위 10종목을 1회 한도씩 사고, 20위 밖이면 팖 (예전 반반 AI 종목도 20위 밖이면 정리). 실제 순위는 `GET /api/kis/status` 판단 기록의 매수 사유로 확인.
  검증 표본은 '지금 살아 있는 종목'이라 종목 쪽 수익이 실제보다 좋게 나옴 — 실제 성과는 모의투자로 지수와 비교해 볼 것.
- [x] ~~'장기 추천' 탭 점수·장기 보유 분석 점수는 오를 종목을 고르는 힘이 없었음~~ → 국내는 1년 장기 순위 순서로, 예전 점수는 '과거 보유 통계'로 이름 바꿈 (2026-12-02)
- [ ] **집 PC Docker DB 손상·복구 (2026-12-02 09:21)** — 코드 수정 중 백엔드가 `--reload` 로 여러 번 재시작되다 백테스트 저장 중에 끊겨
  `prediction_backtest` 표가 깨짐("database disk image is malformed"). 다른 표(회원·KIS 주문·모의투자·예측 기록·수급)는 정상.
  복구: 백엔드 멈춤 → 원본을 `backend/stock_app.db.corrupt-20261202` 로 보관 → 정상 표 전부 + 깨진 표의 읽히는 행 34,887개(못 읽은 rowid 146개)를 새 파일로 →
  integrity_check ok → 교체·재시작. 모자란 백테스트 행은 다음 백테스트가 다시 계산. 보관본은 확인 후 지워도 됨.
  예방: `--reload-dir app` 적용함(아래 작업 이력 — tests 수정엔 재시작 안 함). 남은 후보: 실행 중인 PC 에서 app 코드를 고칠 땐 백엔드를 먼저 멈추기 · DB 를 Docker 볼륨으로 옮기기.
  이 재시작으로 운용 방식 코드가 테스트·push 전에 적용돼 09:33 KIS 국내가 KODEX 200 58주를 자동 매수함 (반반 규칙대로)
- [ ] **운용 방식 (2026-12-02)** — 백엔드를 다시 켜면 바로 적용: 다음 장 마감 판단부터 KIS 국내는 KODEX 200 을 1회 한도(200만 원)씩 하루 한 번 사서 50% 까지,
  AI 쪽은 10종목 20일 교체 · KIS 미국(켜져 있으면)과 AI 모의투자 미국 계좌는 보유 종목을 팔고 SPY 로. 1회 한도를 올리면 더 빨리 채워짐(KIS 설정).
  /kis 상태 줄에 '운용 방식 반반'·주문 기록에 '지수 ETF 목표 비중' 이유가 보이는지 확인 (실서버 미검증). 예전 방식으로 돌리려면 설정에서 'AI 종목 매매'
- [ ] **AI 판단 신호 보강 (2026-12-01)** — pull 후 서버를 켜면 다음 백테스트(시작 20초 뒤 또는 하루 1회)에서 수급·가치 변형을 학습. 예측 검증 화면 '예측 방식별 적중률'에서
  `국내 · … + 수급 + 가치·수익성` 줄이 '결합/모델 사용 중'인지 '미사용'인지 확인 (미사용이면 검증 미달 — 정상). 네이버 과거 수급을 아직 다 못 받았으면 수급 변형은 다음 날.
  퀀트가 다시 계산되면(30분 안) /kis·/paper 판단 기록 메모가 '과거 채점: AI 확률(백테스트)·전 종목 퀀트' 인지
- [ ] **퀀트 1년 버전 (2026-12-01)** — pull 후 서버를 켜면 2분 뒤 전 종목 일봉 3년을 처음 받음(실서버 20~30분, 모의 시세 키면 몇 시간). 그동안 퀀트 화면은 예전 점수.
  끝나면 '퀀트 점수' 검증 칸에 '일봉 약 3년 치 · 검증 기간 N거래일'. 5분 뒤부터 네이버 과거 수급(약 1시간)·연간 실적을 받고 '받는 중' 표시 → 끝나면 비중 다시.
  수급은 대형주 확인에서 과거에 안 맞아 0% 일 수 있음(정상 — 과거 자료로 판단). 서버 메모리(1~2GB VM)를 Metrics 로 한 번 확인
- [ ] KIS 모의투자 AI 자동 매매 (2026-11-30, 기본 켬) — pull 후 /kis 상태 줄이 'AI 자동 매매'인지, 다음 장중에 승인 없이 주문이 나가고 휴대폰 알림이 오는지.
  원치 않으면 설정 카드 'AI 자동 매매' 체크 해제 + 2단계 코드 저장. 'KIS 키 사용 기록' 시각과 KIS 발급 알림 시각이 맞는지
- [ ] 대가 최근 매매·한국은행 캘린더 (2026-11-26) — pull 후 '투자 대가' 상세의 '13F 이후 최근 매매', '경제 캘린더'의 🇰🇷 금통위가 뜨는지. 한국은행 홈페이지 형식이 바뀌면
  캘린더 위에 '한국은행 금통위: …' 오류가 보임. ARK 매일 매매는 서버가 받은 날부터 하루씩 쌓여 처음 며칠은 비어 있음. 최근 공시 따라 사기는 표본이 작아 지금은 후보에 안 넣음
- [ ] **KIS 미국 모의 주문 실서버 미검증** (2026-11-26) — 가짜 KIS 서버로만 확인. 미국 탭에서 '다시 시작'으로 켠 뒤 잔고가 KIS 앱 해외 잔고와 같은지,
  미국 장중(한국 밤 11:30~)에 1주 주문으로 승인 → 접수 → 체결 → 자동 손절까지 확인 (TR·필드는 `docs/kis-mock-trading.md` 6번). 오류가 나면 잔고 칸·감사 로그 문구를 알려 주세요.
  하루 손실은 KIS 해외 잔고에 전날 총자산이 없어 그날 처음 본 총자산 기준. 환율은 안 다룸 (달러 그대로)
- [ ] 대가+AI 필터 검증은 최근 2년 공시뿐이라 표본이 작음(141건) — 지금은 미달이라 대가 종목은 판단 후보에 안 들어감. 개인만 순매수 감점은 수급이 쌓여야(약 한두 달) 판단 가능
- [ ] **투자 대가·가치주·수급 실서버 미검증** (2026-11-26) — pull 후 서버를 켜고 3~10분 뒤: '투자 대가' 화면에 33명이 뜨는지(처음은 티커 변환 5~10분),
  '가치주 찾기' 국내 표의 PER 이 증권사 앱과 비슷한지(최근 4분기 합 기준이라 앱의 '추정 PER' 과는 다름), '수급 동향' 에 쌍끌이 목록이 뜨는지(18:10 이후 확정치),
  '퀀트 점수' 요인 비중 줄에 가치·수익성·수급이 보이는지 ('쌓는 중' 이면 아직 비중 0). 상태: `/api/signals/status`, `/api/gurus` 의 `status`.
  13F 는 분기 말 기준·최대 45일 늦음, 따라 사기 검증은 최근 2년뿐이라 표본이 작음(지금은 시장보다 못해 점수 미반영). 네이버 분기 실적 API 는 비공식 — 형식이 바뀌면 '재무 표 형식이 예상과 다름'.
  SEC 는 연락처 없는 User-Agent 를 일부 막음(403) → `.env` 에 `SEC_USER_AGENT=영문이름 본인이메일` 권장 (2026-11-30: 403 이면 화면에 원인·해결 표시). 업종 차이(은행 PBR 등)는 보정 안 함
- [ ] **KIS 실시간 웹소켓 실서버 미검증** — 장중에 관심종목 카드에 '● 실시간' 이 뜨는지 확인. 안 뜨면 로그인 후 `/api/market/scheduler-status` 의 `kis_ws.last_error` (접속키·주소·방화벽 21000/31000 포트). 안 돼도 화면은 예전처럼 REST 가격
- [ ] **KIS 모의투자 주문 실서버 미검증** — 가짜 KIS 서버로만 확인. 처음 연결 후 화면 잔고가 KIS 앱과 같은지, 1주 주문 하나로 승인 → 접수 → 체결 확인 (TR: 주문 VTTC0012U/0011U(예전 0802U/0801U)·잔고 VTTC8434R·체결 VTTC0081R(8001R)·취소 VTTC0013U). 보유 20종목 이상이면 잔고 대조를 멈춤 · 국내만 (미국 모의 주문은 아직)
- [ ] **KIS 장중 감시·지정가·자동 손절 실서버 미검증** (2026-11-26) — 가짜 KIS 서버로만 확인. 장중에 화면 상태 줄이 '실시간 체결가 N' 인지(0 이고 REST 만이면 웹소켓 확인),
  승인한 매수가 '지정가 OOO원' 으로 나가 체결되는지, 접수된 매수를 취소하면 '취소'로 바뀌는지(안 바뀌면 체결 내역 `rmn_qty`·`cncl_cfrm_qty` 형식 확인), VI 때 '변동성 완화장치' 대기가 뜨는지.
  자동 손절은 서버가 켜져 있어야 동작 (서버가 꺼져 있으면 KIS 앱에서 직접 손절)
- [ ] **KIS 장중 AI 제안 실서버 미검증** (2026-11-26) — 장중 화면 '장중 AI 판단' 줄이 5분마다 '오늘 N번 · 마지막 HH:MM … (N초)' 로 바뀌는지 (첫 판단만 1~2분, 그 뒤 몇 초), 실패면 빨간 사유.
  장중 판단은 종가로 검증된 AI 의 근사라 덜 검증됨 — 몇 주 써 보고 장중 제안의 결과가 나쁘면 설정 '장중 AI 판단 간격'을 늘리거나 0 (끔)
- [ ] KIS 순위 API(거래량순위 `FHPST01710000`, 등락률순위 `FHPST01700000`) 파라미터 실서버 검증 필요 — 이제 실패하면 KIS 오류 메시지가 종목탐색 화면에 그대로 뜸
- [ ] KIS 종목마스터 파일 형식(국내 고정폭 227/221자, 미국 탭 구분) 실서버 파일로 검증 필요 — 형식이 다르면 시작 시 "종목마스터 형식이 예상과 다릅니다" 오류
- [ ] 미국 스크리너는 `yf.screen` 필요 → yfinance 0.2.54 이상 (`pip install -r requirements.txt` 가 버전 맞춰 설치)
- [x] ~~테마: 네이버 HTML 화면 방식이 폐지돼 0개~~ → 네이버 증권 모바일 API(JSON)로 변경, 실제 API 로 265개 확인
- [x] ~~테마 목록에 같은 테마가 여러 번 나옴 (네이버 페이지가 등락률 순이라 장중에 어긋남)~~ → 번호로 중복 제거 + 다시 훑기 (2026-11-23)
- [ ] 장기 보유 분석: KIS 월봉(FHKST03010100, 기간 M)·yfinance 월봉(period=max) 실서버 미검증 — pull 후 AI 추천 > 장기투자 추천에서 종목별 표·지수 카드 확인,
  "장기 분석 못한 종목" 이 많으면 원인 문구 확인. 국내는 배당 제외 주가 기준이라 배당주(은행·통신)는 실제보다 낮게 나옴. 후보가 지금 살아남은 유명 종목이라 생존 편향 있음
- [ ] 테마: 네이버 모바일 API 는 공식 공개 API 가 아니라 형식이 바뀔 수 있음 → "테마 목록을 읽지 못함" 오류로 표시. 상태: `/api/themes/status`
- [ ] 매집 탐지: 전 종목 스캔은 KIS 호출이 많음(약 5,000~7,500회/일) — 모의서버는 1시간 이상. 검증 적중률은 현재 상장 종목만이라(상장폐지 빠짐) 조금 좋게 나올 수 있음. 뉴스·공시 같은 급등 재료는 반영 안 함
- [ ] 챗봇은 키워드 규칙이라 표현이 많이 다르면 못 알아듣고 사용법을 보여줌 — 종목명은 정확히(삼성전자, NVDA) 쓰는 게 확실
- [ ] 화면에 먼저 보이는 값은 이전에 받은 값일 수 있음 — 각 화면의 "HH:MM 기준" 시각 확인 (화면을 열면 바로 새로 받아 바꿔 끼움). 서버를 막 켰거나 24시간 넘게 안 열었으면 처음 한 번은 기다림
- [x] ~~국내 AI 추천 첫 로딩 10~20초~~ → 14분마다 백그라운드 미리 계산 (서버 켠 직후 1분 정도만 대기 가능)
- [x] ~~예측은 화면을 열었을 때만 기록됨~~ → 장 마감 후·장 시작 전 자동 기록 (서버가 그 시간에 켜져 있어야 함)
- [x] ~~"하락 우려 해소" 를 악재로 셈~~ → 문구 먼저 판단 (2026-11-20). 키워드 기반이라 정확도 한계는 남음
- [x] ~~네이버 금융 종목뉴스 페이지 410 폐지로 뉴스 조회 실패~~ → 네이버 증권 모바일 API + Google 뉴스 RSS
- [ ] 국내 종목 해외 기사: Yahoo 영문명·종목 뉴스, Google 뉴스 영문 검색은 실서버 미검증. Yahoo 가 막히면 영문명을 못 받아 Google 검색도 안 됨 → 뉴스 요인 미반영 (근거에 사유 표시). 신뢰 매체·언론사 목록은 `news.py` 의 `TRUSTED_FOREIGN`·`TRUSTED_KR` 만 고치면 됨
- [ ] 네이버 증권 모바일 API·Google 뉴스 RSS 는 비공식 — 형식이 바뀌면 "뉴스 조회 실패 — 중립" 표시 (실서버 미검증)
- [ ] FRED·Finnhub·DART 응답은 공식 문서 형식 기준으로 작성, 실제 키로 미검증 — `/api/market/extras-status` 로 확인
- [x] ~~Finnhub 수집 중 표시가 재시작마다 반복~~ → 수집 결과 파일 저장. 처음 설치 후 한 번만 몇 분 "수집 중" 
- [ ] 추천 매입가는 기술적 지지선 기반 참고값 — 실제 체결 보장 아님
- [ ] 백테스트는 가격·거래량·지수 데이터만 사용(뉴스·외부 데이터는 과거 기록 없음) → 실제 예측과 적중률이 다를 수 있음. 일봉은 수정주가라 과거 액면분할 등은 현재 기준으로 보정된 값
- [ ] KIS 초당 호출 제한은 **앱키 단위** — 회사 PC와 집 PC에서 같은 키로 동시에 켜 두면 호출 수가 합쳐져 EGW00201 이 더 자주 남 (한쪽만 켜기)
- [x] ~~SECRET_KEY 예시값이면 첫 실행 시 한 번 로그아웃~~ (지난 업데이트 한정, 해당 없음)
- [ ] **미국 프리·애프터마켓 가격(Yahoo 5분봉) 실서버 미검증** — pull 후 한국시간 06:00~10:00(서머타임 05:00~09:00) 애프터마켓 / 18:00~23:30 프리마켓에 관심종목 미국 탭에 '애프터마켓'·'프리마켓' 배지가 뜨고 증권사 앱 시간외 가격과 비슷한지 확인. 실패하면 배지 자리에 '⚠ 조회 실패'
- [ ] 장 운영 시간(장중 판단)은 정규장 기준 (국내 09:00~15:30, 미국 09:30~16:00 현지) — 미국 시간외는 가격 표시·사이드바 표시만 (예측·모의투자는 정규장 기준). 새해 첫 거래일 10시 개장은 반영, **수능일 개장 지연은 미반영**(날짜가 매년 달라 자동 계산 불가)
- [ ] Docker: Windows 폴더 연결은 파일 감지를 폴링으로 해서 코드 수정 반영이 1초 정도 늦고 CPU 를 조금 더 씀
- [ ] Docker: 패키지 버전은 requirements.txt 범위 안에서 빌드 시점 최신 — 회사 PC(일반 실행)와 pandas 등 버전이 다를 수 있음
- [x] ~~예측 확률 모델은 규칙 기반~~ → 학습 모델 추가 (백테스트에서 이길 때만 사용)
- [ ] 학습 모델은 실데이터로 아직 미검증 — 실제로 규칙보다 나을지는 PC에서 백테스트를 돌려 "예측 방식별 적중률" 로 확인. 하루 단위 주가 방향은 원래 맞히기 어려워 실데이터에선 우연 수준을 못 넘어 미채택될 수 있음 (그 경우 기존 규칙 그대로)
- [ ] 국내 '간밤 미국장 반영' 예측은 08:20~08:58 에 서버가 켜져 있어야 자동 기록됨 (꺼져 있으면 전날 저녁 예측이 채점됨)
- [ ] 뉴스·외부 데이터 보정폭(±2~3%p)은 과거 데이터가 없어 검증 안 된 값
- [ ] 클라우드: Oracle 은 7일간 CPU(p95)·네트워크·메모리(A1만) **모두** 20% 미만이면 VM 회수 → VM 을 1 OCPU/2GB 로 작게 만들어 평소 메모리 사용률(약 35~45%)로 유휴 조건을 피함 (CPU 꼼수 불필요). 일주일 뒤 콘솔 Metrics 의 Memory Utilization 확인 필요. 실제 Oracle VM 에서 미검증(ARM 이미지 빌드 포함)
- [ ] Oracle VM 자동 재시도(PC Docker): 실제 Oracle API 키로 미검증 — "Oracle 로그인(API 키) 실패" 가 뜨면 오류 문구와 `.oci\\config` 의 `key_file=~/.oci/oci_api_key.pem`·`region` 확인. Windows 에서 마운트한 키 파일 권한 경고는 `OCI_CLI_SUPPRESS_FILE_PERMISSIONS_WARNING` 으로 끔
- [ ] 클라우드: 2026-11 무료 가입 목록에 한국 리전이 없음 → 일본 오사카(우선)·도쿄 리전 사용. **해외 IP 에서 KIS API 호출은 미검증** — 설치 직후 setup-cloud.md 의 KIS 확인 명령으로 확인
- [ ] 백테스트가 국내 종목마다 KIS 일봉 800개(호출 8~10회)를 받음 → 1년으로 늘린 뒤 첫 실행은 예전보다 오래 걸림(실서버 5~10분 예상, 이후는 새 날짜만 계산). 실서버 미검증
- [ ] 미국 종목: 현재가는 KIS 해외 현재가(2026-11-25~, 실서버 미검증 — 무료 계정이면 지연 시세일 수 있음), 일봉·지수·대시보드 빅테크/ETF 는 yfinance (장중 15분 지연 가능). KIS 실패 종목은 'Yahoo·지연 가능' 표시
- [ ] 퀀트 점수: 실데이터 미검증 — pull 후 서버 시작 2분 뒤 전 종목 스캔(실서버 약 10분)이 끝나면 '퀀트 점수' 화면의 검증 표에서
  **80~100 구간이 50%보다 꾸준히 높은지** 며칠 확인 (50% 근처면 이 요인들이 지금 시장에서 안 맞는다는 뜻 — 점수를 참고만).
  일봉 200개라 RS 는 12개월이 아니라 1·3·6개월, 검증 기간 약 1~2개월로 짧음. 미국 종목은 전 종목 스캔이 없어 퀀트 점수 없음. 업종 안 비교·재무(가치·성장·수익성) 요인은 아직 없음
- [ ] 시장 상태: Yahoo 지수 일봉(5년) 실서버 미검증 — 코스피·코스닥 Yahoo 거래량이 0 이면 분산일 표시 안 됨. Yahoo 가 하루 늦으면 '최신 아님' 표시
- [ ] 메일 발송(네이버 SMTP) 실서버 미검증 — `.env` 에 SMTP_* 를 넣고 회원가입 '인증 코드 받기'로 확인. "메일 계정 로그인 실패"면 네이버 'SMTP 사용' 설정·애플리케이션 비밀번호 확인,
  Oracle 에서 465 가 막히면 `SMTP_PORT=587`. 메일이 스팸함으로 갈 수 있음
- [x] ~~회원가입이 열려 있음(이메일 인증만)~~ → 관리자가 만든 초대 코드가 있어야 가입 (2026-11-25). 초대한 사람도 내 KIS 키·호출 한도를 같이 씀
- [ ] 2단계 인증 필수로 바뀌기 전 만든 계정은 첫 로그인 때 등록 — **업데이트 직후 바로 등록**할 것 (등록 전에는 비밀번호를 아는 사람이 먼저 등록해 버릴 수 있는 틈).
  예전 '누구나 가입' 때 만든 모르는 계정이 있으면 마이페이지 → 관리자 → 회원 목록에서 차단. 관리자가 없던 DB 는 가장 먼저 만든 계정이 관리자가 됨 — 다르면 `create_admin.py --admin <아이디>`
- [ ] 기존 계정은 이메일·휴대폰이 없음 → 마이페이지에서 둘 중 하나를 인증해 둬야 '비밀번호 찾기'를 쓸 수 있음 (상단 바 이름 옆 노란 점)
- [ ] 휴대폰 문자(솔라피) 실서버 미검증 — 솔라피 가입·충전·**발신번호 등록** 후 `.env` 에 SMS_* 를 넣고 회원가입 '휴대폰으로 인증'으로 확인.
  "문자 접수 실패"면 SMS_FROM 이 솔라피에 등록한 번호인지·잔액, "계정 인증 실패"면 키 확인. 휴대폰 가입은 '문자 받을 수 있는 번호'만 확인하며 실명 본인확인(PASS·NICE)은 아님
- [ ] 로그인 기록은 이번 업데이트 이후부터 쌓임. IP 는 클라우드에선 Caddy 가 넘긴 실제 IP, PC 직접 실행은 127.0.0.1
- [ ] 미국 주간거래 가격(KIS HHDFS00000300, EXCD=BAQ/BAY/BAA): **실서버 미검증** — pull 후 한국 10:00~18:00 에 관심종목 미국 탭에서
  `주간거래 $가격` 이 토스와 비슷한지 확인. "주간거래 ⚠ 조회 실패" 가 뜨면 마우스를 올려 KIS 오류 문구 확인 (모의서버 `KIS_IS_REAL=false` 는 주간거래 시세를 안 줄 수 있음).
  주간거래 휴장(블루오션 사정)은 KIS 가 체결 없음으로 주면 표시 안 됨. 시간은 '조회 시각'(KIS 응답에 체결 시각 없음)
- [x] ~~경제 캘린더 실제·이전 값이 '-' 로만 보임 (업데이트 전 저장본이 1시간 동안 그대로)~~ → 저장본은 화면을 열면 항상 새로 받음 (2026-11-23)
- [x] ~~AI 챗봇은 Claude API 유료·미검증~~ → 규칙 기반 챗봇으로 교체 (2026-11-23, 외부 API·과금 없음)
- [x] ~~챗봇 답변 10~60초 대기~~ → 규칙 기반이라 캐시된 데이터면 수 ms
- [ ] KIS 투자자(FHKST01010900) 응답 필드(stck_bsop_date·frgn_ntby_qty·orgn_ntby_qty·prsn_ntby_qty) 실서버 미검증 — `/api/market/scheduler-status` 의 flows.errors 확인
- [ ] 수급 모델은 데이터가 2~3개월 쌓일 때까지 학습 안 됨. 서버가 18:10~18:50 에 꺼져 있던 날은 다음 백테스트(또는 다음 날 수집) 때 최근 30일 범위 안이면 채워짐
- [ ] 한국은행 금통위 일정은 무료 공식 데이터 출처가 없어 이벤트 경고에 없음
- [ ] KIS 멀티종목 시세(FHKST11300006) 응답 필드(inter_shrn_iscd·inter2_prpr·prdy_ctrt) 실서버 미검증 — 안 맞으면 로그 `[quote] 멀티종목 시세 실패` 후 종목별 조회로 동작(느리지만 정상)
- [ ] FRED 발표 일정의 release_name 비교 실서버 미검증 — 이름이 다르면 그 지표만 안 보임
- [x] ~~경제 캘린더·이벤트 경고에 FOMC 가 매일 나옴 (FRED 의 FOMC 항목은 매일 갱신 데이터)~~ → 연준 공식 일정 페이지로 변경 (2026-11-23)
- [ ] FOMC 일정은 연준 웹페이지 HTML 을 읽음 — 형식이 바뀌면 캘린더에 "FOMC 일정(연준): 회의 날짜를 찾지 못함" 표시. FRED 키로 경제 캘린더 전체를 실서버에서 확인 필요 (pull 후 `/calendar` 에서 FOMC 가 12-09 하루만 나오는지)
- [x] ~~경제 캘린더 발표치가 비어 있음~~ → FRED 실제 발표값·이전·변화·해설 (2026-11-23). 예상치(컨센서스)는 무료 공식 출처가 없어 빼기로 함 (Finnhub 는 유료 403 확인)
- [ ] 경제 캘린더 발표값: FRED 발표일 기준(vintage) 조회 실서버 미검증 — pull 후 `/calendar` 최근 발표에 실제·이전 값이 나오는지, "아직 반영 전"만 계속 나오면 알려 주세요.
  미시간대 소비자심리(UMCSENT)는 FRED 에 늦게 올라올 수 있어 값 없음이 나올 수 있음
- [ ] KIS 업종 현재지수(FHPUP02100000) 응답 필드(bstp_nmix_prpr 등) 실서버 미검증 — 대시보드 코스피 카드가 "조회 실패"면 원인 메시지 확인
- [ ] 대시보드 해외 지수(다우·S&P·나스닥·SOX·VIX 등)는 여전히 Yahoo — 날짜가 늦으면 카드에 "⚠ 최신 아님" 표시
- [x] ~~미국 PER/PBR 0 표시~~ → KIS 해외주식 현재가상세. **응답 필드(perx·pbrx) 실서버 미검증** — 안 나오면 로그 `[quote] ... PER/PBR 조회 실패` 확인
- [x] ~~투자종목 합계 KR(₩)+US($) 환율 없이 합산~~ → 통화별 분리 + 원화 환산 총합
- [x] ~~단기 추천 KOSDAQ fallback 동기 호출~~ → 국내는 KIS로 조회해서 해당 없음
- [x] ~~국내 추천 가격이 yfinance 종가~~ → KIS 실시간
- [x] ~~국내 PER/PBR 0 고정~~ → KIS 값 사용
- [x] ~~AI 모의투자 과거 시뮬레이션 "database is locked" (첫 1년 백테스트 저장과 겹칠 때)~~ → 나눠 저장 + 대기 30초 + 재시도 (2026-11-25)
- [ ] 보안 기능 실서버 미검증: 유출 비밀번호 확인(api.pwnedpasswords.com — 서버에서 막히면 로그 `[pwned] ... 확인 실패 (건너뜀)` 이고 기능만 꺼진 채 동작),
  새 IP·계정 잠금 알림 메일(SMTP 설정·이메일 인증 필요), 우분투 VM 의 unattended-upgrades·SSH 점검 단계. IP 차단 기록은 메모리라 서버를 다시 켜면 풀림 (계정 잠금은 2026-11-25 부터 DB 에 남음)
- [ ] AI 모의투자 개선 옵션(학습형 가중치·추세 필터)은 무작위 가짜 데이터로만 돌려 봄 — 실제 데이터에서 나은지는 과거 시뮬레이션의 '개선 옵션 효과' 표로
  국내·미국, 3개월·1년·2년을 몇 번 비교해 확인. 기본 방식이 계속 낫다면 설정에서 끄기. 추세 필터는 하락장에서 거래가 크게 줄어듦
- [ ] AI 모의투자 실서버 미검증 — pull 후 'AI 모의투자 > 과거 시뮬레이션'에서 국내·미국 1년을 돌려 보고 "일봉 못 받은 종목" 경고·지수 비교가 정상인지,
  '실시간 모의투자' 계좌를 만들어 다음 개장 1분 뒤 대기 주문이 체결되는지(판단 기록에 '체결') 확인. 서버가 꺼져 있던 시간의 체결·손절은 하지 않음(켜진 뒤 다음 시점에)
- [ ] AI 모의투자 한계: 과거 시뮬레이션은 현재 상장된 AI 추천 후보(유명 대형주)만이라 생존 편향이 있음 — 실제보다 좋게 나올 수 있음. 뉴스·공시·학습 모델은 과거 시뮬레이션에 없음
  (학습 모델은 최근 2년으로 학습돼 과거에 쓰면 미래를 본 셈). 체결은 시가·현재가 + 슬리피지 0.05% 가정이라 실제 호가·거래 정지·상하한가는 반영 안 됨. 국내 거래세 0.20% 가정
- [ ] AI 모의투자 실시간 체결가: 국내 KIS 현재가(실시간 웹소켓 값 우선), 미국 KIS 해외 현재가 (KIS 실패 종목만 yfinance 1분봉 — 최대 15분 지연)
- [x] ~~경제 캘린더 "발표값 조회 실패 — HTTP 400 (realtime_start can not be after today)"~~ → 미국(FRED) 날짜 기준으로 판단 (2026-11-25)
- [ ] AI 매도 판단·물타기(2026-11-27): 과거 시뮬레이션 10개 기간 중 8개에서 더 나빠 **기본 꺼짐**. 켜면 KIS 실제 모의투자 계좌에서 손절 보류·익절 보류 알림·물타기 제안이 오는지 확인 (실서버 미검증)
- [ ] AI 모의투자 기존 방식이 실데이터 과거 시뮬레이션(2023.6~2026.11)에서 지수보다 크게 못함 (미국 −47% vs S&P500 +70%, 국내 +9% vs 코스피 +85%, Yahoo 일봉·고정 후보·뉴스/학습 모델 없음).
  미국은 매매 횟수가 많아 수수료 영향이 큼 → 매수 기준·최대 보유일·수수료 가정을 다시 검토할 것
- [ ] (2026-12-01 점검) 상승확률은 보유 기간(10~20일) 순위에 정보가 없는데(IC ≈ 0) 비중 45%·매수 조건 55%↑·매도 40%↓ 에 쓰임. 빼거나 조건을 끈 변형이
  과거 시뮬레이션에서 일관되게 낫지 않아 그대로 둠. 미국은 학습 모델 미채택이라 규칙 점수 확률(동전 던지기 수준). 다음 후보: 매매 규칙(시장 상태 비중·손절·보유일) 재검토,
  서버의 `quant_hist.pkl`(전 종목 퀀트 과거 기록)로 '퀀트 중심' 변형을 같은 방식으로 시뮬레이션 — 로컬에는 그 파일이 없어 이번엔 못 함 (실서버 미검증)
- [ ] (2026-12-01 매매 규칙 점검) 지금 규칙(손절 7%·목표 15%·20일·55%/40% 확률 조건)은 2년 +21%/+16% 로 똑같이 들고 있기(+100%/+88%)에 크게 못 미침.
  '상위 10종목 20거래일 교체, 손절·목표·확률 조건 없음, 시장 상태 비중 제한 유지' 가 +70.8%/+79.8% — 바꾸려면 사용자 결정 필요
  (손절이 없어지고 KIS 자동 손절과 연결, MIN_PROB·SELL_PROB 가 코드 상수라 설정 화면으로 못 바꿈). 미국 규칙 점수 방식도 반기 평균 −12% 로 나쁨.
- [ ] (2026-12-01) 미국 USC 모델: 서버의 하루 1회 백테스트에서 채택되는지(`GET /api/predictions/review` → `model.USC.adopted`), 미국 AI 모의투자·KIS 미국 판단 메모의 확률이
  바뀌는지 확인 (실서버 미검증). 기준을 약간 넘는 수준(50.7% vs 50.5%)이라 날에 따라 꺼질 수 있음 — 꺼지면 규칙 점수로 자동 복귀

## 다음 할 일 후보

- [x] ~~예측 검증 결과로 지표 가중치 조정 (적중률 낮은 요인 비중 축소)~~ → `factor_weights.py` (2026-11-25)
- [x] ~~KIS 실시간 웹소켓으로 현재가 수신 (지금은 15초 폴링)~~ → `kis_ws.py` 국내 실시간 체결가 (2026-11-25, 미국은 아직 REST·yfinance)
- [x] ~~미국 시세도 KIS 해외시세로 전환 검토~~ → 현재가만 KIS (2026-11-25). 일봉·지수는 Yahoo 유지 (여러 종목·수년 치를 한 번에, KIS 호출 한도 아낌)
- Electron 데스크탑 래퍼
