"""시장 상태 (CAN SLIM 의 'M' — 시장 방향) — 지수가 상승 추세인지, 매도 압력(분산일)이 쌓이는지

- 추세: 지수 vs 50일선·200일선, 200일선 기울기(20거래일 전 대비)
- 분산일(distribution day): 최근 25거래일 중 지수가 0.2% 이상 내렸는데 거래량은 전날보다 많은 날 (큰손 매도 흔적, IBD 방식).
  지수 거래량이 없는 데이터면 분산일은 계산하지 않음 (None)
- 상태: 상승 추세(지수 > 50일선 > 200일선, 200일선 상승, 분산일 4일 이하) / 하락 추세(지수 < 200일선) / 그 외 상승 압박
- 검증: 지난 몇 년 동안 날마다 상태를 매기고 20거래일 뒤 지수 수익률을 상태별로 비교 (그날까지 데이터만으로 상태 판단)

예측 확률에는 넣지 않고 경고·참고로만 씀 (학습 모델 특징값으로 넣으려면 백테스트 검증부터).

지수 ETF 추천 (사용자 요청 2026-12-04, `etf_advice`) — 2001~2026 검증(docs/ai-decision.md '지수 ETF 추천')에서
상태로 사고팔기(200일선·100/60/30%)·적립 금액 조절·지정가로 싸게 사기 모두 '그냥 보유·지금 가격에 사기'보다 못했음 →
추천은 '매수(보유)' 또는 '분할 매수', 매도 추천 없음, 추천 매수가 = 전날 종가 근처. 지수 장기 수익이 낮으면 '관망'.
"""
import logging
from datetime import date

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

INDICES = {"KOSPI": ("^KS11", "코스피", "KR"), "KOSDAQ": ("^KQ11", "코스닥", "KR"),
           "SPX": ("^GSPC", "S&P 500", "US"), "NASDAQ": ("^IXIC", "나스닥 종합", "US")}
HORIZON = 20
DIST_WINDOW, DIST_DROP, DIST_WARN = 25, -0.002, 5
STATES = ["상승 추세", "상승 압박", "하락 추세"]
# 지수마다 추천하는 ETF (Yahoo 티커, 이름, 통화) — 미국 지수도 ISA 계좌에서 사는 국내 상장 ETF (사용자 요청 2026-12-04)
ETFS = {"KOSPI": ("069500.KS", "KODEX 200", "KRW"), "KOSDAQ": ("229200.KS", "KODEX 코스닥150", "KRW"),
        "SPX": ("360750.KS", "TIGER 미국S&P500", "KRW"), "NASDAQ": ("133690.KS", "TIGER 미국나스닥100", "KRW")}
VALID_FROM = "2000-01-01"   # 상태별 검증·장기 수익률 계산 시작 (지수 전체 기록을 받되 2000년 이후로 비교)
YEAR = 250
WEAK_CAGR = 3.0             # 지수 장기 연 수익률이 이보다 낮으면 ETF 추천은 '관망'
SPLIT_GAP = 2.0             # 이 상태의 1년 뒤 오른 비율이 평소보다 이만큼(%p) 넘게 낮으면 '분할 매수'
ADVICE = {
    "상승 추세": "지수가 50일·200일선 위에서 오르는 중 — 매수 신호를 따르기 좋은 환경",
    "상승 압박": "추세는 살아 있지만 50일선 아래로 밀렸거나 매도 흔적(분산일)이 쌓임 — 신규 매수는 줄이고 손절가 엄수",
    "하락 추세": "지수가 200일선 아래 — 개별 종목 상승 신호도 잘 안 맞는 시기, 현금 비중·분할 매수",
}


def regime_frame(candles: list) -> pd.DataFrame:
    """지수 일봉 → 날짜별 상태 (각 날짜는 그날까지의 데이터만)"""
    df = pd.DataFrame(candles)
    c, v = df["close"].astype(float), df["volume"].astype(float).fillna(0)
    out = pd.DataFrame({"date": df["date"].astype(str).str[:10], "close": c})
    out["ma50"], out["ma200"] = c.rolling(50).mean(), c.rolling(200).mean()
    out["ma200_up"] = out["ma200"] > out["ma200"].shift(20)
    ret = c.pct_change()
    has_vol = (v > 0).rolling(DIST_WINDOW).sum() >= DIST_WINDOW - 2
    dist = ((ret <= DIST_DROP) & (v > v.shift(1))).astype(float).rolling(DIST_WINDOW).sum()
    out["dist"] = dist.where(has_vol)
    up = (c > out["ma50"]) & (out["ma50"] > out["ma200"]) & out["ma200_up"] & ~(out["dist"] >= DIST_WARN)
    down = c < out["ma200"]
    out["state"] = np.where(out["ma200"].isna(), None, np.where(down, "하락 추세", np.where(up, "상승 추세", "상승 압박")))
    out["fwd20"] = c.shift(-HORIZON) / c - 1          # 검증 전용
    out["fwd250"] = c.shift(-YEAR) / c - 1            # 검증 전용 (ETF 추천: 1년 뒤)
    return out


def validate(f: pd.DataFrame) -> list:
    f = f[f["state"].notna()]
    g = f.dropna(subset=["fwd20"])
    y = f.dropna(subset=["fwd250"])
    up = lambda x, col: round(float((x[col] > 0).mean()) * 100, 1) if len(x) else None   # noqa: E731
    avg = lambda x, col: round(float(x[col].mean()) * 100, 2) if len(x) else None        # noqa: E731
    rows = []
    for s in STATES:
        x, x1 = g[g["state"] == s], y[y["state"] == s]
        rows.append({"state": s, "n": int(len(x)), "up_rate": up(x, "fwd20"), "avg_ret": avg(x, "fwd20"), "base_up_rate": up(g, "fwd20"),
                     "n_1y": int(len(x1)), "up_rate_1y": up(x1, "fwd250"), "avg_ret_1y": avg(x1, "fwd250"),
                     "base_up_rate_1y": up(y, "fwd250"), "base_avg_ret_1y": avg(y, "fwd250")})
    return rows


def last_closed_session(market: str, now=None) -> date:
    """종가가 나온 마지막 거래일 — 장중이면 어제(직전 거래일). 일봉 기준 판단이라 장중에 '최신 아님' 경고를 띄우지 않으려고"""
    from datetime import datetime, timedelta
    from app.services.market_calendar import _TZ, is_trading_day, session_hours
    now = (now or datetime.now(_TZ[market])).astimezone(_TZ[market])
    d = now.date()
    if is_trading_day(market, d) and now.hour * 60 + now.minute > session_hours(market, d)[1]:
        return d
    d -= timedelta(days=1)
    while not is_trading_day(market, d):
        d -= timedelta(days=1)
    return d


def summarize(key: str, candles: list, expect_date: date | None = None) -> dict:
    ticker, name, market = INDICES[key]
    if len(candles) < 220:
        return {"key": key, "name": name, "market": market, "error": f"지수 일봉 부족 ({len(candles)}개, 220개 이상 필요)"}
    f = regime_frame(candles)
    last = f.iloc[-1]
    v = f[f["date"] >= VALID_FROM] if (f["date"] >= VALID_FROM).sum() > 220 else f
    v = v[v["ma200"].notna()]
    pct = lambda a, b: round((a / b - 1) * 100, 2) if b and not pd.isna(b) else None   # noqa: E731
    # 최근 상태가 바뀐 날 (며칠째 이 상태인지)
    states = f["state"].tolist()
    since = len(states) - 1
    while since > 0 and states[since - 1] == states[-1]:
        since -= 1
    out = {
        "key": key, "name": name, "market": market, "ticker": ticker,
        "state": last["state"], "advice": ADVICE.get(last["state"]), "as_of": last["date"],
        "close": round(float(last["close"]), 2),
        "vs_ma50": pct(last["close"], last["ma50"]), "vs_ma200": pct(last["close"], last["ma200"]),
        "ma200_up": bool(last["ma200_up"]), "dist_days": None if pd.isna(last["dist"]) else int(last["dist"]),
        "since": f.iloc[since]["date"], "days_in_state": len(states) - since,
        "validation": validate(v), "horizon_days": HORIZON,
        "period": [v["date"].iloc[0], v["date"].iloc[-1]],
        "hold_cagr": _cagr(v),
    }
    if expect_date and last["date"] < expect_date.isoformat():
        out["stale"] = f"Yahoo 지수 데이터가 {last['date']} 기준 — 최신 거래일({expect_date.isoformat()}) 아님"
    return out


def _cagr(f: pd.DataFrame):
    """검증 기간 동안 지수를 그냥 들고 있었을 때 연 수익률(%)"""
    days = (pd.Timestamp(f["date"].iloc[-1]) - pd.Timestamp(f["date"].iloc[0])).days
    if days < 365 or f["close"].iloc[0] <= 0:
        return None
    return round(((f["close"].iloc[-1] / f["close"].iloc[0]) ** (365.25 / days) - 1) * 100, 2)


def etf_advice(item: dict, etf_candles: list | None, closed: date | None = None) -> dict | None:
    """지수 상태 → 그 지수 ETF 추천 (매수 / 분할 매수 / 관망) + 추천 매수가(전날 종가 근처). 매도 추천은 하지 않음(검증 미달)"""
    if item.get("error") or item["key"] not in ETFS:
        return None
    sym, name, cur = ETFS[item["key"]]
    row = next((r for r in item["validation"] if r["state"] == item["state"]), {})
    s1, b1 = row.get("up_rate_1y"), row.get("base_up_rate_1y")
    years = (pd.Timestamp(item["period"][1]) - pd.Timestamp(item["period"][0])).days / 365.25
    cagr = item.get("hold_cagr")
    reasons = []
    if cagr is not None and years >= 10 and cagr < WEAK_CAGR:
        action = "관망"
        headline = f"관망 — 지난 {years:.0f}년 지수 연 {cagr:+.1f}%로 오래 들고 있어도 거의 안 올랐음 · 다른 지수 ETF 우선"
    elif s1 is not None and b1 is not None and s1 < b1 - SPLIT_GAP:
        action = "분할 매수"
        headline = "분할 매수 — 몇 달에 나눠서 사서 오래 보유"
    else:
        action = "매수"
        headline = "매수 — 사서 오래 보유"
    if s1 is not None and b1 is not None:
        reasons.append(f"{item['period'][0][:4]}년 이후 '{item['state']}'일 때 사면 1년 뒤 오른 비율 {s1}% (평소 {b1}%), "
                       f"평균 {row['avg_ret_1y']:+.1f}% (평소 {row['base_avg_ret_1y']:+.1f}%)")
    if cagr is not None:
        reasons.append(f"그냥 들고 있었으면 연 {cagr:+.1f}% (지수 가격 기준, 배당 제외)")
    reasons.append("매도 추천 없음 — 2001년부터 시장 상태로 팔고 다시 샀으면 4개 지수 모두 그냥 보유보다 수익이 연 2~4%p 낮았음")
    if item["market"] == "US":
        reasons.append("국내 상장(원화) — 미국 지수 + 원·달러 환율을 같이 따라감, 미국 장은 한국 밤이라 다음 날 아침 가격에 반영")
    if item["market"] == "US" and item["state"] == "하락 추세":
        reasons.append("큰 하락이 걱정되면 일부만 줄이기 — 미국은 200일선 아래에서 줄였을 때 최대 낙폭이 절반쯤 (대신 수익도 줄었음)")
    # 추천 매수가 = 마지막으로 확정된 종가 (장중의 오늘 행은 아직 종가가 아님)
    done = [c for c in (etf_candles or []) if closed is None or str(c["date"])[:10] <= closed.isoformat()]
    last = done[-1:] or [None]
    price = round(float(last[0]["close"]), 2) if last[0] else None
    return {"symbol": sym.split(".")[0], "name": name, "currency": cur, "action": action, "headline": headline, "reasons": reasons,
            "buy_price": price, "price_date": str(last[0]["date"])[:10] if last[0] else None,
            "buy_note": ("전날 종가 근처에서 사기 — 더 낮게 지정가를 걸고 기다리면 과거엔 안 체결되고 올라 평균 0.1~0.4% 더 비싸게 샀음"
                         if price else "ETF 시세를 못 받아 추천 매수가 없음")}


async def get_all() -> dict:
    """4개 지수 상태 (yfinance 전체 일봉, 검증은 2000년부터) + 지수 ETF 추천. 지수별 실패는 그 지수에만 error, ETF 시세 실패는 추천 매수가만 없음"""
    from app.services.quote import batch_yf_history
    hist = await batch_yf_history([t for t, _, _ in INDICES.values()], "max")
    try:
        etf = await batch_yf_history([t for t, _, _ in ETFS.values()], "1mo")
    except Exception as e:   # 부가 정보 — 지수 상태는 그대로 보여 줌
        log.warning("지수 ETF 시세 실패: %s", e)
        etf = {}
    items = {}
    for key, (ticker, name, market) in INDICES.items():
        try:
            closed = last_closed_session(market)
            items[key] = summarize(key, hist.get(ticker) or [], closed)
            # ETF 는 모두 국내 상장 → 매수가는 국내 장 기준 확정 종가
            items[key]["etf"] = etf_advice(items[key], etf.get(ETFS[key][0]), last_closed_session("KR"))
        except Exception as e:
            items[key] = {"key": key, "name": name, "market": market, "error": f"시장 상태 계산 실패: {e}"}
    if all("error" in v for v in items.values()):
        raise RuntimeError("지수 데이터를 받지 못함 — " + " / ".join(v["error"] for v in items.values())[:300])
    return {"items": items, "rules": {"dist_window": DIST_WINDOW, "dist_drop_pct": DIST_DROP * 100, "dist_warn": DIST_WARN}}

