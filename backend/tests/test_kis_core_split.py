"""지수 ETF 나눠 사기 (사용자 화면 2026-12-04: KIS 미국 SPY '안전장치로 안 보냄 — 같은 종목 주문이 이미 접수·체결' 이 새벽 내내 5분마다 쌓임,
1회 한도 1,500달러라 하루 2주만 사져 목표 비중까지 몇 달)
→ 운용 방식의 지수 ETF 매수는 오늘 앞 주문이 '다 체결'이면 또 보냄(진행 중·결과 모름이면 막음) · 막힐 장중 제안은 아예 안 만듦"""
import pytest

from tests.conftest import run
from tests.test_kis_trade import kenv, usenv, add_us, us_get, us_post  # noqa: F401 — 픽스처
from app.services import kis_trade, paper_engine as pe


@pytest.fixture
def spy_env(usenv, monkeypatch):
    monkeypatch.setattr(pe, "DEFAULT_STRATEGY", {"KR": "ai", "US": "etf"})   # 미국 기본 = SPY 보유 (실제 기본값)
    usenv.ub.prices["SPY"] = 700.0
    us_post(usenv, "/api/kis/resume", json={"totp_code": usenv.code()})
    with kis_trade.market("US"):
        run(kis_trade.rebaseline(usenv.uid))
    return usenv


def _approve(env, oid):
    return us_post(env, "/api/kis/orders/approve", json={"ids": [oid], "totp_code": env.code()}).json()["results"][0]


def _status(env, oid):
    from app.models.kis import KisOrder

    async def go():
        async with env.Session() as s:
            return (await s.get(KisOrder, oid)).status
    return run(go())


def test_core_etf_bought_again_after_fill_but_not_while_open(spy_env):
    env = spy_env
    a = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="지수 ETF")
    assert _approve(env, a)["status"] == "submitted"
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    assert _status(env, a) == "filled"
    b = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="지수 ETF")
    assert _approve(env, b)["status"] == "submitted"                       # 앞 주문이 다 체결 → 이어서 삼
    assert [o["symbol"] for o in env.ub.orders].count("SPY") == 2
    # 다른 종목은 예전처럼 하루 한 번
    c = add_us(env, side="buy", symbol="AAPL", name="애플", budget=1_000, ref_price=float(env.ub.prices["AAPL"]), reason="AI")
    assert _approve(env, c)["status"] == "submitted"
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    d = add_us(env, side="buy", symbol="AAPL", name="애플", budget=1_000, ref_price=float(env.ub.prices["AAPL"]), reason="AI")
    r = _approve(env, d)
    assert r["status"] == "blocked" and "두 번 주문 방지" in r["message"]


def test_core_etf_blocked_while_previous_still_open(spy_env):
    from app.models.kis import KisOrder
    env = spy_env

    async def open_order():   # KIS 로 나갔고 아직 안 끝난 SPY 주문
        async with env.Session() as s:
            k = KisOrder(market="US", created_at=env.clock["t"].timestamp(), base_date="2026-11-23", source="ai", side="buy",
                         symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="지수 ETF", status="submitted",
                         expires_at=env.clock["t"].timestamp() + 86400, submitted_at=env.clock["t"].timestamp(), odno="0000099999")
            s.add(k)
            await s.commit()
    run(open_order())
    b = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="지수 ETF")
    r = _approve(env, b)
    assert r["status"] == "blocked" and "두 번 주문 방지" in r["message"]


def _fake_live(monkeypatch, env):
    from app.services import papertrade
    row = {"name": "SPY", "close": 700.0, "score": 50, "prob": 50, "quant": None, "grade": None, "accum": None, "accum_ok": False,
           "ma50": 690.0, "lrank": None, "lscore": None}

    async def fake(market, user_id, positions, params, intraday=False):
        return {"rows": {"SPY": dict(row)}, "regime": "상승 추세", "events": [], "aw": None, "last": "2026-11-23",
                "errors": [], "index": [], "prev_close": {"SPY": 700.0}}
    monkeypatch.setattr(papertrade, "analyze_live", fake)


def test_intraday_does_not_propose_core_while_previous_pending(spy_env, monkeypatch):
    env = spy_env
    _fake_live(monkeypatch, env)
    a = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="종가 판단")
    us_post(env, "/api/kis/orders/approve", json={"ids": [a], "totp_code": env.code()})
    from app.models.kis import KisOrder

    async def set_approved():   # 아직 장 열리기 전 승인 상태로 기다리는 것처럼
        async with env.Session() as s:
            k = await s.get(KisOrder, a)
            k.status, k.submitted_at = "approved", None
            await s.commit()
    run(set_approved())
    r = us_post(env, "/api/kis/propose", params={"intraday": "true"}).json()
    assert r["proposed"] == 0 and any("지수 ETF 앞 주문" in n for n in r["notes"])
    blocked = [o for o in us_get(env, "/api/kis/orders?kind=all").json()["items"] if o["status"] == "blocked"]
    assert blocked == []                                                   # '안전장치로 안 보냄' 이 쌓이지 않음


def test_intraday_proposes_core_again_after_fill(spy_env, monkeypatch):
    env = spy_env
    _fake_live(monkeypatch, env)
    a = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="종가 판단")
    _approve(env, a)
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    r = us_post(env, "/api/kis/propose", params={"intraday": "true"}).json()
    assert r["proposed"] == 1                                              # 체결 뒤엔 이어서 제안


def test_intraday_stops_when_daily_order_limit_reached(spy_env, monkeypatch):
    env = spy_env
    _fake_live(monkeypatch, env)
    env.c.put("/api/kis/config", params={"market": "US"}, json={"limits": {"max_orders_day": 1}, "totp_code": env.code()})
    a = add_us(env, side="buy", symbol="SPY", name="SPY", budget=1_500, ref_price=700.0, reason="종가 판단")
    _approve(env, a)
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    r = us_post(env, "/api/kis/propose", params={"intraday": "true"}).json()
    assert r["proposed"] == 0 and any("하루 한도" in n for n in r["notes"])
