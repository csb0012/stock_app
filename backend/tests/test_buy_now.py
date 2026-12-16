"""매수 추천 화면 (buy_now.py — 사용자 요청 2026-12-16): AI 모의투자·KIS 와 같은 판단(analyze_live)을 그대로 보여 주는지,
지금 사도 되나(상태)·적정가·연속 통과 확인·판단 시각·API"""
import datetime as dt
import time

import pytest

from tests.conftest import run
from app.services import buy_now, paper_engine as pe


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    monkeypatch.setattr(buy_now, "_state", {m: {"running": False, "result": None, "error": None, "started": None, "seen": {},
                                                "last_close_day": None} for m in buy_now.MARKETS})
    monkeypatch.setattr(pe, "DEFAULT_STRATEGY", dict(pe.DEFAULT_STRATEGY_REAL))   # 실제 기본 (국내 반반(장기) · 미국 ETF)


def _row(close, score=70, prob=60, name=None, ma50=None, lrank=None):
    return {"name": name or "x", "close": close, "score": score, "prob": prob, "quant": 70, "grade": "B",
            "accum": None, "accum_ok": False, "ma50": ma50 if ma50 is not None else close * 0.9, "lrank": lrank, "lscore": None,
            "ln": 1000, "lmom": 30.0, "lvol": 25.0, "lhigh": -5.0}


def _analysis(rows, prev=None, levels=None):
    return {"rows": rows, "regime": "상승 추세", "events": [], "last": "2026-12-16", "errors": [],
            "prev_close": prev or {s: r["close"] for s, r in rows.items()}, "levels": levels or {}}


# ---------------- 지금 사도 되나 ----------------

def test_entry_status_chase_falling_limit_buy():
    lv = {"buy_price": 95.0, "buy_low": 93.0, "buy_high": 97.0}
    assert buy_now.entry_status(104, 100, lv)["key"] == "chase"           # 오늘 +4% → 쫓지 않음
    assert "95원" in buy_now.entry_status(104, 100, lv)["note"]            # 적정가 안내 (국내 = 원)
    assert "$95.00" in buy_now.entry_status(103, 100, lv, "US")["note"]   # 미국 = 달러
    assert buy_now.entry_status(103, 100, lv)["key"] == "limit"           # +3% 이하지만 적정가 범위 위 → 지정가
    assert buy_now.entry_status(93.5, 100, lv)["key"] == "falling"        # −6.5% 급락 (−2×3% 넘게)
    assert buy_now.entry_status(96, 100, lv)["key"] == "buy"              # 범위 안
    assert buy_now.entry_status(96, None, {})["key"] == "buy"             # 전날 종가·적정가 없음 → 막지 않음
    assert buy_now.entry_status(103, 100, None)["key"] == "buy"           # 적정가 없음 + 허용 안 → 지금 매수


# ---------------- 목록 만들기 ----------------

def test_build_us_default_buys_spy_and_short_list_is_ai_rule():
    default, short = buy_now._params("US")
    assert default["strategy"] == "etf" and short["strategy"] == "ai"
    rows = {"SPY": _row(500, score=30, prob=40, name="SPY"),
            "AAA": _row(100, score=80, prob=60, name="에이"),
            "BBB": _row(50, score=75, prob=58, name="비", ma50=60),          # 50일선 아래 → 단기 목록에서 빠짐 (추세 필터)
            "CCC": _row(20, score=90, prob=50, name="씨"),                  # 확률 55% 미만 → 빠짐
            "DDD": _row(30, score=59, prob=70, name="디")}                  # 점수 60 미만 → 빠짐
    a = _analysis(rows, levels={"AAA": {"buy_price": 98.0, "buy_high": 101.0, "target_price": 110.0, "stop_loss": 92.0}})
    res, passed = buy_now.build("US", a, default, short, False, {}, time.time())
    assert [p["symbol"] for p in res["picks"]] == ["SPY"]                    # 미국 기본 = 지수 ETF 보유
    spy = res["picks"][0]
    assert spy["core"] and spy["rule_stop"] is None and spy["max_hold"] is None and spy["weight_pct"] > 90
    assert [s["symbol"] for s in res["short"]] == ["AAA"]
    aaa = res["short"][0]
    assert aaa["levels"]["buy_price"] == 98.0 and aaa["status"]["key"] == "buy"
    assert aaa["rule_stop"] == pytest.approx(93.0) and aaa["rule_target"] == pytest.approx(115.0) and aaa["max_hold"] == 20
    assert res["mode"] == "close" and all(p["confirmed"] for p in res["picks"] + res["short"])   # 종가 판단은 확인 필요 없음
    assert res["strategy"]["key"] == "etf" and res["short_rule"]["buy_score"] == 60


def test_build_kr_default_is_half_long_rank_picks():
    default, short = buy_now._params("KR")
    assert default["strategy"] == "half_long"
    rows = {"069500": _row(40000, score=40, name="KODEX 200"),
            "LOW": _row(3000, score=95, prob=70, lrank=900, name="순위낮음"),
            "BIG": _row(2_000_000, score=20, prob=40, lrank=1, name="비싼 1위")}   # 한 주 200만 원 — 작은 계좌였다면 건너뜀
    for i in range(2, 12):
        rows[f"R{i}"] = _row(1000 * i, score=20, prob=40, lrank=i, name=f"순위{i}")
    res, _ = buy_now.build("KR", _analysis(rows), default, short, False, {}, time.time())
    syms = [p["symbol"] for p in res["picks"]]
    assert syms[0] == "069500" and set(syms[1:]) == {"BIG"} | {f"R{i}" for i in range(2, 11)}   # 지수 ETF + 장기 순위 상위 10
    assert "R11" not in syms and "LOW" not in syms                         # 점수가 높아도 순위 밖이면 안 삼
    assert all(p["rule_stop"] is None for p in res["picks"])              # 장기 AI·지수 ETF 는 손절·목표 없음 (검증 그대로)
    assert [s["symbol"] for s in res["short"]] == ["LOW"]                  # 단기 AI 점수 목록엔 들어감 (참고용)


def test_intraday_needs_two_passes_in_a_row():
    default, short = buy_now._params("US")
    rows = {"SPY": _row(500, name="SPY"), "AAA": _row(100, score=80, prob=60)}
    t0 = 1_000_000.0
    r1, seen = buy_now.build("US", _analysis(rows), default, short, True, {}, t0)
    assert not r1["picks"][0]["confirmed"] and not r1["short"][0]["confirmed"]          # 처음 통과 = 확인 중
    r2, seen2 = buy_now.build("US", _analysis(rows), default, short, True, seen, t0 + 600)
    assert r2["picks"][0]["confirmed"] and r2["short"][0]["confirmed"]                  # 10분 뒤 다시 통과 = 확인됨
    gap = buy_now.INTERVAL_MIN * 60 * buy_now.CONFIRM_GAP
    r3, _ = buy_now.build("US", _analysis(rows), default, short, True, seen2, t0 + 600 + gap + 1)
    assert not r3["picks"][0]["confirmed"]                                              # 너무 오래 끊겼으면 다시 확인
    r4, _ = buy_now.build("US", _analysis({"SPY": rows["SPY"]}), default, short, True, seen, t0 + 600)
    assert r4["short"] == []                                                            # 통과 못 하면 목록에서 빠짐


# ---------------- 판단 실행·시각 ----------------

def test_refresh_uses_same_decision_function_and_keeps_errors(monkeypatch):
    from app.services import papertrade
    calls = []

    async def fake(market, user_id, positions, params, intraday=False):
        calls.append((market, user_id, positions, params["strategy"], intraday))
        return _analysis({"SPY": _row(500, name="SPY")})
    monkeypatch.setattr(papertrade, "analyze_live", fake)
    monkeypatch.setattr(buy_now, "phase", lambda m, now=None: "open")
    res = run(buy_now.refresh("US", manual=True))
    assert calls == [("US", 0, {}, "etf", True)]                         # 개인 관심종목·보유 없이 · 장중이면 장중 판단
    assert buy_now._state["US"]["result"] is res and res["mode"] == "intraday" and res["at"]
    assert buy_now._state["US"]["seen"] and not buy_now._state["US"]["running"]

    async def boom(*a, **k):
        raise RuntimeError("일봉을 받은 종목이 없음")
    monkeypatch.setattr(papertrade, "analyze_live", boom)
    monkeypatch.setattr(buy_now, "phase", lambda m, now=None: "closed")
    with pytest.raises(RuntimeError):
        run(buy_now.refresh("US"))
    st = buy_now._state["US"]
    assert "일봉" in st["error"] and not st["running"] and st["result"] is res   # 실패해도 이전 결과는 남김 (오류는 따로 표시)


def test_refresh_times_out_instead_of_running_forever(monkeypatch):
    """시세 서버가 응답이 없으면 '판단 중'에 계속 머물지 않고 시간 제한 뒤 실패 사유"""
    import asyncio
    from app.services import papertrade

    async def slow(*a, **k):
        await asyncio.sleep(10)
    monkeypatch.setattr(papertrade, "analyze_live", slow)
    monkeypatch.setattr(buy_now, "TIMEOUT_SEC", 0.05)
    monkeypatch.setattr(buy_now, "phase", lambda m, now=None: "open")
    with pytest.raises(RuntimeError):
        run(buy_now.refresh("KR"))
    st = buy_now._state["KR"]
    assert "끝나지 않음" in st["error"] and not st["running"]


def test_due_schedule(monkeypatch):
    kst = buy_now._TZ["KR"]
    open_t = dt.datetime(2026, 12, 16, 10, 0, tzinfo=kst)       # 수요일 장중
    after = dt.datetime(2026, 12, 16, 15, 50, tzinfo=kst)       # 마감 20분 뒤
    before_close_run = dt.datetime(2026, 12, 16, 15, 40, tzinfo=kst)
    st = buy_now._state["KR"]
    assert buy_now.due("KR", open_t)                             # 결과 없음 → 바로
    st.update(result={"x": 1}, started=open_t.timestamp() - 300)
    assert not buy_now.due("KR", open_t)                         # 장중 5분 전에 했음 → 아직
    st["started"] = open_t.timestamp() - 600
    assert buy_now.due("KR", open_t)                             # 10분 지남
    st["running"] = True
    assert not buy_now.due("KR", open_t)                         # 진행 중이면 안 함
    st.update(running=False, started=before_close_run.timestamp() - 600)
    assert not buy_now.due("KR", before_close_run)               # 마감 10분 뒤 = 아직 (15분 뒤부터)
    assert buy_now.due("KR", after)                              # 마감 15분 뒤 하루 한 번 종가 판단
    st["last_close_day"] = "2026-12-16"
    assert not buy_now.due("KR", after)                          # 오늘 이미 함
    assert buy_now.phase("KR", dt.datetime(2026, 12, 19, 10, 0, tzinfo=kst)) == "closed"   # 토요일


def test_analyze_live_returns_buy_levels_for_screen(api_client, monkeypatch):
    """analyze_live 가 화면용 추천 매입가를 같이 돌려줌 (판단 점수는 그대로)"""
    from tests.test_decision_inputs import _setup
    from app.services import quote
    client, Session, user = api_client
    papertrade = _setup(monkeypatch, ["SPY", "AAA"])
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "AAA", "name": "에이"}])
    monkeypatch.setattr(quote, "analyze_candles", lambda market, candles, *a: {"prediction": {
        "probability": 63, "buy_price": 10.5, "buy_low": 10.0, "buy_high": 11.0, "buy_comment": "약상승", "target_price": 12.0, "stop_loss": 9.0}})
    from app.services import signals
    monkeypatch.setattr(signals, "live_candidates", lambda market, us=None: {"items": [], "tags": {}, "penalty": {}, "notes": []})

    async def no_us():
        return []
    monkeypatch.setattr(signals, "us_value_candidates", no_us)
    a = run(papertrade.analyze_live("US", user.id, {}, pe.clean_params({"adaptive": False})))
    assert a["levels"]["AAA"]["buy_price"] == 10.5 and a["levels"]["AAA"]["stop_loss"] == 9.0
    assert a["rows"]["AAA"]["prob"] == 63
    default, short = buy_now._params("US")
    res, _ = buy_now.build("US", a, default, short, False, {}, time.time())
    assert res["base_date"] == a["last"]


# ---------------- API ----------------

@pytest.fixture
def client(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.routes import buy_now as route
    from app.api.routes.auth import get_current_user
    app = FastAPI()
    app.include_router(route.router, prefix="/api")
    app.dependency_overrides[get_current_user] = lambda: object()
    return TestClient(app)


def test_api_view_refresh_and_errors(client, monkeypatch):
    r = client.get("/api/buy-now?market=KR")
    assert r.status_code == 200
    j = r.json()
    for k in ("result", "running", "error", "phase", "interval_min", "next_at", "can_refresh"):
        assert k in j
    assert client.get("/api/buy-now?market=JP").status_code == 422
    started = []

    async def fake_refresh(m, manual=False):
        started.append((m, manual))
    monkeypatch.setattr(buy_now, "refresh", fake_refresh)
    assert client.post("/api/buy-now/refresh?market=US").json() == {"started": True}
    buy_now._state["US"]["running"] = True
    assert client.post("/api/buy-now/refresh?market=US").status_code == 409            # 진행 중
    buy_now._state["US"].update(running=False, started=time.time())
    r = client.post("/api/buy-now/refresh?market=US")
    assert r.status_code == 409 and "분 뒤" in r.json()["detail"]                       # 방금 함
