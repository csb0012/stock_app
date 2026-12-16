// e2e 화면 테스트용 가짜 API 응답 — 백엔드 응답과 같은 필드 이름 (backend/tests/test_routes.py 가 실제 형식을 검사)
// 실제 데이터처럼 보이는 숫자지만 화면 검증용일 뿐, 앱 코드는 이 파일을 쓰지 않음.

const now = new Date().toISOString().slice(0, 19);
const iso = (d) => d.toISOString().slice(0, 10);
const day = (off) => { const d = new Date(); d.setDate(d.getDate() + off); return iso(d); };

export const DAYTIME = {
  label: "주간거래", price: 320.53, base: 304.41, change: 16.12, change_rate: 5.3, volume: 1200,
  time: "17:31", hours_kst: "10:00~18:00", source: "KIS 주간거래",
};

const pred = (p, price, kr) => ({
  probability: p, confidence: "보통", signal: p >= 55 ? "매수 고려" : p <= 45 ? "관망" : "중립",
  target_label: "월요일(11/23)", target_date: "2026-11-23",
  buy_price: kr ? Math.round(price * 0.965) : +(price * 0.964).toFixed(2), buy_gap_pct: -3.5,
  buy_low: price * 0.95, buy_high: price * 0.97,
  buy_comment: "하락 우세 — 최근 20일 저점에서 하락이 멈추는지(양봉·거래량 감소) 확인 후 매수",
  target_price: kr ? Math.round(price * 1.06) : +(price * 1.053).toFixed(2),
  stop_loss: kr ? Math.round(price * 0.93) : +(price * 0.93).toFixed(2),
  summary: "학습 모델(결합) 하락 우세 (36%) — 주요 근거: 60일선 이격 -25.0%(↑), 20일선 이격 -13.8%(↓), 당일 종가 위치(고가~저가) +0.28(↓) · 지표 점수 기준 44%",
  model_status: "학습 모델 미사용 (방향 적중률 48.3%가 우연 수준)",
  factors: [
    { name: "RSI", short: "RSI 32", detail: "과매도 근처", impact: "up", score: 20, max: 30 },
    { name: "MACD", short: "MACD", detail: "데드크로스", impact: "down", score: 5, max: 25 },
    { name: "이평", short: "이평", detail: "20일선 아래", impact: "neutral", score: 12, max: 25 },
  ],
  events: [], disclaimer: "참고용 예측입니다. 투자 손실에 대한 책임은 본인에게 있습니다.",
});

const wl = (id, symbol, market, name, price, chg, p, extra = {}) => ({
  id, symbol, market, name, memo: null, target_price: null, added_at: now,
  current_price: price, change_rate: chg, prediction: pred(p, price, market === "KR"), rsi: 32.79,
  high_period: price * 1.8, low_period: price * 0.98, period_days: market === "KR" ? 100 : 128,
  change_5d: -9.65, change_20d: -16.53, target_gap_pct: null, target_reached: false, ...extra,
});

export const WATCHLIST = [
  wl(1, "005930", "KR", "삼성전자", 177800, -2.89, 36, { memo: "HBM 수주 확인 후 매수", target_price: 175000, target_gap_pct: 1.6 }),
  wl(2, "0167A0", "KR", "SOL AI반도체TOP2플러스", 11270, -1.1, 36),
  wl(3, "AVGO", "US", "브로드컴", 304.41, -12.19, 48, { daytime: DAYTIME }),
  wl(4, "SOXL", "US", "SOXL (반도체 3배 레버리지)", 30.88, -31.83, 48),
  wl(5, "BAD", "US", "조회실패종목", undefined, undefined, 50),
];
WATCHLIST[4] = { id: 5, symbol: "BAD", market: "US", name: "조회실패종목", memo: null, target_price: null, error: "yfinance 가격 데이터 부족 (0일)" };
for (let i = 0; i < 4; i++) WATCHLIST.push(wl(10 + i, `00${i}660`, "KR", `테스트종목${i + 1}`, 50000 + i * 1000, i - 1.5, 40 + i * 8));

export const WATCH_LIST_BASIC = WATCHLIST.map(({ id, symbol, market, name, memo, target_price, added_at }) =>
  ({ id, symbol, market, name, memo, target_price, added_at }));

// 애프터마켓 (Yahoo 5분봉) — 관심종목 등의 daytime 자리에 label 만 다르게 옴
export const AFTER = {
  label: "애프터마켓", price: 307.5, base: 304.41, change: 3.09, change_rate: 1.02, volume: 0,
  time: "09:15", et_time: "19:15 ET", hours_kst: "06:00~10:00", source: "Yahoo 시간외",
};

export const MARKET_STATUS = {
  KR: { market: "KR", state: "장 마감", open: false, local_time: "17:31", next_open: "2026-11-24", next_open_label: "내일", next_open_kst: "화 11/24 09:00" },
  US: { market: "US", state: "개장 전", open: false, local_time: "03:31", next_open: "2026-11-23", next_open_label: "월요일(11/23)", next_open_kst: "월 11/23 23:30",
        daytime: { open: true, session_date: "2026-11-23", hours_kst: "10:00~18:00", end_kst: "18:00" } },
};

// 장중 급변 (services/swing.py 응답 형식)
const sw = (symbol, name, kind, price, prev, high, low, extra = {}) => {
  const p = (a, b) => Math.round((a / b - 1) * 10000) / 100;
  return { symbol, name, kind, price, prev_close: prev, high, low, open: prev, change_rate: p(price, prev), high_rate: p(high, prev), low_rate: p(low, prev),
    from_high: p(price, high), from_low: p(price, low), swing: kind === "급락" ? -p(price, high) : p(price, low), turn: null, reasons: [], news: [], ...extra };
};
export const SWING = {
  market: "KR", as_of: "2026-12-04 13:36", checked: 163, rules: { swing: 4, index_swing: 1.5, turn: 2 }, updated_at: now, refreshing: false,
  indices: [{ key: "KOSPI", name: "코스피", change_rate: -2.79, high_rate: 2.98, low_rate: -3.47, from_high: -5.61, from_low: 0.7 },
            { key: "KOSDAQ", name: "코스닥", change_rate: -4.05, high_rate: 0.47, low_rate: -4.4, from_high: -4.5, from_low: 0.32 }],
  drops: [
    sw("000660", "SK하이닉스", "급락", 1293000, 1337000, 1431000, 1274000, { turn: "상승→하락 반전",
      reasons: ["코스피도 고점 대비 -5.6% — 시장 전체가 같이 밀림", "'반도체' 테마 5종목이 같이 급락"],
      news: [{ title: "'오픈AI' 매출 부진 소식에…잘 나가던 코스피, 하락 전환", url: "https://n.news.naver.com/mnews/article/001/1", press: "연합뉴스", date: "2026-12-04" }] }),
    ...["삼성전자", "삼성전기", "삼성전자우", "한미반도체", "케이씨에스", "안랩"].map((n, i) => sw(`00${i}000`, n, "급락", 95, 100, 104, 94)),
  ],
  pops: [sw("356680", "엑스게이트", "급등", 12300, 10000, 13000, 11660, { news_error: "뉴스 조회 실패: 테스트" })],
};

export const BIGTECH = {
  items: [
    { symbol: "AVGO", name: "브로드컴", price: 304.41, change: -42.24, change_rate: -12.19, as_of: "2026-11-20", source: "Yahoo Finance", daytime: DAYTIME },
    { symbol: "AAPL", name: "애플", price: 230.1, change: 1.2, change_rate: 0.52, as_of: "2026-11-20", source: "Yahoo Finance",
      ext: { price: 231.0, label: "애프터마켓", time: "11/20 19:55 ET", change_rate: 0.39 } },
    // 프리마켓(종가보다 앞 시각) → 현재가는 정규장 가격
    { symbol: "MSFT", name: "마이크로소프트", price: 476.54, change: 1.1, change_rate: 0.23, as_of: "2026-11-20", source: "Yahoo Finance",
      ext: { price: 470.0, label: "프리마켓", time: "11/20 08:00 ET", change_rate: -1.37 } },
  ], updated_at: now, refreshing: false,
};

const rec = (symbol, market, name, price, p, extra = {}) => ({
  symbol, name, market, exchange: market === "US" ? "NAS" : null, category: "stock", price, change_rate: -1.2, per: 30, pbr: 5,
  prediction: pred(p, price, market === "KR"), news: { total: 1, headlines: [{ title: `${name} 관련 기사`, url: "https://example.com/a", tone: "neg", press: "Reuters", date: "11/21" }] },
  long_term_score: 70, short_term_score: 60, indicators: { rsi: 40, macd_hist: -1 }, ...extra,
});

export const RECS = {
  items: [rec("005930", "KR", "삼성전자", 177800, 36), rec("AVGO", "US", "브로드컴", 304.41, 48, { daytime: DAYTIME })],
  errors: [], updated_at: now, refreshing: false, live_errors: [],
};

export const QUOTE_AVGO = {
  ...rec("AVGO", "US", "브로드컴", 304.41, 48, { daytime: DAYTIME }), volume: 60000000,
  indicators: { rsi: 28.4, macd_hist: -3.12, ma20: 340.2, ma60: 330.5, bb_upper: 370.1, bb_lower: 300.2 },
  news: { total: 2, source: "Yahoo Finance", headlines: [
    { title: "Broadcom falls on report Google cut 2027 shipment plans", url: "https://example.com/1", tone: "neg", press: "Reuters", date: "11/20" },
    { title: "Is Broadcom's drop a chance to buy?", url: "https://example.com/2", tone: "pos", press: "Trefis", date: "11/23" }] },
};

export const SEARCH = [{ symbol: "AVGO", market: "US", name: "브로드컴", exchange: "NAS", type: "stock" }];

export const PORTFOLIO_LIST = [{ id: 1, symbol: "AVGO", market: "US", name: "브로드컴", quantity: 2, avg_price: 300 }];
export const PORTFOLIO = {
  items: [{ ...PORTFOLIO_LIST[0], current_price: 304.41, change_rate: -12.19, invested: 600, value: 608.82, pnl_pct: 1.47,
            pnl_amount: 8.82, day_pnl: -84.48, prediction: pred(48, 304.41, false), warning: null, weight: 100, daytime: DAYTIME }],
  totals: { KRW: { invested: 0, value: 0, pnl: 0, day_pnl: 0, count: 0, pnl_pct: 0 },
            USD: { invested: 600, value: 608.82, pnl: 8.82, day_pnl: -84.48, count: 1, pnl_pct: 1.47 } },
  usdkrw: 1400, fx_error: null,
  combined_krw: { invested: 840000, value: 852348, pnl: 12348, pnl_pct: 1.47, day_pnl: -118272 },
};

const explain = (about, words) => ({ about, metric: "주간 청구 건수", scenarios: Object.fromEntries(words.map((w) => [w, `${w} 시 시장 영향`])) });
export const CALENDAR = {
  source: "FRED 공식 발표 일정·발표값 + 연준 FOMC 일정",
  disclaimer: "해설은 일반적인 경향입니다.", errors: [], retry: false, updated_at: now, refreshing: false,
  events: [
    { date: day(-4), key: "unemployment insurance weekly claims report", event: "미국 신규 실업수당 청구", country: "US", impact: "medium",
      released: true, actual: "23.5만 건", prev: "22.1만 건", period: "11/14 주", metric: "주간 청구 건수", change: "up", change_text: "▲ 1.4만 건 증가",
      explain: { ...explain("한 주 동안 처음 실업수당을 신청한 사람 수.", ["증가", "감소", "같음"]), effect: "실직자 증가 → 고용 약화 신호 → 금리 인하 기대 ↑." } },
    { date: day(-3), key: "surveys of consumers", event: "미시간대 소비자심리", country: "US", impact: "low",
      released: false, note: "FRED 에 아직 반영 전 (보통 발표 후 1시간 안에 올라옴)", explain: explain("소비자심리지수", ["개선", "악화", "같음"]) },
    { date: day(2), key: "gross domestic product", event: "미국 GDP", country: "US", impact: "high", released: false,
      explain: explain("미국 경제 성장률", ["성장 가속", "성장 둔화", "같음"]) },
    { date: day(-1), key: "bok", event: "한국은행 금통위 기준금리 결정", country: "KR", impact: "high", released: true, actual: "3.25%", prev: "3.00%",
      period: "", metric: "한국 기준금리", change: "up", change_text: "▲ 0.25%p 인상",
      statement: "금융통화위원회는 기준금리를 3.00%에서 3.25%로 상향 조정하여 통화정책을 운용하기로 하였습니다.",
      news: [{ title: "한은, 기준금리 3.25%로 인상", date: day(-1), url: "https://news.example.com/a", press: "연합뉴스" },
             { title: "가짜 링크 기사", date: day(-1), url: "javascript:alert(1)", press: "이데일리" }],
      explain: { ...explain("한국은행 금통위", ["인상", "인하", "동결"]), effect: "금리 인상 → 성장주 부담." } },
  ],
};
// 업데이트 전 백엔드가 주던 예전 형식 (발표값·해설 없음) — 화면에 '-' 만 보이던 상황 재현용
export const CALENDAR_OLD = {
  source: "FRED", errors: [], updated_at: now,
  events: [{ date: day(-4), event: "미국 신규 실업수당 청구", country: "US", impact: "medium", actual: null, previous: null, estimate: null }],
};

// ---------- 퀀트 점수 · 시장 상태 · 예측 적중 기록 ----------
export const QUANT_ROW = {
  score: 9, pct: 87, grade: "A", factors: { rs: 92, trend: 85, updown: 70, lowvol: 40, high52: 88 },
  beat_rate: 57.4, bucket: "80~100", price: 177800, date: "2026-11-20", universe: 2412,
};
export const TRACK = { hit: 14, miss: 9, n: 23, accuracy: 60.9, conf_hit: 6, conf_n: 9, conf_accuracy: 66.7, live: 5, enough: true, days: 90 };
WATCHLIST[0].quant = QUANT_ROW;
WATCHLIST[0].track = TRACK;
WATCHLIST[2].track = { ...TRACK, hit: 3, miss: 1, n: 4, accuracy: 75, enough: false };
RECS.items[0].quant = QUANT_ROW;
RECS.items[0].track = TRACK;

const regimeVal = (s) => ["상승 추세", "상승 압박", "하락 추세"].map((st, i) => ({
  state: st, n: 300 - i * 50, up_rate: [62.1, 55.0, 48.3][i], avg_ret: [1.8, 0.6, -0.9][i], base_up_rate: 57.2,
  n_1y: 200, up_rate_1y: [80.0, 78.5, 64.5][i], avg_ret_1y: [9.0, 8.8, 8.8][i], base_up_rate_1y: 75.6, base_avg_ret_1y: 7.9 }));
const ETF_FX = { KOSPI: ["069500", "KODEX 200", "KRW", 89455], KOSDAQ: ["229200", "KODEX 코스닥150", "KRW", 12420],
  SPX: ["360750", "TIGER 미국S&P500", "KRW", 25105], NASDAQ: ["133690", "TIGER 미국나스닥100", "KRW", 162340] };
const etfFx = (key, action) => ({ symbol: ETF_FX[key][0], name: ETF_FX[key][1], currency: ETF_FX[key][2], action,
  headline: action === "관망" ? "관망 — 지난 25년 지수 연 +0.2%로 오래 들고 있어도 거의 안 올랐음 · 다른 지수 ETF 우선" : `${action} — 사서 오래 보유`,
  reasons: ["2000년 이후 이 상태일 때 사면 1년 뒤 오른 비율 78.5% (평소 75.6%)", "매도 추천 없음 — 테스트"],
  buy_price: ETF_FX[key][3], price_date: "2026-11-20", buy_note: "전날 종가 근처에서 사기 — 테스트" });
const reg = (key, name, market, state, extra = {}) => ({
  key, name, market, ticker: "^X", state, advice: `${state} 설명`, as_of: "2026-11-20", close: 2500, vs_ma50: -2.1, vs_ma200: state === "하락 추세" ? -4.2 : 3.3,
  ma200_up: state !== "하락 추세", dist_days: 3, since: "2026-11-02", days_in_state: 14, validation: regimeVal(), horizon_days: 20,
  period: ["2000-01-03", "2026-11-20"], hold_cagr: 6.2, etf: etfFx(key, key === "KOSDAQ" ? "관망" : key === "NASDAQ" ? "분할 매수" : "매수"), ...extra,
});
export const REGIME = {
  items: {
    KOSPI: reg("KOSPI", "코스피", "KR", "상승 압박"),
    KOSDAQ: reg("KOSDAQ", "코스닥", "KR", "하락 추세"),
    SPX: reg("SPX", "S&P 500", "US", "상승 추세"),
    NASDAQ: reg("NASDAQ", "나스닥 종합", "US", "상승 추세", { dist_days: null }),
  },
  rules: { dist_window: 25, dist_drop_pct: -0.2, dist_warn: 5 }, updated_at: now, refreshing: false,
};

export const QUANT = {
  quant: {
    date: "2026-11-20", universe: 2412, horizon_days: 20, useful: true, long: true, history_from: "2024-11-12", history_days: 498, sample_step: 5,
    weights: { rs: 0.35, trend: 0.25, updown: 0.1, lowvol: 0.05, high52: 0.25 },
    ic: { rs: 0.041, trend: 0.03, updown: 0.012, lowvol: 0.006, high52: 0.03 },
    validation: {
      train: ["2024-11-12", "2025-09-24"], test: ["2025-10-27", "2026-10-22"], ic: 0.035, spread: 2.41, n: 52000,
      train_days: 216, test_days: 246, sample_dates: 50,
      train_weights: {},
      buckets: [
        { range: "80~100", lo: 80, hi: 100, n: 10400, beat_rate: 56.2, avg_excess: 1.21 },
        { range: "60~80", lo: 60, hi: 80, n: 10400, beat_rate: 52.0, avg_excess: 0.4 },
        { range: "40~60", lo: 40, hi: 60, n: 10400, beat_rate: 49.8, avg_excess: -0.1 },
        { range: "20~40", lo: 20, hi: 40, n: 10400, beat_rate: 47.9, avg_excess: -0.5 },
        { range: "0~20", lo: 0, hi: 20, n: 10400, beat_rate: 45.1, avg_excess: -1.2 },
      ],
    },
    factors: [
      { key: "rs", name: "모멘텀(RS)", about: "최근 3·6·9·12개월 수익률 가중" }, { key: "trend", name: "추세", about: "이평 정배열" },
      { key: "updown", name: "거래량 매집", about: "상승일/하락일 거래량" }, { key: "lowvol", name: "안정성", about: "저변동성" },
      { key: "high52", name: "고점 근접", about: "200일 고점 대비" },
    ],
    top: [
      { symbol: "005930", name: "삼성전자", ...QUANT_ROW, themes: [{ name: "반도체" }], accum: 55 },
      { symbol: "000660", name: "SK하이닉스", ...QUANT_ROW, score: 10, pct: 95, grade: "A+", themes: [], accum: null },
      { symbol: "035420", name: "NAVER", ...QUANT_ROW, score: 6, pct: 55, grade: "B", beat_rate: 49.8, themes: [], accum: 30 },
    ],
  },
  error: null, status: { running: false, done: 0, total: 0, stale: false }, base_date: "2026-11-20",
  sources: { flow_history: { running: false, done: 0, total: 0, symbols: 1900, message: null },
             fundamentals: { running: false, done: 0, total: 0, kr_symbols: 2100, message: null } },
};

export const SURGE = {
  market: "KR", date: "2026-12-03", universe: 785,
  themes: [{ name: "보안주(정보)", ret20: 52.1, members: 12, leaders: [{ symbol: "456010", name: "아이씨티케이", price: 12000, ret1: 3.2, ret20: 120.5, vol_x: 2.1, high_gap: -1.0 }] }],
  signals: [
    { key: "near_high", label: "52주 고점 근접 + 20일 상승 상위", desc: "52주 최고가의 95% 위 + 20일 수익률 상위 20%", count: 16,
      items: [{ symbol: "456010", name: "아이씨티케이", price: 12000, ret1: 3.2, ret20: 120.5, vol_x: 2.1, high_gap: -1.0 }],
      stats: { mean20: 1.3, hit: 42, n: 31269, period: "2024~2026" } },
    { key: "chase", label: "오늘 급등", desc: "당일 +15% 이상 (미국 +10%) — 다음 날 따라 사는 경우", count: 27,
      items: [{ symbol: "115500", name: "케이씨에스", price: 9000, ret1: 29.9, ret20: 80.1, vol_x: 12.5, high_gap: 0 },
        { symbol: "277810", name: "레인보우로보틱스", price: 255000, ret1: 22.8, ret20: 127.3, vol_x: 12.8, high_gap: 0 }],
      stats: { mean20: -5.41, hit: 30, n: 10309, period: "2023~2026" } },
  ],
};

// 매수 추천 (/api/buy-now) — buy_now.view() 와 같은 모양
const bnItem = (symbol, name, price, chg, status, extra = {}) => ({
  symbol, name, price, change_pct: chg, score: 72, prob: 61, quant: 80, grade: "A", lrank: null, tags: [],
  status, levels: { buy_price: Math.round(price * 0.98), buy_low: Math.round(price * 0.97), buy_high: Math.round(price * 0.99),
                    buy_comment: "약상승 — 20일선 부근까지 눌리면 매수", target_price: Math.round(price * 1.06), stop_loss: Math.round(price * 0.93) },
  rule_stop: Math.round(price * 0.93), rule_target: Math.round(price * 1.15), max_hold: 20, confirmed: true, ...extra,
});
const ST = {
  buy: { key: "buy", label: "지금 매수", note: "지금 가격이 적정가 범위 안 — 2~3번 나눠서" },
  limit: { key: "limit", label: "적정가 대기", note: "적정가 1,161,300원 (지금보다 -2.0%) 에 지정가로 걸어 두기" },
  chase: { key: "chase", label: "쫓지 않음", note: "오늘 +4.2% 올라 지금 사면 비쌈 — 적정가 170,030원 근처로 내려오면" },
};
export const BUY_NOW_KR = {
  result: {
    market: "KR", mode: "intraday", base_date: day(0), at: `${day(0)}T10:20:00+09:00`, regime: "하락 추세", events: ["옵션 만기"],
    notes: [], errors: [], universe: 64, strategy: { key: "half_long", label: "반반(장기) — 지수 ETF 50% + 장기 AI 50%" },
    picks: [
      bnItem("069500", "KODEX 200", 52000, 0.4, ST.buy, { core: true, weight_pct: 50, rule_stop: null, rule_target: null, max_hold: null, reason: "운용 방식 '반반(장기)' — 지수 ETF 를 자산의 50% 까지" }),
      bnItem("000660", "SK하이닉스", 1185000, 2.6, ST.limit, { lrank: 1, weight_pct: 5, rule_stop: null, rule_target: null, max_hold: null,
        reason: "장기 순위 1위/1912 — 1년 모멘텀 +210% · 변동성 연 45% · 52주 고점 대비 -3%", confirmed: false }),
    ],
    short: [bnItem("005930", "삼성전자", 173500, 4.2, ST.chase, { tags: ["쌍끌이 3일"] })],
    short_rule: { buy_score: 60, min_prob: 55, trend_filter: true, stop_pct: 7, take_pct: 15, max_hold: 20 },
  },
  running: false, error: null, phase: "open", interval_min: 10, next_at: `${day(0)}T10:30+09:00`, can_refresh: true,
};
export const BUY_NOW_US = {
  result: {
    market: "US", mode: "close", base_date: day(-1), at: `${day(0)}T06:15:00-05:00`, regime: "상승 추세", events: [], notes: [], errors: [],
    universe: 40, strategy: { key: "etf", label: "지수 ETF 보유" },
    picks: [bnItem("SPY", "SPDR S&P 500 ETF", 590.12, 0.3, ST.buy, { core: true, weight_pct: 99.5, rule_stop: null, rule_target: null, max_hold: null })],
    short: [], short_rule: { buy_score: 60, min_prob: 55, trend_filter: true, stop_pct: 7, take_pct: 15, max_hold: 20 },
  },
  running: false, error: null, phase: "closed", interval_min: 10, next_at: null, can_refresh: true,
};
