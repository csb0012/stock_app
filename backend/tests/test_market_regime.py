"""시장 상태: 추세·분산일 판단 · 미래 데이터 미사용 · 검증 표 · 데이터 부족"""
import json

import numpy as np
import pandas as pd

from tests.conftest import run
from app.services import market_regime as mr


def idx(closes, vols=None, start="2021-01-04"):
    dates = pd.bdate_range(start, periods=len(closes)).strftime("%Y-%m-%d")
    vols = vols if vols is not None else [1e6] * len(closes)
    return [{"date": d, "open": c, "high": c, "low": c, "close": c, "volume": v} for d, c, v in zip(dates, closes, vols)]


def test_uptrend_downtrend_pressure():
    up = list(np.linspace(2000, 3000, 300))
    assert mr.summarize("KOSPI", idx(up))["state"] == "상승 추세"
    down = list(np.linspace(3000, 2000, 300))
    s = mr.summarize("KOSPI", idx(down))
    assert s["state"] == "하락 추세" and s["vs_ma200"] < 0
    # 오르다가 최근 50일선 아래로 밀림 (200일선 위) → 상승 압박
    pres = list(np.linspace(2000, 3000, 280)) + list(np.linspace(3000, 2850, 20))
    assert mr.summarize("KOSPI", idx(pres))["state"] == "상승 압박"


def test_distribution_days_turn_uptrend_into_pressure():
    closes = list(np.linspace(2000, 3000, 300))
    vols = [1e6] * 300
    # 최근 25일 중 6일: 0.3% 하락 + 거래량 증가 (그 전후로는 다시 회복해 추세 유지)
    for k in range(6):
        i = 280 + k * 3
        closes[i] = closes[i - 1] * 0.997
        vols[i] = 2e6
    s = mr.summarize("KOSPI", idx(closes, vols))
    assert s["dist_days"] >= 5 and s["state"] == "상승 압박"
    assert mr.summarize("KOSPI", idx(closes, [0] * 300))["dist_days"] is None   # 지수 거래량 없음


def test_no_future_data_and_validation():
    rng = np.random.default_rng(2)
    base = list(3000 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 900))))
    a = mr.regime_frame(idx(base[:800] + [x * 3 for x in base[800:]]))
    b = mr.regime_frame(idx(base[:800] + [x * 0.3 for x in base[800:]]))
    assert a["state"].iloc[:800].tolist() == b["state"].iloc[:800].tolist()
    s = mr.summarize("SPX", idx(base))
    json.dumps(s, allow_nan=False)
    v = {r["state"]: r for r in s["validation"]}
    assert sum(r["n"] for r in v.values()) == 900 - 199 - 20
    assert all(r["up_rate"] is None or 0 <= r["up_rate"] <= 100 for r in v.values())


def test_short_data_and_get_all(monkeypatch):
    assert "error" in mr.summarize("KOSPI", idx([2000.0] * 100))
    from app.services import quote

    async def fake_hist(tickers, period):
        return {t: (idx(list(np.linspace(2000, 3000, 300))) if t != "^KQ11" else []) for t in tickers}
    monkeypatch.setattr(quote, "batch_yf_history", fake_hist)
    out = run(mr.get_all())
    assert out["items"]["KOSPI"]["state"] == "상승 추세" and "error" in out["items"]["KOSDAQ"]
    assert out["items"]["KOSPI"]["etf"]["symbol"] == "069500" and not out["items"]["KOSDAQ"].get("etf")
    assert out["items"]["KOSPI"]["stale"]                         # 2021년 데이터 → 최신 아님 표시

    async def empty(tickers, period):
        return {t: [] for t in tickers}
    monkeypatch.setattr(quote, "batch_yf_history", empty)
    try:
        run(mr.get_all())
        assert False, "전부 실패면 오류여야 함"
    except RuntimeError as e:
        assert "지수 데이터를 받지 못함" in str(e)


def _item(state, s1, b1, cagr=7.0, market="US", key="SPX", start="2000-01-03"):
    rows = [{"state": st, "n": 10, "up_rate": 60.0, "avg_ret": 1.0, "base_up_rate": 60.0, "n_1y": 10,
             "up_rate_1y": s1 if st == state else 70.0, "avg_ret_1y": 9.0, "base_up_rate_1y": b1, "base_avg_ret_1y": 8.0} for st in mr.STATES]
    return {"key": key, "name": "x", "market": market, "state": state, "validation": rows, "hold_cagr": cagr, "period": [start, "2026-12-03"]}


def test_etf_advice_actions_and_price():
    from datetime import date
    c = [{"date": "2026-12-02", "close": 700.0}, {"date": "2026-12-03", "close": 710.0}, {"date": "2026-12-04", "close": 999.0}]
    a = mr.etf_advice(_item("상승 압박", 78.0, 75.0), c, date(2026, 12, 3))
    assert a["action"] == "매수" and a["symbol"] == "360750" and a["currency"] == "KRW" and a["buy_price"] == 710.0 and a["price_date"] == "2026-12-03"   # 장중 오늘 값 안 씀
    assert any("매도 추천 없음" in r for r in a["reasons"]) and not any("큰 하락" in r for r in a["reasons"])
    # 이 상태 1년 뒤 오른 비율이 평소보다 2%p 넘게 낮음 → 분할 매수, 미국 하락 추세면 낙폭 안내
    b = mr.etf_advice(_item("하락 추세", 64.5, 74.5), c)
    assert b["action"] == "분할 매수" and any("큰 하락" in r for r in b["reasons"])
    assert mr.etf_advice(_item("하락 추세", 73.6, 74.5), c)["action"] == "매수"            # 경계: 2%p 안쪽
    # 국내 하락 추세엔 낙폭 안내 없음 (국내는 하락 추세에서 산 게 1년 뒤 더 좋았음)
    k = mr.etf_advice(_item("하락 추세", 71.3, 65.7, market="KR", key="KOSPI"), c)
    assert k["action"] == "매수" and k["symbol"] == "069500" and not any("큰 하락" in r or "환율" in r for r in k["reasons"])
    assert any("환율" in r for r in a["reasons"]) and mr.etf_advice(_item("상승 추세", 80, 60, key="NASDAQ"), c)["symbol"] == "133690"
    # 장기 수익률 낮은 지수 → 관망 (10년 미만 기록이면 판단 안 함)
    assert mr.etf_advice(_item("상승 추세", 80.0, 60.0, cagr=0.2, market="KR", key="KOSDAQ"), c)["action"] == "관망"
    assert mr.etf_advice(_item("상승 추세", 80.0, 60.0, cagr=0.2, start="2020-01-02"), c)["action"] == "매수"
    # ETF 시세 없음 → 추천 매수가 없음, 오류 지수 → 추천 없음
    n = mr.etf_advice(_item("상승 추세", 80.0, 60.0), [])
    assert n["buy_price"] is None and "못 받아" in n["buy_note"]
    assert mr.etf_advice({"key": "SPX", "error": "x"}, c) is None


def test_validation_1y_and_period_from_2000():
    rng = np.random.default_rng(5)
    closes = list(3000 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 1800))))
    s = mr.summarize("SPX", idx(closes, start="1997-01-01"))
    assert s["period"][0] >= mr.VALID_FROM and s["hold_cagr"] is not None
    v = {r["state"]: r for r in s["validation"]}
    assert all(r["up_rate_1y"] is None or 0 <= r["up_rate_1y"] <= 100 for r in v.values())
    assert sum(r["n_1y"] for r in v.values()) < sum(r["n"] for r in v.values())
    json.dumps(s, allow_nan=False)
    # 미래 데이터: 마지막 1년을 바꿔도 그 전 날짜의 상태는 같음 (1년 뒤 수익은 검증 표에만)
    a = mr.regime_frame(idx(closes[:1500] + [x * 2 for x in closes[1500:]]))
    b = mr.regime_frame(idx(closes))
    assert a["state"].iloc[:1500].tolist() == b["state"].iloc[:1500].tolist()
