"""운용 방식 (사용자 결정 2026-12-02 — 10·20년·지수 최대 기간 과거 시뮬레이션 결과로):
미국 = 지수 ETF(SPY) 계속 보유 · 국내 = 반반(KODEX 200 50% + AI 10종목 20거래일 교체·손절 25%) · 'ai' = 예전 AI 종목 매매.
판단(pe.decide)·장중 손절(live_exit·intraday_exit)·과거 시뮬레이션(pe.simulate)·AI 모의투자·KIS 모의투자 주문이 같은 규칙을 쓰는지"""
import datetime as dt

import pytest

from tests.conftest import run
from tests.test_kis_trade import kenv  # noqa: F401 — 가짜 KIS 픽스처
from app.services import paper_engine as pe, kis_trade


@pytest.fixture
def real_default(monkeypatch):
    """conftest 는 예전 테스트를 위해 기본을 'ai' 로 둠 → 국내 반반(20일 교체)·미국 ETF 기본으로 (이 파일은 반반 규칙 검사 —
    2026-12-02 부터 실제 국내 기본은 '반반(장기)', test_longpick.py 가 검사)"""
    monkeypatch.setattr(pe, "DEFAULT_STRATEGY", {"KR": "half", "US": "etf"})


def _row(close=100.0, score=70, prob=50, name=None):
    return {"name": name or "x", "close": close, "score": score, "prob": prob, "quant": 60, "grade": "B",
            "accum": None, "accum_ok": False, "ma50": close * 1.1}   # 50일선 아래 (추세 필터가 켜져 있으면 못 삼)


def _pos(name, qty, avg, hold_days=0, stop_pct=7.0):
    return {"name": name, "qty": qty, "avg": avg, "last": avg, "buy_fee": 0.0, "entry_date": "2026-01-02", "hold_days": hold_days,
            "peak": avg, "stop": avg * (1 - stop_pct / 100), "target": avg * 1.15, "entry_px": avg, "entry_cost": qty * avg}


# ---------------- 설정 ----------------

def test_defaults_and_params(real_default):
    assert pe.DEFAULT_STRATEGY_REAL == {"KR": "half_long", "US": "etf"}   # 사용자 결정 2026-12-02 (장기 AI)
    assert pe.CORE_ETF["KR"][0] == "069500" and pe.CORE_ETF["US"][0] == "SPY"
    p = pe.clean_params({})
    assert p["strategy"] is None                                         # 저장값 없음 = 시장별 기본
    assert pe.strategy_of(p, "KR") == "half" and pe.strategy_of(p, "US") == "etf"
    assert pe.clean_params({"strategy": "ai"})["strategy"] == "ai"
    with pytest.raises(ValueError):
        pe.clean_params({"strategy": "몰빵"})
    e = pe.effective_params(p, "KR")
    assert e["core_symbol"] == "069500" and e["max_positions"] == 10 and e["stop_pct"] == 25.0
    assert e["prob_filter"] is False and e["trailing"] is False and e["take_pct"] == 100.0
    assert pe.effective_params(e, "KR") == e                              # 두 번 적용해도 같음
    a = pe.effective_params({**p, "strategy": "ai"}, "KR")
    assert a["core_symbol"] is None and a["stop_pct"] == 7.0 and a["prob_filter"] is True   # 예전 방식은 그대로
    v = pe.strategy_view(p, "US")
    assert v["key"] == "etf" and v["is_default"] and v["core"]["symbol"] == "SPY" and v["core"]["share"] == 100
    assert pe.core_item({"strategy": "ai"}, "US") is None and pe.core_item(p, "KR")["symbol"] == "069500"


# ---------------- 판단 ----------------

def test_etf_buys_spy_with_all_cash_and_sells_other_stocks(real_default):
    st = pe.new_state(10_000)
    st["positions"]["AAPL"] = _pos("애플", 10, 100)
    rows = {"SPY": _row(500, score=30, prob=30, name="SPY"), "AAPL": _row(100, score=90, prob=70), "NVDA": _row(50, score=95, prob=80)}
    orders, notes = pe.decide(st, rows, "하락 추세", [], pe.clean_params({}), "US")
    sells = [o for o in orders if o["side"] == "sell"]
    buys = [o for o in orders if o["side"] == "buy"]
    assert [o["symbol"] for o in sells] == ["AAPL"]                      # 점수 높아도 종목은 정리
    assert [o["symbol"] for o in buys] == ["SPY"] and buys[0]["core"]   # AI 종목(NVDA) 은 안 삼
    assert buys[0]["budget"] == pytest.approx(10_000 + 1_000 * (1 - 0.0025 - 0.0005), rel=1e-3)   # 시장 상태(하락)와 상관없이 전부
    assert any("ETF" in n for n in notes)


def test_core_etf_never_sold_by_score_or_hold_days(real_default):
    st = pe.new_state(0)
    st["positions"]["SPY"] = _pos("SPY", 20, 500, hold_days=500)
    orders, _ = pe.decide(st, {"SPY": _row(300, score=5, prob=10)}, "하락 추세", [], pe.clean_params({}), "US")
    assert orders == [] and st["positions"]["SPY"]["core"] is True
    p = st["positions"]["SPY"]
    e = pe.effective_params({}, "US")
    assert pe.live_exit(p, 1.0, e, "SPY") is None                          # 손절가 훨씬 아래여도 안 팖
    assert pe.intraday_exit(p, 1.0, 1.0, 1.0, e, "SPY") is None
    assert pe.live_exit(p, 1.0, e, "AAPL")[0] == "stop"                   # 다른 종목은 그대로 손절


def test_half_keeps_etf_half_and_rotates_ten_stocks(real_default):
    st = pe.new_state(10_000_000)
    rows = {"069500": _row(40_000, score=40, prob=40, name="KODEX 200")}
    rows.update({f"A{i:02d}": _row(10_000, score=80 - i, prob=45) for i in range(14)})   # 확률 45% — 예전 방식이면 못 삼
    orders, notes = pe.decide(st, rows, "상승 추세", [], pe.clean_params({}), "KR")
    core = [o for o in orders if o["symbol"] == "069500"]
    ai = [o for o in orders if o["symbol"] != "069500"]
    assert len(core) == 1 and core[0]["budget"] == pytest.approx(5_000_000)
    assert len(ai) == 10 and all(o["budget"] == pytest.approx(500_000) for o in ai)   # 나머지 50% 를 10종목
    assert [o["symbol"] for o in ai] == [f"A{i:02d}" for i in range(10)]               # 점수 순 · 추세 필터 없음
    # 하락 추세면 AI 쪽만 30% 로 줄고 ETF 는 그대로
    o2, _ = pe.decide(pe.new_state(10_000_000), rows, "하락 추세", [], pe.clean_params({}), "KR")
    assert sum(o["budget"] for o in o2 if o["symbol"] == "069500") == pytest.approx(5_000_000)
    assert sum(o["budget"] for o in o2 if o["symbol"] != "069500") == pytest.approx(1_500_000)


def test_half_tops_up_etf_only_when_below_band_and_holds_20_days(real_default):
    rows = {"069500": _row(40_000), "B": _row(10_000, score=10, prob=20)}
    st = pe.new_state(5_500_000)
    st["positions"]["069500"] = _pos("KODEX 200", 112, 40_000)           # 4,480,000 / 9,980,000 ≈ 45% → 밴드 안
    o, _ = pe.decide(st, rows, "상승 추세", [], pe.clean_params({}), "KR")
    assert not [x for x in o if x["symbol"] == "069500"]
    st["positions"]["069500"]["qty"] = 80                                 # 3,200,000 / 8,700,000 ≈ 37% → 채움
    o, _ = pe.decide(st, rows, "상승 추세", [], pe.clean_params({}), "KR")
    top = [x for x in o if x["symbol"] == "069500"]
    assert len(top) == 1 and top[0]["budget"] == pytest.approx(8_700_000 * 0.5 - 3_200_000)
    # AI 쪽: 점수가 낮아도(매도 20 이상) 20거래일까지 보유 → 20일째 매도 · 손절 25%
    st2 = pe.new_state(0)
    st2["positions"]["B"] = _pos("B", 10, 10_000, hold_days=19)
    rows["B"]["score"] = 25
    assert not pe.decide(st2, rows, "상승 추세", [], pe.clean_params({}), "KR")[0]
    st2["positions"]["B"]["hold_days"] = 20
    assert [x["symbol"] for x in pe.decide(st2, rows, "상승 추세", [], pe.clean_params({}), "KR")[0] if x["side"] == "sell"] == ["B"]


def test_ai_strategy_unchanged():
    """conftest 기본('ai') — 예전 규칙 그대로: 확률 55% 미만은 안 삼, ETF 없음"""
    rows = {"069500": _row(40_000), "A": _row(10_000, score=80, prob=50), "B": _row(10_000, score=80, prob=60)}
    rows["B"]["ma50"] = 9_000
    o, _ = pe.decide(pe.new_state(10_000_000), rows, "상승 추세", [], pe.clean_params({}), "KR")
    assert [x["symbol"] for x in o] == ["B"]


# ---------------- 과거 시뮬레이션 ----------------

def _sim_stocks(n=420):
    from tests.test_quant import candles, walk
    out = {"SPY": {"name": "SPY", "candles": candles(walk(n, 0.0008, 1, 0.01), start="2024-06-03")}}
    for i in range(5):
        out[f"S{i}"] = {"name": f"S{i}", "candles": candles(walk(n, 0.0, 10 + i), start="2024-06-03")}
    return out


def test_simulate_etf_tracks_buy_and_hold(real_default):
    stocks = _sim_stocks()
    idx = stocks["SPY"]["candles"]
    days = [c["date"] for c in idx]
    start, end = days[300], days[-1]
    r = pe.simulate(stocks, idx, [], "US", 10_000, start, end, pe.clean_params({}))
    held = (idx[-1]["close"] / idx[301]["open"] - 1) * 100            # 다음 날 시가에 사서 끝까지
    assert r["summary"]["return_pct"] == pytest.approx(held, abs=1.5)  # 수수료·남는 현금 정도 차이
    buys = [t for t in r["trades"] if t["side"] == "buy"]
    assert {t["symbol"] for t in buys} == {"SPY"} and not [t for t in r["trades"] if t["side"] == "sell"]


def test_simulate_half_keeps_core_through_drop(real_default):
    stocks = _sim_stocks()
    for c in stocks["SPY"]["candles"][340:]:      # 시작 뒤 지수 ETF 가 40% 폭락해도
        for k in ("open", "high", "low", "close"):
            c[k] *= 0.6
    idx = stocks["SPY"]["candles"]
    days = [c["date"] for c in idx]
    stocks["069500"] = stocks.pop("SPY")      # 국내 반반의 지수 ETF
    r = pe.simulate(stocks, idx, [], "KR", 10_000_000, days[300], days[-1], pe.clean_params({"strategy": "half"}))
    assert [t for t in r["trades"] if t["side"] == "buy" and t["symbol"] == "069500"]
    assert not [t for t in r["trades"] if t["side"] == "sell" and t["symbol"] == "069500"]   # 손절 없이 계속 보유


# ---------------- AI 모의투자 · KIS 모의투자 ----------------

def test_analyze_live_adds_core_etf(api_client, monkeypatch, real_default):
    from tests.test_decision_inputs import _setup
    client, Session, user = api_client
    papertrade = _setup(monkeypatch, ["B1", "069500"])
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "B1", "name": "기본"}])
    from app.services import accumulation, signals
    monkeypatch.setattr(accumulation, "result", lambda: None)
    monkeypatch.setattr(signals, "live_candidates", lambda market, us=None: {"items": [], "tags": {}, "penalty": {}, "notes": []})
    a = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False})))
    assert set(a["rows"]) == {"B1", "069500"}                            # 후보에 없어도 지수 ETF 시세를 받음
    b = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False, "strategy": "ai"})))
    assert set(b["rows"]) == {"B1"}


def test_kis_core_etf_not_auto_stopped(kenv, monkeypatch, real_default):
    """KIS 국내(반반): KODEX 200 은 손절가 아래로 떨어져도 자동 손절 안 함 · AI 쪽 종목은 25% 손절"""
    kenv.b.prices.update({"069500": 40_000})
    kenv.b.holdings.update({"069500": [100, 40_000], "005930": [10, 70_000]})
    run(kis_trade.rebaseline(kenv.uid))
    st = run(kis_trade.overview())
    assert st["strategy"]["key"] == "half" and st["strategy"]["core"]["symbol"] == "069500"
    kenv.b.prices.update({"069500": 20_000, "005930": 60_000})          # ETF −50%, 삼성 −14% (예전 7% 손절이면 팔렸을 것)
    assert run(kis_trade.watch()).get("stops", 0) == 0 and kenv.b.orders == []
    kenv.b.prices["005930"] = 52_000                                     # −26% → 25% 손절
    kenv.clock["t"] += dt.timedelta(seconds=30)
    assert run(kis_trade.watch())["stops"] == 1
    assert [o["symbol"] for o in kenv.b.orders] == ["005930"]


def test_kis_propose_buys_core_etf(kenv, monkeypatch, real_default):
    from app.services import papertrade
    kenv.b.prices.update({"069500": 40_000})
    rows = {"069500": _row(40_000, name="KODEX 200"), "005930": _row(70_000, score=80, prob=45, name="삼성")}

    async def fake(market, user_id, positions, params, intraday=False):
        assert params["strategy"] == "half"
        return {"rows": rows, "regime": "상승 추세", "events": [], "aw": None, "last": "2026-11-23", "errors": [], "index": []}
    monkeypatch.setattr(papertrade, "analyze_live", fake)
    run(kis_trade.propose(kenv.uid))
    items = kenv.c.get("/api/kis/orders?kind=all").json()["items"]
    by = {i["symbol"]: i for i in items}
    assert by["069500"]["budget"] == pytest.approx(5_000_000) and "지수 ETF" in by["069500"]["reason"]
    assert by["005930"]["budget"] == pytest.approx(500_000)               # AI 쪽 10종목 중 1자리 (확률 45% 여도)
