"""KIS 체결 반영 — 주문번호 앞 0 (사용자 화면 2026-12-02: '테슬라 앱 0주 / KIS 3주' 로 미국 매수가 계속 막힘)
실제 KIS 모의투자: 주문 응답 odno '0000035736' · 미국 체결 내역 odno '35736' → 예전엔 같은 주문인 줄 몰라 '결과 모름' + 잔고 다름"""
import datetime as dt

from tests.conftest import run
from tests.test_kis_trade import kenv, usenv, add_us, us_get, us_post, ET  # noqa: F401 — 픽스처
from app.services import kis_trade


def _strip_zeros(env, monkeypatch):
    """가짜 KIS 미국 체결 내역도 실제처럼 주문번호 앞 0 을 빼고 줌"""
    from app.services import kis_order
    env.ub.prices.setdefault("TSLA", 416.0)
    orig, orig_order = env.ub.us_executions, env.ub.us_order

    async def order(*a, **k):   # 주문 응답 = 숫자 10자리 (앞 0)
        r = await orig_order(*a, **k)
        n = f"{len(env.ub.orders) + 35000:010d}"
        env.ub.orders[-1]["odno"] = n
        return {**r, "odno": n}
    monkeypatch.setattr(kis_order, "us_order", order)

    async def ex(day=None):
        return [{**e, "odno": e["odno"].lstrip("0")} for e in await orig(day)]
    monkeypatch.setattr(kis_order, "us_executions", ex)


def _status(env, oid):
    from app.models.kis import KisOrder

    async def go():
        async with env.Session() as s:
            return await s.get(KisOrder, oid)
    return run(go())


def test_odno_key():
    assert kis_trade.odno_key("0000035736") == kis_trade.odno_key("35736") == "35736"
    assert kis_trade.odno_key(" 0000000000 ") == "0" and kis_trade.odno_key(None) == "0"


def test_us_fill_found_even_when_odno_has_no_leading_zeros(usenv, monkeypatch):
    _strip_zeros(usenv, monkeypatch)
    us_post(usenv, "/api/kis/resume", json={"totp_code": usenv.code()})
    with kis_trade.market("US"):
        run(kis_trade.rebaseline(usenv.uid))
    a = add_us(usenv, side="buy", symbol="TSLA", name="테슬라", budget=1_300, ref_price=float(usenv.ub.prices["TSLA"]), reason="AI")
    assert us_post(usenv, "/api/kis/orders/approve", json={"ids": [a], "totp_code": usenv.code()}).json()["results"][0]["status"] == "submitted"
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    assert _status(usenv, a).status == "filled"
    st = us_get(usenv, "/api/kis/status").json()
    assert st["mismatches"] == []
    # 다음 매수가 '잔고 다름'으로 막히지 않음
    b = add_us(usenv, side="buy", symbol="AAPL", name="애플", budget=1_000, ref_price=float(usenv.ub.prices["AAPL"]), reason="AI")
    r = us_post(usenv, "/api/kis/orders/approve", json={"ids": [b], "totp_code": usenv.code()}).json()["results"][0]
    assert r["status"] == "submitted", r


def _unknown_tsla(env, monkeypatch, qty=3):
    """예전 버그로 남은 상태 재현: KIS 에선 체결(3주)됐는데 앱은 '결과 모름' · 기록 0주"""
    from app.models.kis import KisOrder
    _strip_zeros(env, monkeypatch)
    us_post(env, "/api/kis/resume", json={"totp_code": env.code()})
    with kis_trade.market("US"):
        run(kis_trade.rebaseline(env.uid))
    px = float(env.ub.prices["TSLA"])
    env.clock["t"] += dt.timedelta(minutes=1)
    env.ub.orders.append({"odno": "0000035736", "side": "buy", "symbol": "TSLA", "qty": qty, "px": px, "limit": px, "filled": qty, "exchange": "NAS"})
    env.ub.holdings["TSLA"] = [qty, px]
    env.ub.cash -= qty * px

    async def go():
        async with env.Session() as s:
            k = KisOrder(market="US", created_at=env.clock["t"].timestamp(), base_date="2026-11-23", source="ai", side="buy",
                         symbol="TSLA", name="테슬라", qty=qty, budget=2_000, ref_price=px, reason="AI", status="unknown",
                         expires_at=env.clock["t"].timestamp() + 86400, submitted_at=env.clock["t"].timestamp(), odno="0000035736",
                         message="KIS 체결 내역에 이 주문번호가 없음 — KIS 앱에서 확인")
            s.add(k)
            await s.commit()
            return k.id
    oid = run(go())
    kis_trade._US["_balance_cache"]["data"] = None
    return oid


def test_unknown_order_found_later_fixes_mismatch(usenv, monkeypatch):
    oid = _unknown_tsla(usenv, monkeypatch)
    st = us_get(usenv, "/api/kis/status").json()
    assert {m["symbol"]: (m["app"], m["kis"]) for m in st["mismatches"]} == {"TSLA": (0, 3)}     # 사용자 화면 그대로
    usenv.clock["t"] += dt.timedelta(minutes=11)                                                  # 10분마다 다시 찾음
    with kis_trade.market("US"):
        assert run(kis_trade.refresh_fills()) == 1
    k = _status(usenv, oid)
    assert k.status == "filled" and k.filled_qty == 3 and "체결 내역에서 찾음" in k.message
    kis_trade._US["_balance_cache"]["data"] = None
    assert us_get(usenv, "/api/kis/status").json()["mismatches"] == []
    log = [l["action"] for l in us_get(usenv, "/api/kis/log").json()["items"]]
    assert "fill_found" in log


def test_buy_rechecks_unknown_before_blocking(usenv, monkeypatch):
    """10분을 기다리지 않아도 매수 직전 '잔고 다름' 확인 전에 다시 찾아서 반영 → 막히지 않음"""
    _unknown_tsla(usenv, monkeypatch)
    b = add_us(usenv, side="buy", symbol="AAPL", name="애플", budget=1_000, ref_price=float(usenv.ub.prices["AAPL"]), reason="AI")
    r = us_post(usenv, "/api/kis/orders/approve", json={"ids": [b], "totp_code": usenv.code()}).json()["results"][0]
    assert r["status"] == "submitted", r


def test_unknown_found_after_rebaseline_not_double_counted(usenv, monkeypatch):
    """사용자가 이미 '기준 다시 맞추기'를 눌렀으면 그 3주는 기록에 들어 있음 → 찾아도 또 더하지 않음"""
    oid = _unknown_tsla(usenv, monkeypatch)
    usenv.clock["t"] += dt.timedelta(minutes=1)
    with kis_trade.market("US"):
        run(kis_trade.rebaseline(usenv.uid))
    k = _status(usenv, oid)
    assert k.status == "filled" and "이미 들어 있어" in k.message
    usenv.clock["t"] += dt.timedelta(minutes=11)
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    kis_trade._US["_balance_cache"]["data"] = None
    st = us_get(usenv, "/api/kis/status").json()
    assert st["mismatches"] == [] and {h["symbol"]: h["qty"] for h in st["balance"]["holdings"]}.get("TSLA") == 3


def test_unknown_recheck_throttled(usenv, monkeypatch):
    """장 마감 뒤 매분 도는 확인이 KIS 체결 조회를 매분 부르지 않음 (10분마다)"""
    _unknown_tsla(usenv, monkeypatch)
    from app.services import kis_order
    calls = []
    orig = kis_order.us_executions

    async def counted(day=None):
        calls.append(day)
        return await orig(day)
    monkeypatch.setattr(kis_order, "us_executions", counted)
    kis_trade._lost_at["US"] = kis_trade.time.time()        # 방금 확인함
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    assert calls == []


def test_unknown_found_after_old_rebaseline_without_timestamp(usenv, monkeypatch):
    """실제로 생긴 일: 애플 4주를 이 기능 전에 '기준 다시 맞추기'로 이미 기록함(기준 시각 기록 없음) →
    나중에 체결 내역에서 찾았을 때 또 더해서 앱 8주 / KIS 4주가 됨 → 잔고 차이로 설명될 때만 더함"""
    import json
    oid = _unknown_tsla(usenv, monkeypatch)
    from app.models.kis import KisTrade
    from sqlalchemy import select

    async def old_baseline():   # 예전 방식의 기준 맞추기: 기록 = KIS 잔고(TSLA 3) · baseline_at 없음
        async with usenv.Session() as s:
            row = await s.get(KisTrade, 2)   # id 2 = 미국
            st = json.loads(row.state)
            st["expected"] = {"TSLA": 3}
            st.pop("baseline_at", None)
            row.state = json.dumps(st)
            await s.commit()
    run(old_baseline())
    usenv.clock["t"] += dt.timedelta(minutes=11)
    with kis_trade.market("US"):
        run(kis_trade.refresh_fills())
    assert _status(usenv, oid).status == "filled"
    kis_trade._US["_balance_cache"]["data"] = None
    assert us_get(usenv, "/api/kis/status").json()["mismatches"] == []        # 3 + 3 = 6 이 아님
