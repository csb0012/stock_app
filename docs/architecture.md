# 코드 구조 (백엔드 모듈 · 데이터 흐름 · 프론트엔드)

<!-- CLAUDE.md 에서 옮긴 내용 (2026-12-01 — CLAUDE.md 를 짧게: 매 작업에 필요한 규칙만 CLAUDE.md 에) -->

설계 원칙(오류 처리·지표값·종목코드·속도)과 작업 규칙은 [CLAUDE.md](../CLAUDE.md).

### 백엔드 (`backend/app/`)

```
core/
  bg.py          — spawn(coro): 뒤에서 도는 작업 시작 + 끝날 때까지 참조 보관 (asyncio 가 참조 없는 작업을 지울 수 있음 — 알림 메일·다시 계산 요청에 씀)
  swr.py         — SWRCache: 기존 값을 바로 주고 뒤에서 갱신(stale-while-revalidate), 동시 요청 1회 실행. 응답에 updated_at·refreshing·refresh_error
                   fresh_for(값) 로 값마다 신선 기간 조절 (경제 캘린더: 일정·발표값 일시 실패면 5분)
  config.py      — Pydantic Settings (backend/.env 절대경로로 읽음, KIS 키 필수 검증, .env 의 모르는 값은 무시)
  database.py    — async SQLAlchemy + aiosqlite (backend/stock_app.db); init_db()가 새 컬럼 자동 ALTER
                   DB_TIMEOUT=30초 (다른 연결이 쓰는 중이면 기다리는 한도). 큰 저장은 나눠 commit (백테스트 SAVE_CHUNK=300) — 한 번에 하면 그동안 잠겨 'database is locked'
  security.py    — bcrypt 해싱, JWT 생성/검증, pyotp TOTP, totp_step(코드의 30초 칸 번호 — 재사용 방지용, _now 로 테스트 시각 고정)
models/
  user.py        — User (username, hashed_password, totp_secret, totp_enabled, email·email_verified, phone·phone_verified, nickname,
                   password_changed_at, session_epoch(모든 기기 로그아웃), totp_last_step(쓴 2단계 코드), password_leaked(유출 비밀번호 경고),
                   is_admin(관리자 — 관리자가 없으면 init_db 가 가장 작은 id 를 관리자로), invited_by, locked_until(계정 잠금, DB 에 남아 재시작해도 유지))
                   Invite (invites: 초대 코드 HMAC 해시·끝 4글자·메모·만료·사용자·취소)
                   EmailCode (email_codes: 6자리 코드 — 받는 곳 = 이메일 또는 휴대폰 번호, HMAC 해시만 저장, 10분, 5번 틀리면 무효)
                   AccountEvent (account_events: 로그인·실패·비밀번호/연락처 변경 등 활동 기록, 사용자당 최근 100개)
  watchlist.py   — WatchlistItem (symbol, market, name, memo, target_price)
  portfolio.py   — PortfolioItem (symbol, market, name, quantity, avg_price)
  prediction.py  — PredictionLog (실제 예측, 종목·대상일별 + 채점 결과·틀린 이유) / BacktestLog (prediction_backtest, 같은 컬럼)
  flow.py        — InvestorFlow (investor_flow: 종목·날짜별 외국인·기관·개인 순매수 수량 — 추천·관심 종목 + 거래대금 1억↑ 국내 전 종목)
  kis.py         — KIS 모의투자 주문 (국내·미국 — 주문·로그에 market 칸, 예전 행은 init_db 가 KR 로 채움): KisTrade (kis_trade 시장별 1행 — id 1 국내, id 2 미국: 정지 여부·한도·매매 규칙·state JSON(expected 앱 기록 보유 수량·meta 손절/목표/보유일·log·day_start)) /
                   KisOrder (kis_orders: 제안 1건 → 승인 → 주문 → 체결, source ai/exit(목표가 제안)/stop(자동 손절), limit_price(지정가)·cancel_req(취소 요청 시각), 상태 proposed/approved/submitting/submitted/filled/partial/unfilled/unknown/rejected/expired/cancelled/blocked/failed) /
                   KisLog (kis_log: 감사 로그 — 지우지 않음)
  paper.py       — AI 모의투자: PaperSim (paper_sim: 과거 시뮬레이션 결과 JSON) / PaperAccount (paper_account: 실시간 계좌, 보유·대기 주문·판단 기록은 state JSON) /
                   PaperTrade (체결) / PaperEquity (거래일 종가 기준 자산 + 지수 종가)
services/
  kis_api.py     — KISClient: 토큰 캐시, 초당 호출 제한, rt_cd 오류 → KISError. 네트워크 오류(httpx)는 KISConnectionError(이유 문구 + maybe_sent:
                   연결 자체 실패면 False, 보낸 뒤 응답 시간 초과·끊김이면 True — 주문이면 '결과 모름' 처리)
                   국내 현재가·일봉(get_kr_chart, 오름차순)·월봉(get_kr_monthly, 장기 분석용)·거래량/등락률 순위(KOSPI+KOSDAQ 합산)
                   미국 주간거래 현재가 get_us_daytime_price (해외 현재가 HHDFS00000300, EXCD 를 NAS/NYS/AMS → BAQ/BAY/BAA 로)
  kis_order.py   — KIS 모의투자 서버 주문 API (국내): order(price 있으면 지정가 ORD_DVSN 00, 없으면 시장가)·tick_size/tick_up(호가 단위)·cancel·balance(잔고·D+2 예수금·전날 총자산)·executions(일별 체결, cancel_qty).
                   미국(해외주식 모의투자): us_order(지정가만 — 모의 서버는 해외 시장가 없음, OVRS_EXCG_CD NASD/NYSE/AMEX)·us_cancel·us_balance(잔고 VTTS3012R 거래소별 + 매수가능금액 VTTS3007R → 국내와 같은 모양, prev_total 0)·
                   us_executions(VTTS3035R, 취소 줄은 원주문에 합침, '거부' 표시)·us_tick_up/down($0.01).
                   **모의투자 서버 주소가 아니면 거부**(_guard). 키 = KIS_MOCK_*(없고 KIS_IS_REAL=false 면 시세용 키), 토큰 backend/.kis_mock_token.json.
                   TR 은 새 번호 → '없는 TR' 응답일 때만 예전 번호 (주문은 그 외 오류면 다시 안 보냄). KISClient 를 키·주소를 받아 따로 만듦
  kis_trade.py   — KIS 모의투자 주문 운영 (AI 제안 → 관리자 2단계 승인 → 장중 조건 맞으면 주문, 위험 줄이는 일은 자동 — 사용자 결정 2026-11-26).
                   **국내·미국 같은 코드** (미국 추가: 사용자 결정 2026-11-26): mk() = 지금 시장 (ContextVar, `with market("US"):`), _local() = 현지 시각,
                   _g(이름) = 시장별 상태 dict(국내는 예전 모듈 변수 그대로), _mine() = 그 시장 주문만, _bk_* = 시장별 KIS 주문 API, _m() = 원/달러 표시,
                   한도는 같은 키(max_order_krw 등)에 미국은 달러 뜻(LIMITS_US). 미국은 처음 꺼짐(US_OFF — '다시 시작' 2단계 코드로 켬), 매도는 현재가 −1% 지정가(US_SELL_SLIP),
                   가격 = KIS 해외 현재가 15초(_us_prices, Yahoo 대체 안 함), 지수 = SPY·QQQ. loop() 가 5초마다 국내 → (켜져 있으면) 미국 _cycle:
                   propose(장 마감 15분 뒤, papertrade.analyze_live 로 KIS 실제 잔고를 놓고 판단, 이전 제안 만료, 다음 거래일 15:30 까지 유효) ·
                   propose_intraday(장중 AI 제안 — 사용자 결정 2026-11-26: 09:30~15:00 intraday_every_min(기본 5)분마다 schedule_intraday 가 뒤에서(감시 안 멈춤),
                     analyze_live(intraday=True) = 지난 일봉·학습형 비중·지수는 하루 한 번(papertrade._intra), 판단마다 현재가로 오늘 봉만 고침·거래량 하루치 환산(project_today)
                     → 새 매수만 source='intraday', 자동 판단은 두 번 연속 통과(state intraday.seen, 간격×2.5 안)한 종목만 · 손으로 누르면 바로 · 제안 없으면 기록·감사 로그 안 남김,
                     보유·직전 장 마감 뒤 제안·주문 종목·오늘 +허용%↑/−허용×2%↓(intraday_chase) 제외, 승인 대기 매수는 산 것으로(현금·자리), 오늘 15:30 까지. 판단은 잠금 밖) ·
                   watch(장중 5초, loop 안): _fetch_prices(kis_ws 실시간 체결가 → 없으면 REST 멀티종목 15초, 못 받은 종목은 판단 안 함)·_hist(10분 가격) →
                     check_exits(prices) 손절가 이하 = 승인 없이 source='stop' 시장가 매도(긴급 정지 중엔 안 함, 손실 한도 정지 중엔 함 — _stops_ok, 2분 뒤 재시도·하루 3번) / 목표가 = 매도 제안 ·
                     shock_reason(제안가 −허용×2% · 10분 안 −fast_drop%) → 승인 대기·조건 대기 _auto_cancel, 접수된 매수 cancel_sent(why) ·
                     buy_wait_reason(개장 5분·제안가 +허용%·지수 _index_change −index_drop%) → 기다림(_set_wait, 메모) 아니면 submit(auto) ·
                   approve(조건부 UPDATE 로 한 번만, 장중이면 바로 submit) ·
                   submit(직전 확인: 정지·기한·장 시간(09:01~15:20, 매수 09:05~)·하루 횟수(손절 제외)·같은 종목 중복·하루 손실(넘으면 _halt)·잔고 대조(다르면 매수 안 함)·
                   매수는 _quote(REST 현재가 + VI·거래 정지) → 급변이면 취소 / VI·비쌈·지수면 기다림(_wait, 30초 뒤 다시) → 지정가 tick_up(현재가×(1+limit_slip%))·1회 한도 →
                   'submitting' 먼저 저장 후 KIS 주문, 보낸 뒤 응답을 못 받으면 unknown(같은 종목 그날 다시 안 보냄)) ·
                   cancel_sent(취소 전 체결 반영 → KIS 취소 → cancel_req, 체결 내역에 반영되면 cancelled/partial) ·
                   AI 매도 판단(params.ai_exit)이면 check_exits 가 pe.live_exit 로 손절 보류(stop_hold)·익절 보류(ride, meta 손절·목표 올림) — 감사 로그·푸시, 강제 손절은 자동 매도 ·
                   propose 가 decide 의 ai_hold 를 meta 에 저장 · 물타기 제안 source='add'(장중 AI 제안은 물타기 안 함) ·
                   refresh_fills(체결 내역 → expected/meta, _sync_fills — 화면 대조·매수 직전 대조 전에 먼저 반영, 기준 맞추기 땐 apply=False 로 '반영됨'만 표시해 두 번 안 더함 · 주문번호는 odno_key 로 앞 0 무시(미국 체결 내역은 앞 0 없음) · '결과 모름' 주문은 3일 동안 10분마다(매수 직전엔 바로) 다시 찾아 잔고 차이로 설명될 때만 기록) · halt(긴급 정지, 코드 없이)·resume·rebaseline·set_config ·
                   _limits(row) = 저장된 한도 + 새 항목 기본값 · loop(5초 watch + 1분 tick, 재시작 때 submitting → unknown). 모든 일은 audit() 로 kis_log. 새 제안·정지는 관리자 이메일로 알림
  us_daytime.py  — 미국 정규장 밖 가격 → 행의 daytime{label,price,base,change_rate,time} (label 주간거래/프리마켓/애프터마켓, 시간대는 겹치지 않음):
                   주간거래(한국 10:00~18:00, 서머타임 ~17:00 · 블루오션) = KIS, 종목별 30초 캐시 /
                   프리마켓(04:00~09:30 ET)·애프터마켓(16:00~20:00 ET, market_calendar.us_ext_session) = Yahoo 5분봉 prepost 의 오늘 그 시간대 마지막 체결,
                   행의 현재가(KIS 정규장 종가) 대비 등락률, 60초 캐시, 빈 응답·봉 없는 종목은 error (KIS 해외 현재가는 정규장 가격만 줘서).
                   attach(rows, extended) 가 **새 목록** 반환 (캐시된 원본 안 바꿈). 표시 전용 — 예측 확률·매입가 계산엔 안 씀.
                   관심종목·투자종목·AI 추천·종목 조회 응답에 붙음. attach_screener = 종목탐색 미국 표(Yahoo 스크리너 시세의 pre/postMarketPrice, 없으면 앞 30종목만 5분봉). 대시보드 빅테크/ETF 는 주간거래만(extended=False — 시간외는 market_data 의 ext). 화면(Dashboard usNow)은 주간거래 > 종가 뒤 시간외 > 정규장 중 하나만 '현재가'로
  invites.py     — 초대 코드: 헷갈리는 글자 뺀 12글자(XXXX-XXXX-XXXX, 약 60비트), HMAC(SECRET_KEY) 해시만 저장, 1회용·기본 3일(1~14)·관리자당 사용 가능 10개,
                   consume = 조건부 UPDATE (같은 코드 동시 가입은 한 명만)
  pwned.py       — 유출 비밀번호 확인 (Have I Been Pwned range API, SHA-1 앞 5글자만 전송 + Add-Padding, 앞자리 캐시). 확인 못 하면 None(막지 않음)
  factor_weights.py — 예측 검증 결과로 지표 비중 조정: 백테스트 기록의 RSI·MACD·볼린저·이평 점수로 지표별 적중률(상승·하락 신호 적중률 평균) → 51%↑ 1배 / 46%↓ 0.3배 (줄이기만, 신호 150건↑),
                   walk-forward(그 날짜 전 결과만으로 비중) 방향 적중률이 원래보다 0.3%p↑ 일 때만 채택 → live(market) 를 quote.analyze_candles 가 predict_next_day(weights=) 로.
                   백테스트·과거 시뮬레이션엔 안 씀(미래 데이터). backtest.run 끝에 recompute → app/data/factor_weights.json. 학습 모델이 쓰이면 모델 우선(모델 입력은 원래 비중)
  kis_ws.py      — KIS 실시간 체결가 웹소켓 (국내 H0STCNT0): 장 시간(08:55~15:35)·보는 종목이 있을 때만 연결, want()=구독 목록(2분 TTL·최대 40), get()=10초 안 값,
                   접속키 /oauth2/Approval, PINGPONG 되돌림, 끊기면 5~60초 뒤 재연결. quote.live_prices 가 5초 안 값이 있으면 REST 안 부름. status() → scheduler-status 의 kis_ws
  notify.py      — 휴대폰 푸시 (ntfy): send(제목·내용·우선순위·태그·click, JSON 으로 POST — 한글 제목), send_bg(뒤에서, 실패해도 계속), status()(주제 이름 없이 켜짐·서버·link·마지막 결과).
                   app_url(path) = 사이트 주소(NTFY_CLICK_URL 의 scheme+host → 없으면 https://DOMAIN) + path — click 이 '/…' 면 이걸로. kis_trade._push(order_id=) → /kis?order=번호.
                   kis_trade 가 씀: 제안·정지 = 푸시+메일(_alert_admins), 체결·막힘·거부·결과 모름 = 푸시만(_push). 테스트는 conftest 가 NTFY_TOPIC 을 비움
  mailer.py      — SMTP 메일 발송 (465 = SSL, 그 외 STARTTLS). 설정 없으면 MailError(보낸 척 안 함), 오류 문구에 비밀번호 안 넣음
  sms.py         — 휴대폰 문자 발송 (솔라피 /messages/v4/send-many/detail, HMAC-SHA256 서명). 설정 없으면 SmsError, 하루 SMS_DAILY_LIMIT 건
  email_codes.py — 인증 코드 발급·확인 (이메일·문자 공통): 같은 받는 곳·용도 60초 재발송 제한, IP 당 1시간 10통, 용도 signup/reset/change/phone,
                   normalize_phone (010-1234-5678·+82 → 01012345678)
  stock_master.py— KIS 공식 종목마스터(국내 mst + 미국 cod) 다운로드·캐시·검색·코드 검증
  quote.py       — 공통 시세+분석: 국내는 KIS, 미국 일봉은 yfinance 배치(60초 캐시), 실시간 현재가 패치(국내는 웹소켓 → 멀티종목 시세 30개씩,
                   미국은 us_live_prices = KIS 해외 현재가(정규장 실서버 10초·모의 60초·장 밖 10분 캐시), KIS 실패 종목만 yfinance 1분봉 + source 'Yahoo (KIS 실패)'),
                   analyze_items(관심·투자종목)는 미국 현재가를 KIS 로 받아 오늘 봉에 반영(price_source),
                   analyze_candles 결과 메모(입력 같으면 재계산 안 함), 미국 PER/PBR(KIS 해외 상세), USD/KRW 환율
  news.py        — 종목 뉴스 + 문구·키워드 기반 호재/악재 분위기. 국내 종목: 해외 영문 기사(Yahoo .KS 뉴스 + Google 뉴스 영문,
                   TRUSTED_FOREIGN 매체만, 30분 캐시)만 확률 반영(weight_source="foreign") / 국내 기사(네이버 → Google 한국어,
                   TRUSTED_KR 언론사만)는 보여주기만(weighted=False). 영문 회사명 app/data/kr_en_names.json. 미국: yfinance (10분 캐시)
  extras.py      — 외부 데이터 요인: FRED 거시환경 / Finnhub 애널리스트·실적(미국) / DART 공시(국내).
                   호출 제한 때문에 백그라운드 큐(worker)로 수집, get_extra() 는 기다리지 않고 캐시값 또는 pending 반환
  market_calendar.py — 거래소 휴장일(holidays XKRX/NYSE) 기반 다음 거래일·"월요일(11/23)" 라벨,
                   us_daytime_session() (미국 주간거래 시간: 한국 날짜가 미국 거래일 + 10:00~미국 04:00 ET), market_status("US").daytime
  prediction_log.py  — 예측 기록(upsert) · 장 마감 후 채점(grade) · 적중률/틀린 이유 집계 (review: 실제+백테스트 합산, 실제 우선)
                   tracks()/attach_tracks(): 종목별 최근 90일 예측 적중 기록(30분 캐시) → 관심종목·AI 추천·종목 조회 행의 track
                   채점 기준: 50% 초과 상승 / 50% 미만 하락 (정확히 50 만 제외), 55/45 는 '확신 예측' 비교용
  backtest.py    — 최근 1년(DAYS=365) 백테스트: 대상일 전날까지의 데이터만으로 규칙 점수·학습 모델(walk-forward) 예측 → 채점 →
                   prediction_backtest 저장 (증분, 하루 1회 — 저장된 날짜는 규칙 점수를 DB 값으로 재사용) + 학습 모델 최종 학습·채택 판정.
                   국내 일봉 800개·미국/지수 yfinance 5y. 미래 데이터를 쓰지 않는 것이 핵심 규칙.
                   대상 종목 = AI 추천 후보 + 관심·투자종목 + 미국 학습용 대형주 `US_TRAIN_EXTRA`(77개 — 미국 모델 표본 넓히기, 2026-12-01)
  ml_model.py    — 학습 모델(numpy 로지스틱 회귀): feature_frame(특징값), walk_forward, adoption(채택 조건), live_predict(실시간),
                   stack_fit/stack_usable(모델+규칙 결합·보정, 시간순 구간 검증). 실시간 우선순위: 결합 → 모델 단독 → 규칙
                   변형 US / USC(+미국 시장 상황 `us_context`: VIX·10년 금리·나스닥·러셀2000 대비·S&P 20일, 그날 종가까지 — refresh_ctx 가 6개월치를 받음)
                   / KR(간밤 미국장 반영, 미국장 마감 후에만) / KR_base / KRF·KRF_base(+외국인·기관 수급) / KRFV·KRFV_base(+수급 + 가치·수익성 E/P·B/P·ROE).
                   수급 = **전날까지**(확정치가 저녁) · flows.model_series(KIS 우선 + 네이버 과거 약 2년), 실적 = fund_frame(그날 알려진 것만, fundamentals.factor_rows).
                   실시간·백테스트 기록 모두 best() = 검증 통과 + 그때 특징값이 다 있는 변형 중 **검증 판정 적중률 1위** (예전: 수급 포함 우선 고정 순서). 결과 app/data/model_*.json (gitignore)
  scheduler.py   — 자동 예측 기록: 국내 장 시작 전(08:20~)·장 마감 후(15:40~), 미국 장 마감 후(16:10~ ET), 국내 수급 수집(18:10~)
                   + AI 추천 기본 데이터 14분마다 미리 계산 + 이벤트 일정 6시간마다 갱신
  flows.py       — 국내 외국인·기관·개인 일별 순매수 (KIS FHKST01010900, 최근 30일만 줘서 investor_flow 테이블에 매일 쌓음, 100종목씩 묶어 저장).
                   대상 = 추천·관심·투자 + 퀀트 대상(거래대금 1억↑) 전 종목 (scheduler flow_kr 18:10 → accumulation.rebuild_quant).
                   stock_signal(쌍끌이 연속 일수·5일 순매수 금액(수량×종가 어림)·강도·설명) · rankings(쌍끌이/외국인/기관/개미 순매수·순매도/동반 순매도)
                   · market_daily(날짜별 개인·외국인·기관 합계 = 개미 동향) · retail_check('개인만 순매수' 종목의 다음 날 종가부터 20거래일 초과수익 → 감점 여부 active) · factor_frame(퀀트 '수급' 요인 = **전날까지** 5일 외국인+기관 순매수 ÷ 거래대금,
                   KIS 값 우선 + 없는 날은 flow_history)
  flow_history.py— 네이버 과거 수급(m.stock.naver.com/api/stock/{코드}/trend, pageSize 60·bizdate 그날 '전' 페이지) — 퀀트 '수급' 요인 과거 검증용 약 2년(HIST_DAYS 520, 사용자 요청 2026-12-01).
                   처음 종목당 약 9번, 그 뒤 20일마다 최근 60일만 · 오늘 행 버림 · app/data/flow_history.pkl(int32/float32 배열) · 실패 종목은 그날 다시 안 물음.
                   signals.tick 이 퀀트 대상 종목으로 refresh. 화면 수급 동향·쌍끌이·학습 모델은 그대로 KIS
  gurus.py       — 투자 대가 33명 (SEC 13F, data.sec.gov submissions → 13F-HR 정보 표 XML, 원본만·옵션/채권 제외, 대가당 최근 8분기).
                   CUSIP → 티커: OpenFIGI(키 없이 1분 25번×10개) → 못 찾으면 SEC company_tickers.json 이름 맞추기(norm_name·match_name, 모호하면 안 씀).
                   build(): 대가별 비중·직전 분기 대비 신규/추가/축소/전량 매도·최근 1년 추정 수익률(지금 보유 종목 1년 주가의 비중 평균, Yahoo) / 종목별 보유·산·판 대가.
                   validate(): 공시 **다음 거래일** 종가에 '의미 있게 산 종목'(신규·25%↑, 비중 1%↑)을 사서 63거래일 → SPY 대비. 표본 30↑·평균 초과 > 0·이긴 비율 50%↑ 이면 validated
                   → signal()/boost_points() 가 AI 장기 점수 0~10점, 아니면 0 (근거로만).
                   ai_filter(): 대가가 산 종목 중 공시일 종가까지로 AI 매수 조건(AI 점수 60↑·상승확률 55%↑·50일선 위, 퀀트 = 그날 대가 종목들 안 순위) 통과한 것만
                   → validation_ai (이게 통과해야 AI 모의투자·KIS 미국 판단 후보에 대가 종목을 넣음 — '대가를 무조건 따라가지 않음'). 하루 1번 loop (시작 3분 뒤). 파일 app/data/guru_filings.json·cusip_map.json·gurus.json
  guru_recent.py — 투자 대가 '13F 이후' 최근 매매 (사용자 요청 2026-11-26 — 13F 는 분기·45일 늦음): Form 4(대가가 보고자인 장내 매수 P·매도 S만,
                   자기 회사 주식 제외, clean_ticker 로 N/A·NONE 거름) · 13D/13G(2024.12~ XML — 처음 = 새로 5%↑, 정정 = 앞 신고와 지분율 비교) ·
                   ARK 매일 보유 CSV 6개 펀드(합계를 날짜별 app/data/ark_daily.json 120일, 하루 수량 ±5%↑·신규·전량 = 매매).
                   gurus.refresh 가 대가당 1년·최근 40건까지 받고(acc 별 app/data/guru_moves.json, 실패한 공시만 건너뜀) → attach_moves(화면: 13F 기준일 이후, 신호: 90일) ·
                   recent_signals → validation_recent / validation_recent_ai (통과해야 미국 판단 후보에 최근 매수 종목)
  bok.py         — 한국은행 금통위: 결정회의 일정(pYear)·기준금리 추이 표·메인 결정문 파싱 (www.bok.or.kr, 키 없음, 6시간·결정일 30분 캐시).
                   decision_on(그날): 표에 변경 → 인상/인하 · 메인 결정문이 그날 → 그것 · 지난 회의 → 동결 · 당일 10시 전 → 발표 전 (짐작 안 함)
  fundamentals.py— 가치·재무. 국내 = 네이버 분기 실적(m.stock.naver.com/api/stock/{코드}/finance/quarter, 예상치 제외, 종목마다 7일, app/data/fundamentals_kr.json)
                   + 연간 실적(.../finance/annual 최근 3년, 키 "a" — 없는 예전 기록은 한 번 다시 받음, 실패해도 분기는 저장)
                   → metrics(그날 **알려진** 분기만: 1~3분기 끝+45일, 4분기 +90일 → TTM EPS·BPS·ROE·영업이익률·전년 동분기 성장률·배당) · with_price → PER·PBR·배당수익률.
                   factor_rows = 분기 4개가 안 알려진 날은 annual_metrics(그날 알려진 최근 연간, 결산월 끝 +90일, 400일 넘게 묵으면 안 씀) — 퀀트 과거 검증용
                   kr_factor_frame = 퀀트 '가치'(E/P·B/P 백분위)·'수익성'(ROE·영업이익률) 요인 (날짜별, 미래 실적 안 씀). KR_SCREENS(토스식 9개 조건) · run_screen.
                   미국 = yahoo_quotes(v7 quote 묶음, 1시간 캐시 — 대가 보유 종목 1년 등락·PER) · us_screen_sync(Yahoo 스크리너 조건 8개: 저평가 성장주·미래의 배당왕 등)
  signals.py     — 투자 신호 묶음: for_row(시장, 종목, 가격) → {guru, value, flow, score_parts, bonus} (AI 추천 행·종목 상세).
                   apply_longterm = 장기 점수 + bonus (검증된 것만: 대가 = 따라 사기 검증 통과 시, 국내 가치·수익성·수급 = 퀀트 비중 > 0 일 때 ±최대 5점) — long_term_base 에 원래 점수.
                   loop(시작 5분 뒤, 30분마다): 스캔 끝나길 기다림 → 재무 7일 지난 종목 받기 → 수급이 대상의 절반 미만이면 전 종목 수집 → 네이버 과거 수급(flow_history) → rebuild_quant.
                   kr_closes = 요인 원값 파일의 최근 160거래일 종가만 (3년 치를 메모리에 안 둠).
                   live_candidates(시장) = AI 모의투자·KIS 주문 판단 후보 넓히기 (사용자 결정 2026-11-26 — 후보만, 사고팔지는 AI 점수):
                   국내 = 가치주 조건 상위 10(퀀트 점수 순) + 쌍끌이 2일↑ 10 + 개인만 순매수 감점(retail_status 가 과거 검증 통과일 때만 −5),
                   미국 = 가치주 찾기 조건 상위(us_value_candidates: 저평가 성장주·고수익 저평가·돈 잘 버는 회사 각 4, 1시간 캐시) + 투자 대가가 이번 분기에 산 종목
                   (gurus validation_ai 통과 때만) + 최근 공시로 산 종목(validation_recent_ai 통과 때만). 이유는 tags → papertrade.apply_signals → 판단 사유
  chatbot.py     — 규칙 기반 챗봇 (외부 AI 없음): route() 가 질문 키워드로 의도(종목 분석·매수/매도 후보·투자종목·관심종목·
                   테마·매집·시장·적중률·이벤트·도움말)를 고르고, 기존 데이터(AI 추천 _live·analyze_kr/us·portfolio/watchlist 분석·
                   prediction_log.review·events)를 조회해 정해진 마크다운 형식으로 답함. 종목은 종목마스터 정확 일치 우선
  accumulation.py— 매집·바닥 다지기 탐지: 국내 전 종목(일반 주식, 스팩 제외) 일봉으로 점수 (바닥권은 200일 범위). 일봉은 약 3년(QUANT_CANDLES 750)을
                   app/data/kr_daily.pkl 에 쌓아 두고 다음 날부터 최근 100개만 받아 붙임(merge_daily — 겹치는 날 종가가 다르면 = 수정주가 바뀜 → 그 종목만 전체 다시, 처음 한 번 실서버 20~30분),
                   처음 결과가 1년 버전(quant.long)이 아니면 서버 시작 때 한 번 다시 스캔. 점수(횡보25·변동성 축소15·OBV 매집20·
                   거래량 꿈틀15·저점 상승10·바닥권15). 그날까지 데이터만 사용(score_frame). 제외: 20일 +25% 이상·거래대금 1억 미만·상장 120일 미만.
                   검증 = 과거 날짜별 점수 → 이후 20거래일 안 +20% 도달률을 점수 구간별로 전체 평균과 비교(lift).
                   하루 1회(scheduler accum_kr 16:30~, 결과 없으면 시작 2분 뒤), mark_background, 결과 app/data/accumulation.json
  quant.py       — 퀀트 점수(국내 전 종목, Seeking Alpha 퀀트 등급·TipRanks 스마트 점수·IBD RS 참고): factor_frame(long=True) = 화면 점수 (사용자 요청 2026-12-01 — 1년 수익률):
                   모멘텀 RS(3·6·9·12개월 0.4/0.2/0.2/0.2)·추세(50/150/200일선·52주 고저)·거래량 매집(50일 상승일/하락일 거래량)·안정성(60일 변동성 낮음)·고점 근접(52주 고점 대비),
                   상장 1년 미만은 점수 없음. 기본(long=False) = 예전 6개월 버전 — 일봉을 200개 안팎만 받는 AI 모의투자 시뮬레이션·대가 AI 필터가 씀.
                   build 는 과거 날짜를 5거래일마다 1개만 씀(SAMPLE_STEP, 메모리), 학습·검증 사이 20거래일 비움은 거래일 기준, 응답에 history_days·validation.train_days/test_days.
                   같은 날 전 종목 백분위 → 요인 비중 = 날짜별 순위 상관(IC)이 양수인 만큼 (손으로 안 정함) → 종합 백분위·점수 1~10·등급 A+~F.
                   검증: 앞쪽 날짜로 비중을 정하고(20거래일 겹침 제거) 뒤쪽 날짜에서 점수 구간별 '20거래일 뒤 그날 전 종목 중간값을 이긴 비율'.
                   매집 스캔(accumulation.scan)이 같은 일봉으로 계산해 accumulation.json 의 quant 에 저장 (KIS 추가 호출 없음). 거래대금 1억 미만 제외.
                   일봉 밖 요인 EXTRA_FACTORS(가치·수익성·수급, build(extra=)) — 20거래일 뒤 결과가 난 날이 MIN_EXTRA_DATES(40거래일)↑ 쌓여야 IC 로 비중(그 전엔 0, 화면 '쌓는 중',
                   쌓였는데 IC ≤ 0 이면 '과거에 안 맞음'). 과거 자료: 가치·수익성 = 네이버 연간 실적(약 2년 전부터), 수급 = 네이버 과거 수급(flow_history, 약 2년).
                   요인 원값은 app/data/quant_frames.pkl 에 저장 → accumulation.rebuild_quant() 가 재무·수급이 새로 오면 KIS 호출 없이 다시 계산.
                   history() = 최근 표본 32개 날짜(약 160거래일)의 종합 백분위, 날짜마다 그날까지 결과가 난 날짜로 정한 비중 → app/data/quant_hist.pkl
                   (accumulation.quant_history — AI 판단 학습형 비중이 과거를 '오늘 쓰는 퀀트 점수'로 채점하려고, 결과 JSON 엔 안 실음)
  market_regime.py — 시장 상태(CAN SLIM 'M'): 코스피·코스닥·S&P500·나스닥 yfinance 전체 일봉(검증은 2000년부터) → 50/200일선·200일선 기울기·분산일(25일 중 −0.2%↓+거래량↑)
                   → 상승 추세/상승 압박/하락 추세 + 상태별 20거래일·1년 뒤 지수 성과 검증. 예측 확률엔 안 넣고 경고로만.
                   etf_advice() = 지수마다 국내 상장 ETF(KODEX 200·KODEX 코스닥150·TIGER 미국S&P500 360750·TIGER 미국나스닥100 133690 — ISA 계좌용) 추천 매수/분할 매수/관망 + 추천 매수가(확정된 마지막 종가) — 대시보드 표시 전용
  themes.py      — 테마별 종목: 네이버 증권 모바일 API(m.stock.naver.com/api/stocks/theme, JSON) → 하루 1회 app/data/themes.json
                   (테마 설명·종목별 편입 사유 포함, 종목코드는 종목마스터로 확인). 예전 PC 화면 finance.naver.com/sise/theme.naver 는 폐지됨.
                   테마 등락은 KIS 멀티종목 시세로 직접 계산 (overview: 평균 등락률·상승/하락 수·주도주, detail: 종목별 + 매집 점수).
                   네이버는 등락률 순·페이지당 최대 100개라 장중엔 페이지 사이 순서가 바뀜 → 번호로 중복 제거 + 전체 개수 찰 때까지 다시 훑음(_paged),
                   예전 중복 파일은 불러올 때 정리하고 바로 다시 받음
  events.py      — 변동성 이벤트 경고(확률 영향 없음): 옵션 만기일(국내 둘째 목·미국 셋째 금, 분기 = 마녀의 날) + FRED 미국 주요 지표 발표일 (econ_calendar 일정 사용)
                   + FOMC 금리 결정일(연준 공식 일정 페이지 — FRED 의 FOMC 항목은 매일 나와서 안 씀) + 한국은행 금리 결정일(bok, country KR — 국내 종목 당일만,
                   paper_engine.event_labels 도 같아서 AI 모의투자·KIS 국내 판단의 '이벤트 날 새 매수 절반'에 들어감)
  repair.py      — 시작 시 잘못 저장된 종목코드를 종목마스터 이름으로 자동 복구
  market_data.py — 대시보드: 코스피·코스닥 = KIS 업종 현재지수(Yahoo ^KS11 은 하루 늦을 수 있어 안 씀), 해외 지수·매크로·빅테크·ETF = yfinance
                   (각 값에 source·as_of, 날짜 늦으면 stale, 미국 종목은 시간외 가격 ext)
  econ_calendar.py — 경제 캘린더: FRED 공식 발표 일정 + 연준 FOMC 일정(federalreserve.gov 파싱, 하루 캐시) → 일정을 하나도 못 받으면 오류.
                   실제·이전 값 = FRED 시리즈를 발표 당일 기준(vintage, realtime_start=그날)으로 조회해 전날 기준과 비교(수정 발표도 구분),
                   FOMC = DFEDTARL·DFEDTARU 결정 전날 vs 다음 날. 발표된 값은 메모리 캐시. 예상치(컨센서스)는 무료 공식 출처가 없어 안 다룸.
                   INDICATORS(지표별 시리즈·계산·해설: about + 오름/내림/같음 시장 영향). 외부 API 오류 문구에 키가 든 URL 을 넣지 않음 (err_text)
                   '오늘'·발표 여부는 미국 중부 날짜(fred_today) 기준 — 한국 날짜로 FRED 에 realtime_start 를 보내면 미래 날짜라 HTTP 400.
                   + 한국은행 금통위 (_bok_events, country KR, BOK 해설) + 이벤트 관련 뉴스(_attach_news: 오늘 −3일~+1일 일정에 Google 뉴스 한국어 7일, news.TRUSTED_KR 만, 30분 캐시)
  paper_engine.py— AI 모의투자 계산만 (DB·외부 호출 없음).
                   **운용 방식**(2026-12-02, `STRATEGIES`·`effective_params`): 'etf' 지수 ETF(`CORE_ETF` KODEX 200·SPY) 계속 보유 / 'half' ETF 50% + AI 쪽 `ROTATION`
                   (10종목·20거래일 교체·손절 25%·목표·추격·추세 필터·확률 조건 없음) / 'long'·'half_long' 장기 AI(`LONG` — 행의 lrank 상위 10종목, keep_rank 20 밖이면 교체, hold_long = 손절·목표·시장 상태 제한 없음, 국내만 `STRATEGY_MARKETS`·`strategy_options`) / 'ai' 예전 방식. 기본 `DEFAULT_STRATEGY` 국내 half·미국 etf (계좌 params.strategy=None). no_exit(sym, params) = 화면 '손절·목표 없음'.
                   decide·simulate·live_exit·intraday_exit(sym)이 같은 규칙 — 지수 ETF 는 점수·보유일·손절로 안 팖. AI 점수 = 상승확률 45%(규칙 점수, 실시간은 학습 모델 포함 AI 추천 확률) + 퀀트 종합 백분위 35%
                   (요인 비중은 그날 결과가 확정된 과거로만, 20거래일마다) + 매집 20%(40점 초과분).
                   개선 옵션(기본 켬): adaptive = 세 신호 비중을 최근 120거래일 IC(10거래일 뒤 수익률, 확정일 ≤ 판단일만)로 20거래일마다 + 고정 비중과 반반(축소),
                   trend_filter = 50일선 아래는 안 삼. prepare() = 시작 180일 전부터 점수(학습형용, 비교 실행이 재사용). 시장 상태(market_regime)로 주식 비중 상한 100/60/30%,
                   다음 거래일 이벤트(event_labels: FOMC·주요 발표·옵션 만기)면 새 매수 절반. entry_guard(급변 보호, 기본 켬, 시뮬레이션만) = guarded_entry:
                   시가 +3% 넘게 출발 → 저가가 +3% 까지 오면 그 값에 삼 / −6% 넘게 출발 → 안 삼 (KIS 주문 장중 규칙의 일봉 근사). decide() = 장 마감 후 판단 → 주문, fill_buy/fill_sell(수수료·거래세·슬리피지),
                   intraday_exit(손절 먼저), after_close(보유일·추격 손절), simulate() = 하루씩 그날 종가까지로 판단 → 다음 날 시가 체결 → 장중 손절/목표 → 종가 평가
                   AI 매도 판단(ai_exit, 기본 꺼짐 — 사용자 요청 2026-11-27, 검증 미달이라 켜는 건 사용자): decide 가 보유 종목마다 ai_hold(= ai_strong, 매수 조건 그대로) 기록 →
                   live_exit(장중 현재가: hard 강제 손절(hard_stop = 첫 매입가 −min(손절×2, 손절+10)%) / stop / hold 손절 보류(매입가 아래 손절가 + ai_hold, 물타기 전만, 한 번 알림) /
                   ride 익절 보류(손절가 = 목표가 −손절%, 목표 ×(1+익절/2%)) / target) — KIS check_exits·실시간 계좌 check_exits 가 씀, intraday_exit 도 같은 규칙(바뀐 손절·목표는 다음 날부터).
                   decide: 이익 +3%↑·확률 ≤45% 매도, 손절선 아래 종가 + 약함 → 매도, 최대 보유일 AI 강세면 2배까지 연장. 물타기(avg_down): 손절선 아래 + 강세 + 하락 추세 아님 →
                   처음 금액(entry_cost)×0.5 'add' 매수 1번 → fill_buy 가 평균가·손절·목표 다시(peak = 물탄 값), KIS 는 source='add' · _apply_fill 이 평균가 갱신
  papertrade.py  — AI 모의투자 실행 (analyze_live = 실시간 판단 점수 — 실시간 계좌와 KIS 모의투자 제안이 같이 씀): 과거 시뮬레이션(1~24개월, AI 추천 후보 고정 목록, 한 번에 하나, 결과 paper_sim,
                   개선 옵션이 켜져 있으면 같은 점수로 옵션 끈 '기본 방식'도 계산해 result.compare, 중단 = cancel_sim → 진행 표시 때 SimCancelled,
                   결과 저장은 DB 잠금이면 재시도, 서버 시작 때 '계산 중'으로 남은 기록은 실패로 정리) /
                   실시간 계좌(사용자당 5개): 만들면 바로 판단(장중이면 바로 현재가 체결), loop() 1분마다 — 개장 1분 뒤 대기 주문 체결, 장중 5분마다 손절·목표,
                   장 마감 15분 뒤 판단(실패 시 30분 뒤 재시도, 같은 날 자동 판단 중복 안 함). 실시간 대상 = 후보 + 내 관심·투자종목 + (국내) 전 종목 퀀트·매집 상위 + 보유.
                   계좌별 asyncio 잠금으로 state 를 순서대로 고침. 오늘 미완성 봉은 판단에서 뺌(_closed_only)
                   analyze_live 결과의 levels = 종목별 추천 매입가·목표가·손절가(analysis 가격대, 화면 '매수 추천'용 — 판단 점수엔 안 씀)
  buy_now.py     — 매수 추천 (사용자 요청 2026-12-16 — 장중 AI 판단을 모의투자 밖으로): analyze_live 를 그대로 (user 0 · 빈 계좌) 장중 INTERVAL_MIN(10)분마다 intraday=True,
                   장 마감 15분 뒤 종가로 하루 한 번 (loop, 서버 시작 3분 뒤부터, 판단 한 번 최대 TIMEOUT_SEC 5분). build() = picks(시장별 기본 운용 방식 — 국내 반반(장기)·미국 ETF —
                   으로 빈 계좌가 지금 사는 종목, pe.decide) + short(단기 AI 점수 매수 조건 통과 상위 10, 참고용 — 과거 시뮬레이션이 지수보다 못함) ·
                   entry_status(지금 매수 / 적정가 대기 / 쫓지 않음 +3%↑ / 지켜보기 −6%↓) · 장중은 두 번 연속 통과해야 confirmed · 손절·목표 = 그 방식의 규칙.
                   AI 모의투자·KIS 판단엔 안 들어감 (같은 판단을 보여 주기만)
  swing.py       — 장중 급변 (표시 전용, 대시보드 SwingPanel, GET /api/market/swing?market=KR|US, 1분 SWR): 국내 = KIS 거래대금·등락률 순위 → 멀티시세 시가·고가·저가(get_kr_multi_ohlc)
                   + 지수 고가·저가(get_kr_index_ohlc), 미국 = Yahoo 일봉 마지막 날. 고점 대비 −4% 이하 급락 / 저점 대비 +4% 이상 급등, 반전 표시,
                   이유 후보 = 지수 동반(±1.5%)·테마 3종목 이상 동반·그 종목 오늘 뉴스 제목(앞 12종목). 거래대금 큰 순
  surge.py       — 급등주 레이더 (표시 전용 — AI 판단에 안 넣음, AI 추천 '급등주 레이더' 탭): 마지막 종가 기준 52주 고점 근접+20일 상위 · 주도 테마(국내 themes.json, 20일 상위 10) 안 강한 종목 ·
                   거래량 돌파 · 오늘 급등 + 신호별 과거 20거래일 시장 대비 성과(SIGNALS, 2026-12 검증 숫자). 국내 = kr_daily.pkl · 미국 = Yahoo 2년(고정 목록 약 110). GET /api/stocks/surge?market= (SWR 30분)
  longpick.py    — 장기 AI 순위 (운용 방식 long·half_long, 국내만 — MARKETS): 1년 모멘텀(최근 1개월 뺌)·1년 안정성·52주 고점 근접 백분위 평균.
                   factor_frame(일봉, 253개↑) · rank_table(거래대금 하한 KR 10억) · panel(시뮬레이션용 날짜별 순위, 미래 데이터 없음) ·
                   kr_table(accumulation 의 kr_daily.pkl 전 종목, 파일이 바뀔 때만 다시 계산) · reason(매수 사유). paper_engine.decide 가 lrank 로 사고팖
  longterm.py    — 장기 보유 분석: 월봉(국내 KIS 수정주가·배당 제외 / 미국·지수 yfinance 배당 포함)으로 모든 달을 '산 달'로 놓고
                   1·3·5·10년(계산은 1~20년) 보유 수익률 → 이익 확률·하위10%/중간/상위10%·최악·최고·지수보다 나은 비율,
                   보유 기간 제안(그 기간 '이상' 모두 90%↑ / 손실 0 인 가장 짧은 기간), 최대 낙폭·회복 기간, 장기 점수
                   (5년 이익 확률 40 + 지수 대비 30 + 낙폭 20 + 데이터 길이 10). 비교 지수 = 코스피 / 나스닥 종합(나스닥 상장) / S&P 500. SWR 6시간
  analysis.py    — calc_technical_indicators(), predict_next_day()(factors·summary 포함), classify_investment_style()
api/routes/
  auth.py        — /options (가입 가능·메일/문자 설정 여부), /signup/send-code → /register (email 또는 phone 중 하나의 코드 + 아이디 3~20자 + 닉네임(선택) +
                   비밀번호 8자↑ 영문·숫자·아이디 미포함, 바로 토큰), /login (아이디 또는 인증된 이메일·휴대폰 번호, TOTP, 오류 문구 한국어),
                   /password/forgot (email 또는 phone, 가입 여부 노출 안 하는 같은 답) → /password/reset, /password/change (새 토큰 반환),
                   /email/send-code → /email/verify, /phone/send-code → /phone/verify, PUT /profile (닉네임 2~12자, 남의 닉네임·아이디와 중복 금지),
                   /contact/remove (비밀번호, 본인인증 수단 하나는 남아야), /logout-all (새 토큰), /activity (최근 활동 + 7일 로그인 실패 수),
                   /delete-account (비밀번호 + 2단계 코드, 관심·투자종목·활동 기록 같이 삭제),
                   /setup-totp (이미 켜져 있으면 거부), /enable-totp, /disable-totp (현재 코드 필요), /me (nickname·display_name·email·phone·verified·created_at).
                   토큰의 pwv(비밀번호 버전) ≠ password_changed_at 이거나 sev ≠ session_epoch 이면 401 → 비밀번호 변경·모든 기기 로그아웃 시 다른 기기 끊김
  admin.py       — 관리자 전용 (get_admin): /admin/summary (회원·2단계 미등록·차단·24시간 로그인·7일 실패·사용 가능한 초대),
                   /admin/users/{id} (회원 상세: 연락처 가림·로그인 IP·실패·쓰는 기능 수·최근 활동 50 — 비밀번호·2단계 비밀값 없음), /admin/events (전체 회원 보안 기록), /admin/invites (GET 목록 · POST 만들기 {memo, days, totp_code} — 코드 원문은 이 응답에만 · DELETE /{id} 취소),
                   /admin/users (GET 회원 목록: 2단계 등록·초대한 사람·최근 로그인), PUT /admin/users/{id}/active {active, totp_code} (차단 = 모든 기기 끊김, 나·관리자는 불가).
                   만들기·차단은 2단계 코드를 다시 받음(_step_up)
  kis.py         — KIS 모의투자 주문 (모두 get_admin, 모든 경로 ?market=KR(기본)|US — 설정·정지·주문·로그 시장별): GET /kis/status (연결·정지·한도·오늘 주문 수·잔고·대조·판단 기록) · GET /kis/orders?kind=open|all · GET /kis/log ·
                   POST /kis/propose (?intraday=true = 장중 판단) · POST /kis/orders/approve {ids, totp_code} · POST /kis/orders/reject · POST /kis/orders/{id}/cancel · POST /kis/halt (코드 없음) ·
                   POST /kis/resume · POST /kis/baseline · PUT /kis/config {limits, params} · POST /kis/notify-test (휴대폰 알림 시험). 승인·다시 시작·설정은 2단계 필수(_step_up, 2단계 안 켠 관리자는 403). 기준 맞추기(baseline)는 주문 없이 앱 기록만 바꿔서 코드 없음(사용자 결정 2026-11-26)
  stocks.py      — /live?symbols= (국내 실시간 현재가 — kis_ws 메모리 값, KIS 호출 없음, 물은 종목은 구독), /search, /test/kis (인증 불필요 — 그래서 토큰 일부도 안 보여줌, ok/오류만), /quote/{market}/{symbol}, /kr/{symbol}, /us/{symbol}, /volume-surge,
                   /recommendations/{longterm,shortterm} ({items, errors, updated_at} — 호출마다 현재가·뉴스로 재계산;
                   longterm = 고정 목록 + 국내 장기 순위(longpick) 상위 10 (`_kr_long_list`), 국내 행에 long_rank 를 붙여 그 순서로 — 미국은 long_rank None),
                   /recommendations/longterm/horizon (장기 보유 분석 — 장기 탭은 내일 확률 대신 이것을 표시),
                   /screener/{kr,us}/{mode}
  market.py      — /overview/{kr_indices|global_indices|bigtech|etfs} (구역별 SWR 캐시, 화면이 따로 받아 먼저 온 것부터 표시), /overview (전체), /status (장 운영 상태), /regime (시장 상태, SWR 1시간), /extras-status (외부 데이터 수집 현황), /scheduler-status, /calendar
  watchlist.py   — 관심종목 CRUD + PUT(메모·목표가) + /analysis. 입력 검증: market KR/US, 중복 = 시장+코드, 없는 항목 삭제 404
  portfolio.py   — 투자종목 CRUD + /analysis (통화별 합계 + 원화 환산 총합). 수량 > 0·평단가 ≥ 0 검증(422), 없는 항목 삭제 404
  chat.py        — POST /chat ({messages:[{role,content}]} → 마지막 질문만 보고 {reply, tools, model:"규칙 기반"}), GET /chat/status
  themes.py      — GET /themes (테마 전체, SWR 60초), GET /themes/{no} (테마 종목), POST /themes/refresh, GET /themes/status
  accumulation.py— GET /accumulation (?min_score, 후보·검증·스캔 상태), POST /accumulation/scan (전 종목 다시 계산),
                   GET /quant (?limit, 퀀트 점수 상위·요인 비중·검증·long·history_days + sources(과거 수급·재무 받는 중) — 전 종목 점수표는 응답에 안 실음)
  buy_now.py     — GET /buy-now?market=KR|US (마지막 판단 결과·진행 중·오류·다음 판단 시각) · POST /buy-now/refresh (뒤에서 다시 판단, 진행 중·2분 안이면 409)
  signals.py     — 투자 대가: GET /gurus (목록·따라 사기 검증·수집 상태) · /gurus/stocks?sort=holders|buyers|sellers · /gurus/{key} (보유 전체·변화, 없으면 404) · POST /gurus/refresh.
                   가치주 찾기: GET /value/screens · /value/{KR|US}/{조건} (국내 재무 없으면 items [] + message, 미국 Yahoo 실패 502).
                   수급: GET /flows/overview (lists·daily(시장 합계)·status) · GET /flows/stock/{종목} (종목 1개 날짜별 수량·금액·쌍끌이 — 안 쌓인 종목은 KIS 에서 바로(collect_one), 실패 502, 국내 아니면 404). GET /signals/status
  predictions.py — /review (채점 후 적중률·기록·method_accuracy·factor_weights(지표 비중 조정)·model 상태, kind=all|live|backtest, outcome, limit), POST /backtest (?force), /backtest/status
  papertrade.py  — /paper/config (기본값·설정 범위·자동 운영 상태), /paper/simulations (POST 시작 {market, capital, months, params} — 범위 밖 422·계산 중 409 / GET 목록 / GET·DELETE /{id}),
                   POST /paper/simulations/{id}/cancel (계산 중이 아니면 409),
                   /paper/accounts (POST 생성 / GET 목록(현재가 평가) / GET /{id} 거래·자산 곡선·판단 기록 / POST /{id}/run / PUT /{id}/active / DELETE /{id}). 남의 것 404
```

`main.py` lifespan: init_db → stock_master.load → repair_symbols → flows.load_all (쌓아둔 수급) → 백그라운드: themes.loop (테마 구성 하루 1회), accumulation.startup (결과나 퀀트 점수·요인 원값 파일이 없으면 전 종목 스캔 — 매집·퀀트 같이), gurus.loop (SEC 13F 하루 1회, 시작 3분 뒤), signals.loop (국내 재무·전 종목 수급 채우고 퀀트 다시 계산, 시작 5분 뒤·30분마다), papertrade.loop (AI 모의투자 자동 운영), 30분마다 prediction_log.evaluate_pending, 하루 1회 backtest.run (시작 20초 후 첫 실행, 학습 모델 재학습 포함), 10분마다 ml_model.refresh_ctx (지수 일봉), scheduler.loop (장 시작 전·장 마감 후 자동 예측 기록), scheduler.warm_recommendations, extras.worker (수집 결과는 app/data/extras_cache.json 에 저장·복원, 시작 1초 뒤 추천 후보 종목 미리 수집 예약), 시작 2초 뒤 market.warm_overview (대시보드 미리 받기).




모든 라우트는 `main.py`에서 `/api` 접두사로 마운트. 헬스체크 `GET /api/health`.

### 주식 분석 데이터 흐름

1. `quote.py` 에서 캔들 조회 — 국내는 KIS 일봉(최대 100개씩 기간을 나눠 받아 날짜 오름차순 정렬), 미국은 yfinance.
2. `analysis.calc_technical_indicators()` — RSI, MACD, 볼린저밴드, MA20/60 계산.
3. `analysis.predict_next_day(candles, indicators, news, extra, model)` — 룰 기반 점수(RSI 30·MACD 25·볼린저 20·이평 25·뉴스 15(국내는 해외 기사가 있을 때만) + 키가 있을 때 거시환경 10·애널리스트 15·실적 10·공시 20) → 확률(15~85% 클램프), 지표별 근거(`factors`)·요약(`summary`)·경고(`warnings`). 가격: `_buy_zone()` 이 지지선·ATR 로 추천 매입가(`buy_price`, `buy_low/high`, `buy_gap_pct`, `buy_comment`), 목표가 = 현재가+2ATR, 손절가 = 매입가 아래. `quote.analyze_candles(..., symbol)` 가 대상일(`target_date`, `target_label`)과 `extras.get_extra()`, `ml_model.live_predict()` 를 붙인다. 학습 모델이 채택돼 있으면 최종 확률 = 모델 확률 + 뉴스·외부데이터 소폭 보정(`_apply_model`), 아니면 규칙 점수 확률 (`rule_probability`, `model_probability`, `method`, `model_status` 같이 반환).
4. 분석한 예측은 `prediction_log.record()` 로 저장 → 대상일 장 마감 후 채점.
5. `analysis.classify_investment_style()` — `long_term_score`, `short_term_score` 반환.

### 프론트엔드 (`frontend/src/`)

```
api/client.ts      — loginUrl(next)/safeNext(): 로그인 풀리면 /login?next=원래 주소 → 로그인 후 그 화면 (사이트 안 경로만, //·/\\ 거부). axios 인스턴스; 로그인 토큰을 **X-Access-Token** 헤더로 자동 주입 (Authorization 은 클라우드 Caddy 접속 비밀번호(Basic)
                     자리라 쓰면 안 됨 — 덮으면 모든 요청이 Caddy 401); 401 → /login 리디렉트, 403 + X-Totp-Required → /setup-2fa
api/queryClient.ts, api/persist.ts — React Query 설정 + localStorage 저장 (아래 설명)
store/auth.ts      — Zustand: token + user 상태
pages/             — Dashboard, Recommendations, Screener(종목탐색 = 검색 + 스크리너, 예전 /search 는 여기로), Themes(테마별 주식), Quant(퀀트 점수), Accumulation(매집 탐지),
                     Watchlist(국내/미국 탭 · 3열 카드 또는 표 · 매입가/목표가/손절가 · 탭·보기·정렬은 localStorage 기억), Portfolio,
                     Admin(/admin, 관리자만 — AdminRoute: 요약·회원 목록·회원 상세(활동 기록)·초대 코드·전체 보안 기록),
                     KisTrade(/kis, 관리자만 — KIS 모의투자: 🇰🇷 국내 / 🇺🇸 미국 탭(?market=US, 금액·시간 표시가 시장 따라 — 모듈 변수 MK, kisApiFor(market)) · 상태·긴급 정지/다시 시작·잔고·대조 경고·기준 맞추기·제안 선택 → 2단계 코드로 승인·거절·취소·설정·주문 기록·감사 로그.
                       ?order=번호 = 휴대폰 알림 링크 → 그 주문 스크롤·강조. 640px 이하(useNarrow)는 표 대신 카드·규칙/설정 접음·승인 줄 화면 아래 고정),
                     Setup2FA(/setup-2fa: 2단계 필수인데 안 켰을 때 — 등록하면 첫 화면, ProtectedRoute 와 403 X-Totp-Required 가 여기로 보냄),
                     BuyNow(/buy-now 매수 추천: 국내/미국(localStorage buy-market) · AI 가 지금 사는 종목(✓검증) + 단기 AI 점수 상위(참고용) 카드 — 상태·적정 매수가·목표·손절·확인 중),
                     PaperTrading(/paper, AI 모의투자: 실시간 계좌 / 과거 시뮬레이션 탭(localStorage paper-tab) · 자산 곡선 SVG(AI vs 지수) · 거래 이유 · 판단 기록),
                     Predictions(예측 검증), Calendar,
                     Gurus(/gurus 투자 대가: 목록(추정 수익률 순)·대가 상세(비중·변화·전량 매도)·대가들이 산 종목·따라 사기 검증),
                     ValueScreens(/value 가치주 찾기: 국내/미국 · 토스식 조건 목록 → 표, 시장·조건은 localStorage value-market/value-screen),
                     Flows(/flows 수급 동향: 맨 위 '종목 수급' = 고른 종목 1개의 날짜별 막대(내 투자·관심 국내 종목 칩·검색·목록 행 클릭, localStorage flow-stock, 쌍끌이 날 초록 점 — 사용자 요청 2026-11-30: 사는 건 한 종목이라)
                       + 쌍끌이·외국인·기관·개미 순매수/순매도·동반 순매도 목록 + 시장 전체 합계는 접힌 '참고'),
                     Login(회원가입·비밀번호 찾기 링크, 아이디·이메일·휴대폰 번호), Signup·ForgotPassword(이메일/휴대폰 탭 → 코드),
                     MyPage(관리자면 관리자 페이지 링크·프로필 카드·닉네임·본인인증(이메일/휴대폰)·비밀번호·2단계 인증·로그인 기기/최근 활동·모든 기기 로그아웃·CSV 내려받기·탈퇴)
                     (챗봇은 페이지가 아니라 모든 화면 오른쪽 아래 ChatWidget)
components/common/ — Layout (사이드바 메뉴 = HubTabs.HUBS 묶음 5개: 대시보드(시장 요약·경제 캘린더) · AI 추천 · 종목 찾기(종목 검색·퀀트·가치주·매집·수급·투자 대가·테마) · 내 종목(관심·투자종목) ·
                     AI 모의투자·검증(모의투자·예측 검증) — 묶음 안 화면은 본문 위 탭 + '판단에 어떻게 쓰이는지·검증 여부' 한 줄, 예전 주소 그대로 (관리자면 아래에 '관리자 전용': 관리자 · KIS 모의투자 주문)·장 운영 상태(미국 주간거래·프리마켓·애프터마켓 중 표시) + 페이지 오른쪽 위 상단 바(닉네임(없으면 아이디) = 마이페이지 링크, 이메일·휴대폰 둘 다 미인증이면 노란 점·화이트/다크 모드·로그아웃) + ChatWidget.
                     폭 860px 이하(휴대폰)는 사이드바가 ☰ 버튼으로 여닫는 메뉴 — index.css .app-shell/.sidebar/.page-body),
                     ChatWidget (챗봇, Esc 로 닫기), Markdown (챗봇 답변 표·목록), ThemeToggle, FetchStatus (기준 시각·갱신 중),
                     Toast (버튼 요청 실패 알림), TotpSection (마이페이지 2단계 인증 켜기/끄기), AuthForm (로그인류 화면 틀·비밀번호 규칙 안내·
                     이메일/휴대폰 탭 MethodTabs·자동 하이픈 formatPhone·재발송 대기 useCooldown),
                     AdminPanels (관리자 페이지: InvitePanel 초대 코드 만들기(코드는 한 번만 보임)·목록·취소 / MemberPanel 회원 목록·상세·차단 — 2단계 코드 입력),
                     accountEvents.ts (활동 기록 종류 이름·기기 이름 — 마이페이지·관리자 공통),
                     ChangeTag, WatchButton (관심 추가), AccumBadge (매집 점수), PredictionReasons (전망 근거, compact = 좁은 카드용), BuyPrice (추천 매입가),
                     PriceLevels (추천 매입가·목표가·손절가 3칸 — AI 추천·관심종목·종목탐색 공통), DaytimePrice (미국 주간거래·프리마켓·애프터마켓 가격 배지 — label 대로. extPrice()·SessionTag: 프리·애프터마켓이면 관심종목·종목탐색·AI 추천은 현재가 자리에 그 가격(종가는 마우스 올림), 투자종목은 손익 때문에 배지),
                     QuantBadge·TrackBadge (퀀트 등급·종목별 예측 적중), SignalBadges (투자 대가·PER/PBR/ROE·쌍끌이 배지 + 장기 점수 보정 — AI 추천 카드·종목 상세), MarketRegime (대시보드 시장 상태 패널 + 지수별 쉬운 설명 `explain()` + RegimeWarning 경고 줄), SwingPanel (대시보드 장중 급변 — 국내/미국),
                     NewsLink (원문 기사 링크, http/https 만), StockSearchBox (자동완성), StockQuoteCard (종목 상세: 시세·주간거래·전망·가격대·지표·뉴스),
                     LongTermPanel (장기 보유 분석 표·지수 카드), format.ts,
                     useNarrow (640px 이하 = 휴대폰 — KIS·캘린더·AI 모의투자·예측 검증은 표 대신 카드), 챗봇 버튼·창 위치는 index.css .chat-fab/.chat-panel (휴대폰 작게),
                     종목탐색 표 .scr-table 휴대폰 여백·한 줄,
                     useLivePrices (국내 장중에만 2초마다 /stocks/live — 관심종목·종목 상세 카드 현재가 덮어쓰기, withLive) · LiveBadge ('● 실시간 HH:MM:SS')
index.css          — CSS 변수 테마: 다크(:root 기본) / 화이트(:root[data-theme="light"]: #F5F5F5·#FFFFFF 바탕, 파랑 #006CE1, 사이드바 #4F4F4F)
                     색은 직접 쓰지 말고 var(--accent) 등 변수, 옅은 배경은 color-mix(in srgb, var(--green) 7%, transparent)
                     ThemeToggle.tsx 가 <html data-theme> + localStorage("theme") 변경, index.html 인라인 스크립트가 첫 화면 깜빡임 방지
```

Vite가 `/api` → `localhost:8000` 프록시 (`vite.config.ts`, Docker 에선 `VITE_PROXY_TARGET=http://backend:8000`).

데이터 조회는 전부 React Query (`api/queryClient.ts`). **버튼 요청(useMutation)이 실패하면 전역 MutationCache 가 화면 아래 알림(Toast)으로 사유를 띄운다** —
화면 안에 이미 오류 칸이 있는 요청만 `meta: { inlineError: true }` 로 뺀다. `errMsg()` 는 입력 검증 오류(422 목록)도 문장으로 바꾼다.
401 은 로그인 만료로 보고 /login 으로 보내되, 로그인·회원가입·비밀번호 찾기 요청의 401(비밀번호 틀림 등)은 새로고침하지 않고 화면에 문구를 보여준다.
 성공한 조회는 `api/persist.ts` 가 localStorage(`rq-cache-v1`, 24시간)에 저장 → 다시 열면 이전 데이터를 바로 보여주고 뒤에서 갱신 (로그아웃·로그인 시 삭제).
불러온 저장본은 모두 '오래됨'으로 표시해서 staleTime 과 상관없이 화면을 열면 한 번은 새로 받는다 (업데이트 전 형식의 저장본이 남아 보이던 문제 방지). 이전 값을 보여줄 땐 `FetchStatus` 로 기준 시각·갱신 중 표시. 인증 상태는 Zustand (`store/auth.ts`).

### PC 앱 (`desktop/`)

Electron '주소 연결형' exe — 서버(클라우드 또는 이 PC 의 5173)의 화면을 창 하나로 연다. 화면·API 코드는 없음 (서버에서 받아 옴).
`main.js`(창·메뉴·접속 비밀번호·링크/이동 제한·연결 실패) · `lib.js`(순수 함수, 단위 테스트) · `preload.js`(안내 화면에만 `window.desktop`) · `pages/`(연결 설정·실패·비밀번호 화면).
화면이 새 창 링크·내려받기·사이트 밖 이동·로그인 헤더를 바꾸면 PC 앱도 확인 — 자세한 건 `docs/desktop.md`.
