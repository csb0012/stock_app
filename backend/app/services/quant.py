"""퀀트 점수 (국내 전 종목) — Seeking Alpha Quant Rating · TipRanks Smart Score · IBD RS Rating 방식을 참고한 '요인 등급'

다른 사이트들이 하는 것 → 여기서 하는 것
- 요인별 등급(A~F)을 **같은 날 전 종목 안의 순위(백분위)** 로 매김 (절대값이 아니라 상대 비교 — Quant Rating 방식)
- 모멘텀 = IBD RS Rating 식 가중 수익률(최근 분기 가중)을 전 종목 백분위 1~99 로
- 종합 점수 1~10 (Smart Score 식). 요인 가중치는 손으로 정하지 않고 **과거에 실제로 맞았던 정도(순위 상관, IC)** 로 정함
- 맞는지 확인: 앞쪽 기간으로 가중치를 정하고 **뒤쪽(처음 보는) 기간**에서 점수 구간별 20거래일 뒤 성과를 잼
  (Danelfin 처럼 '시장 대비' 확률: 20거래일 뒤 수익률이 그날 전 종목 중간값보다 높았던 비율)

모든 요인은 그날까지의 일봉만 사용 (미래 데이터 미사용). 20거래일 뒤 수익률(fwd20)은 검증에만 쓰고 점수 계산에는 안 씀.
데이터: 매집 탐지 스캔이 받는 국내 전 종목 일봉 약 3년(accumulation.QUANT_CANDLES, 디스크에 쌓아 두고 매일 새 봉만 받음).
긴 버전(long=True, 사용자 요청 2026-12-01 — 화면의 퀀트 점수): RS = 3·6·9·12개월(0.4/0.2/0.2/0.2, IBD 방식), 52주(252일) 고저,
  추세 = 50/150/200일선 (미너비니 추세 조건). 1년 치가 있어야 점수(상장 1년 미만 종목은 없음).
짧은 버전(기본 — AI 모의투자 과거 시뮬레이션·대가 AI 필터처럼 일봉을 200개 안팎만 받는 곳): RS 1·3·6개월, 200일 고저.
검증·비중은 결과가 난 날짜 중 5거래일마다 1개(SAMPLE_STEP)로 계산 — 메모리를 줄이려고 (20거래일 결과는 이웃 날과 거의 겹쳐 정보가 비슷함).
"""
import math

import numpy as np
import pandas as pd

HORIZON = 20
MIN_TV = 1e8                  # 20일 평균 거래대금 1억 원 미만은 순위에서 제외 (매집 탐지와 같은 기준)
MIN_ROWS = 127                # 짧은 버전: 6개월 수익률(126일) 계산 가능부터
MIN_ROWS_LONG = 253           # 긴 버전: 12개월 수익률(252일) 계산 가능부터
SAMPLE_STEP = 5               # 검증·비중 계산에 쓰는 과거 날짜 간격 (거래일)
FACTORS = [
    # key, 이름, 설명 (긴 버전 — 화면의 퀀트 점수)
    ("rs", "모멘텀(RS)", "최근 3·6·9·12개월 수익률 가중(0.4·0.2·0.2·0.2) — IBD 상대강도 방식, 1년 수익률 포함"),
    ("trend", "추세", "주가 > 50일선 > 150일선 > 200일선, 200일선 상승, 52주 고점에서 25% 안, 52주 저점보다 30% 위 (충족 개수)"),
    ("updown", "거래량 매집", "최근 50일 상승일 거래량 ÷ 하락일 거래량 (IBD 매집/분산 방식)"),
    ("lowvol", "안정성", "최근 60일 하루 등락률의 표준편차가 작을수록 높음 (저변동성)"),
    ("high52", "고점 근접", "52주(252거래일) 최고가 대비 현재가 (52주 신고가 근접 효과)"),
]
FACTORS_SHORT = {   # 짧은 버전으로 계산한 표일 때 설명 (일봉이 1년 치보다 적게 들어온 경우)
    "rs": "최근 1·3·6개월 수익률 가중(0.2·0.4·0.4) — 일봉이 1년 치보다 적어 12개월은 못 봄",
    "trend": "주가 > 50일선 > 120일선, 120일선 상승, 200일 고점에서 25% 안, 200일 저점보다 30% 위 (충족 개수)",
    "high52": "200일 최고가 대비 현재가",
}
KEYS = [k for k, _, _ in FACTORS]
# 일봉 밖에서 오는 요인 — 과거 값이 '그날 알려진 것'으로만 만들어짐 (fundamentals·flows). 검증 날짜가 모자라면 비중 0 (쌓는 중)
EXTRA_FACTORS = [
    ("value", "가치(저PER·저PBR)", "그날 알려진 최근 4분기(없으면 최근 연간) 이익·순자산 대비 주가가 쌀수록 높음 (E/P·B/P 백분위 평균, 실적은 공시 기한 뒤부터 반영)"),
    ("quality", "수익성(ROE·이익률)", "최근 4분기(없으면 최근 연간) ROE·영업이익률이 높을수록 높음"),
    ("flow", "수급(외국인+기관)", "전날까지 5거래일 외국인+기관 순매수 금액 ÷ 거래대금 (쌍끌이일수록 높음)"),
]
EXTRA_KEYS = [k for k, _, _ in EXTRA_FACTORS]
MIN_EXTRA_DATES = 40          # 일봉 밖 요인은 20거래일 뒤 결과가 나온 날이 이만큼(거래일) 쌓여야 비중을 줌 (5거래일마다 쓰면 8개)
HIST_SAMPLES = 32            # 과거 점수 기록(history): 최근 표본 날짜 32개 (5거래일마다 → 약 160거래일)
HIST_REWEIGHT = 4            # 과거 점수의 요인 비중은 표본 날짜 4개(약 20거래일)마다, 그날까지 결과가 난 날짜로만 다시 정함
BUCKETS = [(80, 100), (60, 80), (40, 60), (20, 40), (0, 20)]
GRADES = [(90, "A+"), (80, "A"), (65, "B+"), (50, "B"), (35, "C"), (20, "D"), (0, "F")]


def grade(pct: float) -> str:
    for th, g in GRADES:
        if pct >= th:
            return g
    return "F"


def factor_frame(candles: list, long: bool = False) -> pd.DataFrame:
    """일봉 → 날짜별 요인 원값 (각 행은 그날까지의 데이터만). MIN_ROWS(긴 버전 MIN_ROWS_LONG) 전 행은 버림.
    long=True: 12개월 RS·52주 고저·150/200일선 (화면의 퀀트 점수), 기본: 6개월 RS·200일 고저 (시뮬레이션 등)"""
    df = pd.DataFrame(candles)
    c, h, l, v = (df[k].astype(float) for k in ("close", "high", "low", "volume"))
    out = pd.DataFrame({"date": df["date"].astype(str).str[:10], "close": c})
    r = lambda n: c / c.shift(n) - 1   # noqa: E731
    ma50 = c.rolling(50).mean()
    if long:
        min_rows = MIN_ROWS_LONG
        out["rs"] = 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252)
        ma150, ma200 = c.rolling(150).mean(), c.rolling(200).mean()
        hi200, lo200 = h.rolling(252).max(), l.rolling(252).min()          # 52주
        conds = [c > ma50, ma50 > ma150, ma150 > ma200, ma200 > ma200.shift(20), c >= 0.75 * hi200, c >= 1.3 * lo200]
    else:
        min_rows = MIN_ROWS
        out["rs"] = 0.2 * r(21) + 0.4 * r(63) + 0.4 * r(126)
        ma120 = c.rolling(120).mean()
        hi200, lo200 = h.rolling(200, min_periods=120).max(), l.rolling(200, min_periods=120).min()
        conds = [c > ma50, ma50 > ma120, ma120 > ma120.shift(20), c >= 0.75 * hi200, c >= 1.3 * lo200]
    out["trend"] = sum(x.astype(float) for x in conds) + 0.1 * (c / ma50 - 1).clip(-1, 1)
    d = c.diff()
    upv = v.where(d > 0, 0).rolling(50).sum()
    dnv = v.where(d < 0, 0).rolling(50).sum()
    out["updown"] = np.log((upv + 1) / (dnv + 1))
    out["lowvol"] = -(c.pct_change().rolling(60).std())
    out["high52"] = c / hi200
    out["tv20"] = (c * v).rolling(20).mean()
    out["fwd20"] = c.shift(-HORIZON) / c - 1       # 검증 전용 (미래)
    out = out.iloc[min_rows - 1:] if len(out) >= min_rows else out.iloc[0:0]
    out = out.replace([np.inf, -np.inf], np.nan)
    if long:   # 전 종목 3년 치를 메모리에 들고 있으므로 4바이트 실수로 (점수 순위에는 영향 없음)
        num = [k for k in out.columns if k != "date"]
        out[num] = out[num].astype(np.float32)
    out.attrs["long"] = long
    return out


def sample_dates(dates, step: int = SAMPLE_STEP) -> set:
    """마지막 날부터 step 거래일마다 1개 (마지막 날은 항상 포함)"""
    ds = sorted(set(dates))
    return set(ds[::-1][::max(1, step)])


def _pct_rank(g: pd.DataFrame, cols: list) -> pd.DataFrame:
    """같은 날짜 안에서 백분위 1~99"""
    return g.groupby("date")[cols].rank(pct=True).mul(98).add(1)


def _ic(df: pd.DataFrame, col: str, min_n: int = 20) -> float:
    """날짜별 순위 상관(점수 백분위 vs 시장 대비 초과수익)의 평균. min_n: 그날 종목 수가 이보다 적으면 건너뜀"""
    vals = []
    for _, g in df.groupby("date"):
        g = g[[col, "excess"]].dropna()
        if len(g) >= min_n:
            x = g[col].rank()
            y = g["excess"].rank()
            if x.std() == 0 or y.std() == 0:
                continue                      # 그날 값이 전부 같으면 상관을 못 구함
            cc = np.corrcoef(x, y)[0, 1]
            if not math.isnan(cc):
                vals.append(cc)
    return float(np.mean(vals)) if vals else 0.0


def _extra_dates(df: pd.DataFrame, k: str, step: int = 1) -> int:
    """일봉 밖 요인 k 의 값이 있는(종목 20개↑) 날짜 수 — 거래일로 환산 (step 거래일마다 1개 쓴 경우 × step)"""
    if f"p_{k}" not in df:
        return 0
    cnt = df.dropna(subset=[f"p_{k}"]).groupby("date").size()
    return int((cnt >= 20).sum()) * step


def _weights(df: pd.DataFrame, min_n: int = 20, keys: list | None = None, step: int = 1) -> tuple:
    """요인별 IC → 가중치 (IC 가 0 이하면 0). 전부 0 이면 일봉 요인만 같은 가중치.
    일봉 밖 요인은 검증 날짜가 MIN_EXTRA_DATES 미만이면 IC 를 계산해도 비중 0"""
    keys = keys or KEYS
    ic = {k: _ic(df, f"p_{k}", min_n) for k in keys}
    ok = {k: (k not in EXTRA_KEYS or _extra_dates(df, k, step) >= MIN_EXTRA_DATES) for k in keys}
    pos = {k: (max(v, 0.0) if ok[k] else 0.0) for k, v in ic.items()}
    s = sum(pos.values())
    w = {k: (pos[k] / s if s > 0 else (1 / len(KEYS) if k in KEYS else 0.0)) for k in keys}
    return w, ic, s > 0


def _composite(df: pd.DataFrame, w: dict) -> pd.Series:
    raw = sum(df[f"p_{k}"].fillna(50) * w[k] for k in w)
    tmp = pd.DataFrame({"date": df["date"], "raw": raw})
    return tmp.groupby("date")["raw"].rank(pct=True).mul(98).add(1)


def _bucket_table(df: pd.DataFrame, col: str) -> list:
    rows = []
    for lo, hi in BUCKETS:
        g = df[(df[col] >= lo) & (df[col] < hi + (1 if hi == 100 else 0))]
        n = int(len(g))
        rows.append({"range": f"{lo}~{hi}", "lo": lo, "hi": hi, "n": n,
                     "beat_rate": round(float((g["excess"] > 0).mean()) * 100, 1) if n else None,
                     "avg_excess": round(float(g["excess"].mean()) * 100, 2) if n else None})
    return rows


def history(df: pd.DataFrame, lab: pd.DataFrame, keys: list, pos: dict, step: int = SAMPLE_STEP) -> dict:
    """과거 날짜별 종합 백분위 {날짜: {종목: 1~99}} — AI 모의투자·KIS 판단의 학습형 비중(paper_engine.adaptive_weights)이
    '오늘 쓰는 퀀트 점수와 같은 점수'로 과거를 채점하게 하려고 (2026-12-01 전엔 후보 종목끼리 가격 요인만으로 따로 계산했음).
    각 날짜의 요인 비중은 그날까지 20거래일 결과가 난 날짜(pos + HORIZON ≤ 그날)로만 → 미래 데이터 없음"""
    dates = sorted(df["date"].unique())[-HIST_SAMPLES:]
    lab_pos = lab["date"].map(pos)
    out, w = {}, None
    for i, d in enumerate(dates):
        if w is None or i % HIST_REWEIGHT == 0:
            known = lab[lab_pos + HORIZON <= pos[d]]
            w = (_weights(known, keys=keys, step=step)[0] if len(known)
                 else {k: (1 / len(KEYS) if k in KEYS else 0.0) for k in keys})
        g = df[df["date"] == d]
        out[d] = {s: int(round(float(p))) for s, p in zip(g["symbol"], _composite(g, w))}
    return out


def all_dates(frames: dict) -> list:
    """요인 표들에 있는 모든 거래일 (오름차순)"""
    ds: set = set()
    for f in frames.values():
        if f is not None and not f.empty:
            ds.update(f["date"])
    return sorted(ds)


def build(frames: dict, names: dict | None = None, extra: pd.DataFrame | None = None,
          step: int = SAMPLE_STEP) -> dict | None:
    """{종목: factor_frame} → 오늘 점수 + 가중치 + 검증. 계산할 종목이 없으면 None
    extra: [date, symbol, value, quality, flow] (일봉 밖 요인, 그날 알려진 값만 — 없으면 일봉 요인만)
    step: 과거 날짜는 step 거래일마다 1개만 씀 (마지막 날은 항상) — 메모리·시간 절약"""
    cal = all_dates(frames)
    if not cal:
        return None
    pos = {d: i for i, d in enumerate(cal)}
    keep = sample_dates(cal, step)
    long = any(f.attrs.get("long") for f in frames.values() if f is not None and not f.empty)
    parts = []
    for sym, f in frames.items():
        if f is None or f.empty:
            continue
        g = f[(f["tv20"] >= MIN_TV) & f["date"].isin(keep)]
        if not g.empty:
            parts.append(g.assign(symbol=sym))
    if not parts:
        return None
    df = pd.concat(parts, ignore_index=True)
    df = df.dropna(subset=["rs"])
    if df.empty:
        return None
    keys = list(KEYS)
    if extra is not None and not extra.empty:
        cols = [k for k in EXTRA_KEYS if k in extra.columns]
        ex = extra[extra["date"].isin(keep)][["date", "symbol"] + cols]
        df = df.merge(ex, on=["date", "symbol"], how="left")
        keys += cols
    for k in keys:
        df[f"p_{k}"] = _pct_rank(df, [k])[k]

    # 검증용: 20거래일 뒤 결과가 있는 날짜, 시장 대비 = 그날 전 종목 중간값과의 차이
    lab = df.dropna(subset=["fwd20"]).copy()
    lab["excess"] = lab["fwd20"] - lab.groupby("date")["fwd20"].transform("median")
    dates = sorted(lab["date"].unique())
    validation = None
    if len(dates) >= 10:
        half = len(dates) // 2
        test_dates = dates[half:]
        # 학습 구간 결과(20거래일)가 검증 시작 전에 끝나도록 앞쪽을 비움 (겹치면 미래를 본 셈) — 거래일 기준
        train_dates = [d for d in dates[:half] if pos[d] + HORIZON < pos[test_dates[0]]] or dates[:half]
        train, test = lab[lab["date"].isin(train_dates)], lab[lab["date"].isin(test_dates)].copy()
        w_tr, ic_tr, _ = _weights(train, keys=keys, step=step)
        test["comp"] = _composite(test, w_tr)
        top, bottom = test[test["comp"] >= 80], test[test["comp"] < 20]
        validation = {
            "train": [train_dates[0], train_dates[-1]], "test": [test_dates[0], test_dates[-1]],
            "train_days": pos[train_dates[-1]] - pos[train_dates[0]] + 1,
            "test_days": pos[test_dates[-1]] - pos[test_dates[0]] + 1,
            "sample_dates": len(test_dates),
            "train_weights": {k: round(v, 3) for k, v in w_tr.items()},
            "buckets": _bucket_table(test, "comp"),
            "ic": round(_ic(test.rename(columns={"comp": "p_comp"}), "p_comp"), 3),
            "spread": round(float(top["excess"].mean() - bottom["excess"].mean()) * 100, 2)
            if len(top) and len(bottom) else None,
            "n": int(len(test)),
        }

    # 오늘 점수: 가중치는 결과가 나온 모든 날짜로
    w, ic, useful = _weights(lab, keys=keys, step=step) if len(lab) else (
        {k: (1 / len(KEYS) if k in KEYS else 0.0) for k in keys}, {k: 0.0 for k in keys}, False)
    last_date = df["date"].max()
    today = df[df["date"] == last_date].copy()
    today["comp"] = _composite(today, w)
    buckets = (validation or {}).get("buckets") or []

    def bucket_of(p):
        for b in buckets:
            if b["lo"] <= p < b["hi"] + (1 if b["hi"] == 100 else 0):
                return b
        return None

    scores = {}
    for _, r in today.iterrows():
        p = float(r["comp"])
        b = bucket_of(p)
        scores[r["symbol"]] = {
            "score": max(1, min(10, math.ceil(p / 10))), "pct": round(p), "grade": grade(p),
            "factors": {k: round(float(r[f"p_{k}"])) if not pd.isna(r[f"p_{k}"]) else None for k in keys},
            "beat_rate": b["beat_rate"] if b else None, "bucket": b["range"] if b else None,
            "price": float(r["close"]), "tv20": round(float(r["tv20"])) if not pd.isna(r["tv20"]) else None,
        }
    top = sorted(scores.items(), key=lambda kv: -kv[1]["pct"])[:150]
    return {
        "history": history(df, lab, keys, pos, step),
        "date": last_date, "universe": int(len(today)), "horizon_days": HORIZON,
        "long": long, "history_from": cal[0], "history_days": len(cal), "sample_step": step,
        "weights": {k: round(v, 3) for k, v in w.items()}, "ic": {k: round(v, 3) for k, v in ic.items()},
        "useful": useful, "validation": validation, "scores": scores,
        "top": [{"symbol": s, "name": (names or {}).get(s, s), **v} for s, v in top],
        "factors": [{"key": k, "name": n, "about": a if long else FACTORS_SHORT.get(k, a)} for k, n, a in FACTORS] + [
            {"key": k, "name": n, "about": a, "extra": True, "dates": _extra_dates(lab, k, step) if len(lab) else 0,
             "need_dates": MIN_EXTRA_DATES, "coverage": int(today[f"p_{k}"].notna().sum())}
            for k, n, a in EXTRA_FACTORS if k in keys],
    }
