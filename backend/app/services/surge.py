"""급등주 레이더 (사용자 결정 2026-12-04 — AI 추천 '단기' 탭을 바꿈). 표시 전용 — AI 모의투자·KIS 판단에는 안 넣음.

오늘(마지막 종가) 기준으로 강한 종목·주도 테마·신고가 돌파를 보여주고, 신호마다 '과거에 이 신호가 뜬 뒤 20거래일 동안
같은 종목군(시장) 대비 평균 몇 %였는지'(비용 반영, 다음 날 시가에 샀다고 보고)를 같이 보여 줌 — 추격 매수 손해를 알리는 용도.
과거 통계 = 2026-12-02 검증 (국내 kr_daily.pkl 2023-11~2026-12 약 2,700종목 · 미국 Yahoo 2014~2026 약 300종목, 지금 살아 있는 종목만).
→ 어떤 신호도 튼튼하게 시장을 이기지 못함 (PROGRESS.md 2026-12-04 '급등주 레이더')."""
import asyncio

import numpy as np
import pandas as pd

from app.core.swr import SWRCache

MIN_TV = {"KR": 1e9, "US": 2e7}          # 20일 평균 거래대금 하한 (원 / 달러)
CHASE = {"KR": 0.15, "US": 0.10}         # '급등' 하루 상승률 기준
TOP = 15                                 # 신호마다 보여줄 종목 수
# (키, 이름, 설명, {시장: (20거래일 평균 초과 %, 이긴 비율 %, 건수, 기간)}) — 과거 검증 결과 (위 docstring)
SIGNALS = [
    ("near_high", "52주 고점 근접 + 20일 상승 상위", "52주 최고가의 95% 위 + 20일 수익률 상위 20%",
     {"KR": (1.30, 42, 31269, "2024~2026"), "US": (-0.55, 44, 93404, "2014~2026")}),
    ("theme", "주도 테마 안 강한 종목", "20일 평균 상승률 상위 10개 테마에서 테마 안 상위 절반",
     {"KR": (0.07, 39, 43215, "2023~2026")}),
    ("breakout", "거래량 돌파", "60일 신고가 + 거래량 20일 평균의 3배 + 당일 +5% 이상",
     {"KR": (-2.37, 34, 11371, "2024~2026"), "US": (0.24, 47, 1415, "2014~2026")}),
    ("chase", "오늘 급등", "당일 +15% 이상 (미국 +10%) — 다음 날 따라 사는 경우",
     {"KR": (-5.41, 30, 10309, "2023~2026"), "US": (1.38, 46, 3359, "2014~2026 (2023~25 만 +, 나머지 해 −)")}),
]


def _frames_kr() -> dict:
    from app.services import accumulation
    out = {}
    for s, v in accumulation._load_daily().items():
        if len(v["d"]) < 260:
            continue
        idx = pd.to_datetime(pd.Series(v["d"][-300:]).astype(str))
        out[s] = pd.DataFrame(v["x"][-300:], index=idx, columns=["o", "h", "l", "c", "v"]).astype(float)
    return out


def _frames_from_candles(hist: dict) -> dict:
    out = {}
    for s, cs in hist.items():
        if len(cs) < 260:
            continue
        df = pd.DataFrame(cs)
        df.index = pd.to_datetime(df["date"].astype(str).str[:10])
        out[s] = df.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"})[["o", "h", "l", "c", "v"]].astype(float)
    return out


def compute(frames: dict, market: str, names: dict, themes: list | None = None) -> dict:
    """frames {종목: OHLCV DataFrame(날짜 오름차순)} → 마지막 날짜의 레이더. 그날 종가까지만 사용"""
    if not frames:
        raise RuntimeError("일봉이 없음")
    C = pd.DataFrame({s: f["c"] for s, f in frames.items()}).sort_index()
    V = pd.DataFrame({s: f["v"] for s, f in frames.items()}).reindex(C.index)
    last = C.index[-1]
    C = C.loc[:, C.iloc[-1].notna()]            # 마지막 날 거래된 종목만 (거래정지 등 제외)
    V = V[C.columns]
    r1 = C.pct_change(fill_method=None)
    tv20 = (C * V).rolling(20).mean().iloc[-1]
    liquid = tv20 >= MIN_TV[market]
    ret20 = (C.iloc[-1] / C.iloc[-21] - 1).where(liquid)
    hi252 = C.rolling(252, min_periods=200).max().iloc[-1]
    hi60 = C.rolling(60).max().iloc[-1]
    vavg = V.rolling(20).mean().shift(1).iloc[-1]
    vx = V.iloc[-1] / vavg
    d1 = r1.iloc[-1]
    q80 = ret20.quantile(0.8)

    def row(s):
        return {"symbol": s, "name": names.get(s) or s, "price": round(float(C[s].iloc[-1]), 4),
                "ret1": round(float(d1[s]) * 100, 1), "ret20": round(float(ret20[s]) * 100, 1),
                "vol_x": round(float(vx[s]), 1) if np.isfinite(vx[s]) else None,
                "high_gap": round(float(C[s].iloc[-1] / hi252[s] - 1) * 100, 1) if np.isfinite(hi252[s]) else None}

    hits = {
        "near_high": liquid & (C.iloc[-1] >= hi252 * 0.95) & (ret20 >= q80),
        "breakout": liquid & (C.iloc[-1] >= hi60) & (vx >= 3) & (d1 >= 0.05),
        "chase": liquid & (d1 >= CHASE[market]),
    }
    themes_out = []
    if themes:
        rows = []
        for th in themes:
            mem = [s for s in th["symbols"] if s in ret20.index and pd.notna(ret20[s])]
            if len(mem) >= 4:
                rows.append((th["name"], float(ret20[mem].mean()), mem))
        rows.sort(key=lambda x: -x[1])
        lead = pd.Series(False, index=C.columns)
        for name, avg, mem in rows[:10]:
            med = ret20[mem].median()
            strong = [s for s in mem if ret20[s] >= med]
            lead[strong] = True
            themes_out.append({"name": name, "ret20": round(avg * 100, 1), "members": len(mem),
                               "leaders": [row(s) for s in sorted(strong, key=lambda s: -ret20[s])[:5]]})
        hits["theme"] = lead & liquid
    sort_key = {"near_high": ret20, "theme": ret20, "breakout": d1, "chase": d1}
    signals = []
    for key, label, desc, stats in SIGNALS:
        if key not in hits or market not in stats:
            continue
        m = hits[key].fillna(False)
        syms = sorted(m[m].index, key=lambda s: -float(sort_key[key][s]))
        mean, hit, n, period = stats[market]
        signals.append({"key": key, "label": label, "desc": desc, "count": len(syms), "items": [row(s) for s in syms[:TOP]],
                        "stats": {"mean20": mean, "hit": hit, "n": n, "period": period}})
    return {"market": market, "date": str(last.date()), "universe": int(liquid.sum()), "themes": themes_out, "signals": signals}


async def _build(market: str) -> dict:
    from app.services import stock_master
    if market == "KR":
        import json
        from pathlib import Path
        frames = await asyncio.to_thread(_frames_kr)
        try:
            themes = json.loads((Path(__file__).resolve().parents[1] / "data" / "themes.json").read_text(encoding="utf-8"))["themes"]
        except (OSError, ValueError, KeyError):
            themes = []
    else:
        from app.services.quote import batch_yf_history
        from app.services.backtest import US_TRAIN_EXTRA
        from app.api.routes.stocks import US_LONGTERM, US_SHORTTERM_EXTRA   # 순환 import 방지
        tickers = sorted({c["symbol"] for c in US_LONGTERM + US_SHORTTERM_EXTRA} | set(US_TRAIN_EXTRA))
        frames = _frames_from_candles(await batch_yf_history(tickers, "2y"))
        themes = None
    if not frames:
        raise RuntimeError("국내 전 종목 일봉 파일이 아직 없음 (매집 탐지 스캔이 처음 받는 중)" if market == "KR" else "Yahoo 일봉을 못 받음")
    names = {s: (stock_master.get(market, s) or {}).get("name") or s for s in frames}
    return await asyncio.to_thread(compute, frames, market, names, themes)


_cache = SWRCache("surge", fresh=30 * 60, max_stale=24 * 3600)


async def get(market: str) -> dict:
    return await _cache.get(market, lambda: _build(market))
