"""장기 AI (사용자 요청 2026-12-02 — '내일 오를까' 대신 '장기적으로 오를까'로 갈아엎기):
장기 순위(1년 모멘텀·안정성·52주 고점 근접) → 상위 10종목 보유, 20위 밖이면 교체, 손절·목표가 없음. 국내만 (미국은 검증 미달)."""
import datetime as dt

import numpy as np
import pytest

from tests.conftest import run
from tests.test_kis_trade import kenv, usenv  # noqa: F401 — 가짜 KIS 픽스처
from app.services import paper_engine as pe, longpick


def _candles(n, drift, vol, seed, start=dt.date(2024, 1, 2), price=10_000.0, volume=1_000_000.0):
    rng = np.random.default_rng(seed)
    p = price * np.cumprod(1 + rng.normal(drift, vol, n))
    out, d = [], start
    for x in p:
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        out.append({"date": d.isoformat(), "open": x, "high": x * 1.01, "low": x * 0.99, "close": float(x), "volume": volume})
        d += dt.timedelta(days=1)
    return out


def _row(close=10_000.0, lrank=None, score=10, prob=20, name=None):
    r = {"name": name or "x", "close": close, "score": score, "prob": prob, "quant": 50, "grade": "B",
         "accum": None, "accum_ok": False, "ma50": close * 1.1, "lrank": lrank, "lscore": None}
    if lrank is not None:
        r.update(lscore=99 - lrank, ln=100, lmom=30.0, lvol=20.0, lhigh=-5.0)
    return r


def _pos(name, qty, avg, hold_days=0):
    return {"name": name, "qty": qty, "avg": avg, "last": avg, "buy_fee": 0.0, "entry_date": "2026-01-02", "hold_days": hold_days,
            "peak": avg, "stop": avg * 0.7, "target": avg * 2, "entry_px": avg, "entry_cost": qty * avg}


# ---------------- 순위 계산 ----------------

def test_factor_frame_needs_one_year_and_has_no_nan_inf():
    assert longpick.factor_frame(_candles(252, 0.001, 0.01, 1)) is None
    f = longpick.factor_frame(_candles(300, 0.001, 0.01, 1))
    last = f.iloc[-1]
    assert last["mom"] == pytest.approx(f["mom"].iloc[-1])
    assert not np.isinf(f[["mom", "stab", "high"]].to_numpy(dtype=float)).any()
    cs = _candles(300, 0.0, 0.01, 2)
    cs[100]["close"] = 0.0                                     # 0 원 봉이 있어도 inf 가 나오지 않음
    f2 = longpick.factor_frame(cs)
    assert not np.isinf(f2[["mom", "stab", "high"]].to_numpy(dtype=float)).any()


def test_rank_table_prefers_steady_winner_and_drops_illiquid():
    vals = {
        "WIN": {"mom": 0.6, "stab": -0.010, "high": 0.98, "tv20": 5e9},     # 1년 +60% · 덜 흔들림 · 고점 근처
        "MID": {"mom": 0.1, "stab": -0.020, "high": 0.85, "tv20": 5e9},
        "LOSE": {"mom": -0.4, "stab": -0.040, "high": 0.50, "tv20": 5e9},
        "THIN": {"mom": 0.9, "stab": -0.005, "high": 1.00, "tv20": 1e8},    # 제일 좋아 보여도 거래대금 10억 미만 → 빠짐
    }
    t = longpick.rank_table(vals, "KR")
    assert set(t) == {"WIN", "MID", "LOSE"}
    assert [s for s, _ in sorted(t.items(), key=lambda kv: kv[1]["lrank"])] == ["WIN", "MID", "LOSE"]
    assert t["WIN"]["lscore"] == 99 and t["LOSE"]["lscore"] < t["MID"]["lscore"] and t["WIN"]["ln"] == 3
    assert t["WIN"]["lmom"] == 60.0 and t["WIN"]["lhigh"] == -2.0 and t["WIN"]["lvol"] == pytest.approx(15.9, abs=0.1)
    assert "장기 순위 1위/3" in longpick.reason(t["WIN"])
    assert longpick.rank_table({"A": vals["WIN"]}, "KR") == {}                  # 비교할 종목이 없으면 순위 없음


def test_panel_uses_no_future_data():
    """그날 순위는 그 뒤 일봉을 바꿔도 같아야 함"""
    stocks = {f"S{i}": {"name": f"S{i}", "candles": _candles(400, 0.0005 * (i - 2), 0.01 + 0.004 * i, i)} for i in range(5)}
    d = stocks["S0"]["candles"][320]["date"]
    a = longpick.panel(stocks, "KR", d, d)
    for s in stocks.values():
        for c in s["candles"][321:]:
            c["close"] *= 3.0
    b = longpick.panel(stocks, "KR", d, d)
    assert a and a == b


def test_kr_table_reads_saved_daily(monkeypatch, tmp_path):
    """국내 전 종목 순위 = 매집 스캔이 저장한 일봉 — 마지막 날짜가 다른(거래정지 등) 종목은 뺌"""
    from app.services import accumulation
    lp = longpick
    daily = {}
    for i in range(4):
        cs = _candles(300, 0.001 * i, 0.01, i)
        daily[f"00000{i}"] = accumulation._pack(cs)
    daily["000009"] = accumulation._pack(_candles(299, 0.003, 0.01, 9))        # 하루 먼저 끝남
    monkeypatch.setattr(accumulation, "_load_daily", lambda: daily)
    f = tmp_path / "kr_daily.pkl"
    f.write_bytes(b"x")
    monkeypatch.setattr(accumulation, "_DAILY", f)
    t = lp._kr_table()          # conftest 가 kr_table 만 빈 값으로 바꿔 둠
    assert set(t) == {"000000", "000001", "000002", "000003"}
    assert t["000003"]["lrank"] == 1 and lp.kr_date() == _candles(300, 0, 0.01, 0)[-1]["date"]


# ---------------- 설정 ----------------

def test_real_default_is_half_long_for_kr(monkeypatch):
    """사용자 결정 2026-12-02: 국내 기본 = 반반(장기) · 미국 = SPY"""
    monkeypatch.setattr(pe, "DEFAULT_STRATEGY", dict(pe.DEFAULT_STRATEGY_REAL))
    p = pe.clean_params({})
    assert pe.strategy_of(p, "KR") == "half_long" and pe.strategy_of(p, "US") == "etf"
    e = pe.effective_params(p, "KR")
    assert e["hold_long"] and e["core_symbol"] == "069500"
    v = pe.strategy_view(p, "KR")
    assert v["is_default"] and v["key"] == "half_long" and v["long"]["top"] == 10
    assert pe.core_item(p, "KR")["symbol"] == "069500"


def test_long_strategy_only_for_kr():
    assert "long" in pe.strategy_options("KR") and "half_long" in pe.strategy_options("KR")
    assert "long" not in pe.strategy_options("US") and "half" in pe.strategy_options("US")
    assert pe.clean_params({"strategy": "long"}, "KR")["strategy"] == "long"
    with pytest.raises(ValueError, match="검증"):
        pe.clean_params({"strategy": "half_long"}, "US")
    assert pe.strategy_of({"strategy": "long"}, "US") == pe.DEFAULT_STRATEGY["US"]   # 예전에 저장된 값이 있어도 미국은 기본으로
    e = pe.effective_params({"strategy": "half_long"}, "KR")
    assert e["hold_long"] and e["core_symbol"] == "069500" and e["max_positions"] == 10 and e["keep_rank"] == 20
    assert pe.effective_params(e, "KR") == e
    v = pe.strategy_view({"strategy": "long"}, "KR")
    assert v["long"] == {"top": 10, "keep": 20, "factors": ["1년 모멘텀", "안정성", "52주 고점 근접"]} and v["core"] is None
    assert "long" not in pe.strategy_view({}, "US")["options"]


# ---------------- 판단 ----------------

def test_long_buys_top_ranks_regardless_of_score_and_market_state():
    rows = {f"A{i:02d}": _row(10_000, lrank=i + 1, score=5, prob=10) for i in range(14)}   # 점수·확률이 낮아도
    rows["NR"] = _row(10_000, lrank=None, score=99, prob=99)                              # 순위 없는 종목은 안 삼
    orders, notes = pe.decide(pe.new_state(10_000_000), rows, "하락 추세", ["FOMC"], pe.clean_params({"strategy": "long"}), "KR")
    assert [o["symbol"] for o in orders] == [f"A{i:02d}" for i in range(10)]
    assert all(o["budget"] == pytest.approx(1_000_000) for o in orders)                   # 시장 상태·이벤트로 줄이지 않음
    assert orders[0]["reason"].startswith("장기 순위 1위/100")
    assert any("손절·목표가 없음" in n for n in notes)


def test_long_sells_only_when_out_of_keep_rank():
    st = pe.new_state(0)
    st["positions"].update({"KEEP": _pos("유지", 10, 10_000, hold_days=500), "OUT": _pos("밀림", 10, 10_000),
                            "NONE": _pos("순위없음", 10, 10_000)})
    rows = {"KEEP": _row(5_000, lrank=20, score=1, prob=1), "OUT": _row(20_000, lrank=21, score=99, prob=99),
            "NONE": _row(10_000, lrank=None), "NEW": _row(10_000, lrank=1)}
    orders, notes = pe.decide(st, rows, "상승 추세", [], pe.clean_params({"strategy": "long"}), "KR")
    sells = [o for o in orders if o["side"] == "sell"]
    assert [o["symbol"] for o in sells] == ["OUT"] and "21위" in sells[0]["reason"]      # −50% 여도·500일 보유여도 20위 안이면 유지
    assert [o["symbol"] for o in orders if o["side"] == "buy"] == ["NEW"]
    assert any("순위없음" in n for n in notes)
    p = st["positions"]["KEEP"]
    e = pe.effective_params({"strategy": "long"}, "KR")
    assert pe.live_exit(p, 1.0, e, "KEEP") is None and pe.intraday_exit(p, 1.0, 1.0, 1.0, e, "KEEP") is None


def test_half_long_keeps_etf_half():
    rows = {"069500": _row(40_000, name="KODEX 200")}
    rows.update({f"A{i:02d}": _row(10_000, lrank=i + 1) for i in range(12)})
    orders, notes = pe.decide(pe.new_state(10_000_000), rows, "하락 추세", [], pe.clean_params({"strategy": "half_long"}), "KR")
    core = [o for o in orders if o["symbol"] == "069500"]
    ai = [o for o in orders if o["symbol"] != "069500"]
    assert len(core) == 1 and core[0]["budget"] == pytest.approx(5_000_000)
    assert len(ai) == 10 and all(o["budget"] == pytest.approx(500_000) for o in ai)
    assert any("장기 AI 상위 10종목" in n for n in notes)


# ---------------- 과거 시뮬레이션 ----------------

def test_simulate_long_holds_without_stops():
    stocks = {"069500": {"name": "KODEX 200", "candles": _candles(420, 0.0003, 0.01, 50, price=40_000)}}
    for i in range(14):
        stocks[f"S{i:02d}"] = {"name": f"S{i}", "candles": _candles(420, 0.0012 - 0.0002 * i, 0.012 + 0.002 * i, i)}
    crash = stocks["S00"]["candles"]
    for c in crash[380:]:                     # 1등 종목이 40% 급락해도 순위가 20위 안이면 손절 안 함
        for k in ("open", "high", "low", "close"):
            c[k] *= 0.6
    idx = stocks["069500"]["candles"]
    days = [c["date"] for c in idx]
    r = pe.simulate(stocks, idx, [], "KR", 10_000_000, days[300], days[-1], pe.clean_params({"strategy": "half_long", "adaptive": False}))
    buys = [t for t in r["trades"] if t["side"] == "buy"]
    assert {t["symbol"] for t in buys} >= {"069500"} and len({t["symbol"] for t in buys}) >= 11
    assert all(t["reason"].startswith("장기 순위") for t in buys if t["symbol"] != "069500")
    sells = [t for t in r["trades"] if t["side"] == "sell"]
    assert all("장기 순위" in t["reason"] for t in sells)                         # 손절·목표가·보유일 매도 없음


# ---------------- 실시간 후보 · KIS ----------------

def test_analyze_live_kr_uses_full_market_rank(api_client, monkeypatch):
    from tests.test_decision_inputs import _setup
    client, Session, user = api_client
    papertrade = _setup(monkeypatch, ["B1", "L1", "L2"])
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "B1", "name": "기본"}])
    from app.services import accumulation, signals
    monkeypatch.setattr(accumulation, "result", lambda: None)
    monkeypatch.setattr(signals, "live_candidates", lambda market, us=None: {"items": [], "tags": {}, "penalty": {}, "notes": []})
    table = {"L1": {"lrank": 1, "lscore": 99, "ln": 900, "lmom": 50.0, "lvol": 20.0, "lhigh": -1.0},
             "L2": {"lrank": 2, "lscore": 98, "ln": 900, "lmom": 40.0, "lvol": 22.0, "lhigh": -3.0}}
    monkeypatch.setattr(longpick, "kr_table", lambda: table)
    a = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False, "strategy": "long"})))
    assert {"L1", "L2", "B1"} <= set(a["rows"])                                    # 전 종목 상위가 후보에 들어옴
    assert a["rows"]["L1"]["lrank"] == 1 and a["rows"]["L1"]["ln"] == 900
    assert a["rows"]["B1"]["lrank"] is None                                        # 전 종목 순위에 없으면 후보끼리 순위로 대신하지 않음
    b = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False, "strategy": "half"})))
    assert "L1" not in b["rows"]                                                   # 다른 운용 방식의 후보는 그대로


def test_kis_config_rejects_long_for_us(usenv):
    import json as _j
    r = usenv.c.put("/api/kis/config?market=US", json={"params": {"strategy": "long"}, "totp_code": usenv.code()})
    assert r.status_code in (400, 422) and "검증" in _j.dumps(r.json(), ensure_ascii=False)


def test_kis_config_accepts_long_for_kr(kenv):
    r = kenv.c.put("/api/kis/config", json={"params": {"strategy": "half_long"}, "totp_code": kenv.code()})
    assert r.status_code == 200, r.text
    st = kenv.c.get("/api/kis/status").json()
    assert st["strategy"]["key"] == "half_long" and st["strategy"]["long"]["top"] == 10


# ---------------- 장기 추천 탭 (사용자 결정 2026-12-02 — 국내는 1년 장기 순위로) ----------------

def test_longterm_tab_rows_sorted_by_kr_long_rank():
    from tests.test_routes import analyzed
    from app.api.routes import stocks
    raw = {s: analyzed(s, m, 100.0) for s, m in (("005930", "KR"), ("000660", "KR"), ("NEW1", "KR"), ("AAPL", "US"))}
    raw["005930"]["style"] = {"long_term_score": 90}      # 예전 손규칙 점수가 높아도
    table = {"NEW1": {"lrank": 1, "lscore": 99, "ln": 766, "lmom": 56.0, "lvol": 36.0, "lhigh": -0.4},
             "000660": {"lrank": 40, "lscore": 90, "ln": 766, "lmom": 20.0, "lvol": 50.0, "lhigh": -10.0}}
    d = stocks._rows_from(raw, {}, "longterm", table)
    assert [x["symbol"] for x in d["items"]][:2] == ["NEW1", "000660"]               # 국내는 장기 순위 순
    by = {x["symbol"]: x for x in d["items"]}
    assert by["NEW1"]["long_rank"]["lrank"] == 1 and by["005930"]["long_rank"] is None and by["AAPL"]["long_rank"] is None
    s = stocks._rows_from(raw, {}, "shortterm")
    assert all("long_rank" not in x for x in s["items"])                              # 단기 탭은 그대로


def test_longterm_tab_adds_top_ranked_kr(monkeypatch):
    from app.api.routes import stocks
    table = {"NEW1": {"lrank": 1}, stocks.KR_LONGTERM[0]["symbol"]: {"lrank": 2}, "NEW2": {"lrank": 3}}
    monkeypatch.setattr(longpick, "kr_table", lambda: table)
    lst = run(stocks._kr_long_list())
    syms = [c["symbol"] for c in lst]
    assert syms[:len(stocks.KR_LONGTERM)] == [c["symbol"] for c in stocks.KR_LONGTERM]
    assert syms[len(stocks.KR_LONGTERM):] == ["NEW1", "NEW2"] and len(syms) == len(set(syms))   # 이미 있는 종목은 또 안 넣음

    def boom():
        raise RuntimeError("일봉 파일 없음")
    monkeypatch.setattr(longpick, "kr_table", boom)
    assert run(stocks._kr_long_list()) == stocks.KR_LONGTERM                          # 순위 실패면 고정 목록만
