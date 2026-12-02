"""장기 AI — '내일 오를까'가 아니라 '앞으로 몇 달~1년 시장보다 나을까'로 종목 순위 (사용자 요청 2026-12-02 '장기적으로 오를까').

순위 = 세 요인 백분위의 평균 (그날 종가까지의 일봉만 — 미래 데이터 없음):
  - 1년 모멘텀: 12개월 전 → 1개월 전 수익률 (최근 1개월은 되돌림이 많아 뺌)
  - 안정성: 최근 1년 하루 등락률의 표준편차가 작을수록 높음
  - 52주 고점 근접: 현재가 ÷ 최근 252거래일 최고가
매매(paper_engine 'long'·'half_long'): 상위 TOP 종목을 같은 금액씩 사서 들고 있다가 순위가 KEEP 위 밖으로 밀리면 팔고
다음 순위 종목으로 채움. 손절·목표가·보유일 없음.

근거 (Yahoo 일봉 2007~2026, 2005년 전부터 거래된 종목만, 비용 반영 — docs/ai-decision.md '장기 AI'):
  국내 196종목: 같은 종목 동일 비중 대비 연 −1.5~+3.0%p (표본·점검 주기 16칸 중 14칸 +), 최대 낙폭 −43% vs −53%.
  앱 엔진(pe.simulate) 20년: 반반(장기) 연 11.7% vs 지금 반반 7.8% vs KODEX 200 8.7%.
  미국 227종목: 같은 조합이 동일 비중보다 연 −5~−7%p (모든 표본) → 미국에는 넣지 않음 (MARKETS).
  장기 보유 분석 점수(5년 이익 확률·지수 이긴 비율 — longterm.py)는 국내에서 동일 비중보다 연 −5~−14%p 라 순위에 안 씀."""
import math

import numpy as np
import pandas as pd

MARKETS = ("KR",)          # 검증을 통과한 시장만
TOP = 10                   # 보유 종목 수
KEEP = 20                  # 이 순위 밖으로 밀리면 교체
MIN_BARS = 253             # 1년 모멘텀·변동성·52주 고점에 필요한 일봉
MIN_TV = {"KR": 1e9, "US": 1e7}   # 20일 평균 거래대금 하한 (검증 표본과 같게 — 거래가 적은 종목 제외)
FACTORS = [("mom", "1년 모멘텀"), ("stab", "안정성"), ("high", "52주 고점 근접")]


def factor_frame(candles: list) -> pd.DataFrame | None:
    """일봉 → 날짜별 요인 원값 (그날 종가까지). 일봉이 MIN_BARS 보다 적으면 None"""
    if len(candles) < MIN_BARS:
        return None
    c = pd.Series([float(x["close"]) for x in candles], dtype=float)
    v = pd.Series([float(x.get("volume") or 0) for x in candles], dtype=float)
    lr = np.log(c.where(c > 0)).diff()
    f = pd.DataFrame({
        "date": [str(x["date"])[:10] for x in candles],
        "mom": c.shift(21) / c.shift(252) - 1,
        "stab": -lr.rolling(252, min_periods=200).std(),
        "high": c / c.rolling(252, min_periods=200).max(),
        "tv20": (c * v).rolling(20).mean(),
    })
    return f.replace([np.inf, -np.inf], np.nan)


def _last_values(candles: list) -> dict | None:
    f = factor_frame(candles)
    if f is None:
        return None
    r = f.iloc[-1]
    if any(pd.isna(r[k]) for k, _ in FACTORS):
        return None
    return {"mom": float(r["mom"]), "stab": float(r["stab"]), "high": float(r["high"]), "tv20": float(r["tv20"] or 0)}


def rank_table(values: dict, market: str) -> dict:
    """{종목: 요인 원값} → {종목: {lscore 1~99, lrank 1~, mom·vol·high 표시값, n}} — 거래대금 하한 미만은 순위에서 뺌"""
    rows = {s: v for s, v in values.items() if v and (v.get("tv20") is None or v["tv20"] >= MIN_TV[market])}
    if len(rows) < 2:
        return {}
    df = pd.DataFrame(rows).T[[k for k, _ in FACTORS]].astype(float)
    comp = df.rank(pct=True).mean(axis=1)
    pct = comp.rank(pct=True)
    order = comp.sort_values(ascending=False, kind="mergesort")
    rank = {s: i + 1 for i, s in enumerate(order.index)}
    n = len(df)
    out = {}
    for s in df.index:
        v = rows[s]
        out[s] = {"lscore": int(round(1 + float(pct[s]) * 98)), "lrank": rank[s], "ln": n,
                  "lmom": round(v["mom"] * 100, 1), "lvol": round(-v["stab"] * math.sqrt(252) * 100, 1),
                  "lhigh": round((v["high"] - 1) * 100, 1)}
    return out


def panel(stocks: dict, market: str, from_date: str, to_date: str = "9999") -> dict:
    """과거 시뮬레이션·실시간 후보용: 날짜마다 주어진 종목끼리 순위 → {(날짜, 종목): rank_table 행}"""
    frames = []
    for sym, s in stocks.items():
        f = factor_frame(s["candles"])
        if f is None:
            continue
        f = f[(f["date"] >= from_date) & (f["date"] <= to_date)].dropna(subset=[k for k, _ in FACTORS])
        if len(f):
            frames.append(f.assign(symbol=sym))
    if not frames:
        return {}
    df = pd.concat(frames, ignore_index=True)
    out = {}
    for d, g in df.groupby("date", sort=True):
        vals = {r.symbol: {"mom": r.mom, "stab": r.stab, "high": r.high, "tv20": r.tv20} for r in g.itertuples()}
        for sym, row in rank_table(vals, market).items():
            out[(d, sym)] = row
    return out


_kr_cache = {"mtime": None, "table": {}, "date": None}


def _kr_table() -> dict:
    """국내 전 종목 순위 (매집 탐지 스캔이 저장한 약 3년 일봉 kr_daily.pkl, 마지막 날짜가 같은 종목끼리) — 파일이 바뀔 때만 다시 계산"""
    from app.services import accumulation
    try:
        mt = accumulation._DAILY.stat().st_mtime
    except OSError:
        return {}
    if _kr_cache["mtime"] == mt:
        return _kr_cache["table"]
    daily = accumulation._load_daily()
    last = max((int(v["d"][-1]) for v in daily.values() if len(v["d"])), default=None)
    vals = {}
    for sym, v in daily.items():
        if len(v["d"]) < MIN_BARS or int(v["d"][-1]) != last:
            continue
        x = v["x"]
        cs = [{"date": str(d), "close": float(c), "volume": float(vol)} for d, c, vol in zip(v["d"][-MIN_BARS:], x[-MIN_BARS:, 3], x[-MIN_BARS:, 4])]
        lv = _last_values(cs)
        if lv:
            vals[sym] = lv
    table = rank_table(vals, "KR")
    d = str(last) if last else None
    _kr_cache.update(mtime=mt, table=table, date=f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else None)
    return table


def kr_table() -> dict:
    return _kr_table()   # 테스트는 이것만 바꿈 (실제 app/data 를 안 읽게)


def kr_date() -> str | None:
    return _kr_cache["date"]


def reason(row: dict) -> str:
    """판단 사유 한 줄"""
    return (f"장기 순위 {row['lrank']}위/{row['ln']} — 1년 모멘텀 {row['lmom']:+.0f}% · 변동성 연 {row['lvol']:.0f}% · "
            f"52주 고점 대비 {row['lhigh']:+.0f}%")
