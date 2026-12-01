"""퀀트 1년 수익률·긴 검증 (사용자 요청 2026-12-01):
긴 요인(12개월 RS·52주) · 5거래일 표본 · 일봉 3년 저장본(새 봉만 받기, 수정주가 바뀌면 다시) · 네이버 연간 실적 · 네이버 과거 수급"""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.services import quant, accumulation, fundamentals, flows, flow_history
from tests.conftest import run
from tests.test_quant import candles, walk


# ---------------- 긴 요인 ----------------

def test_long_factor_frame_uses_one_year():
    cs = candles(walk(400, 0, 1))
    f = quant.factor_frame(cs, long=True)
    assert len(f) == 400 - quant.MIN_ROWS_LONG + 1 and f.attrs["long"]
    assert f["rs"].dtype == np.float32
    c = pd.Series([x["close"] for x in cs])
    i = len(cs) - 1
    r = lambda n: c[i] / c[i - n] - 1   # noqa: E731
    assert f["rs"].iloc[-1] == pytest.approx(0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252), rel=1e-5)
    hi = max(x["high"] for x in cs[-252:])
    assert f["high52"].iloc[-1] == pytest.approx(c[i] / hi, rel=1e-5)          # 52주 = 252거래일 고점
    assert quant.factor_frame(candles(walk(250, 0, 1)), long=True).empty        # 1년 미만 → 점수 없음
    assert not quant.factor_frame(candles(walk(250, 0, 1))).empty               # 짧은 버전은 그대로 (시뮬레이션용)


def test_long_factor_frame_no_future_data():
    base = walk(400, 0.001, 7)
    a = quant.factor_frame(candles(base[:350] + [x * 2 for x in base[350:]]), long=True)
    b = quant.factor_frame(candles(base[:350] + [x * 0.5 for x in base[350:]]), long=True)
    n = 350 - quant.MIN_ROWS_LONG + 1
    pd.testing.assert_frame_equal(a.iloc[:n][quant.KEYS], b.iloc[:n][quant.KEYS])


def test_sample_dates_keeps_last_and_every_step():
    ds = [f"d{i:03d}" for i in range(23)]
    keep = quant.sample_dates(ds, 5)
    assert "d022" in keep and "d017" in keep and "d002" in keep and len(keep) == 5
    assert quant.sample_dates(ds, 1) == set(ds)


def test_build_long_history_validation_gap_in_trading_days():
    """3년 치(긴 요인) → 검증 기간이 몇 달이 아니라 1년 가까이 · 학습 구간 결과(20거래일)가 검증 시작 전에 끝남"""
    rng = np.random.default_rng(0)
    frames = {}
    for i in range(80):
        cs = candles(walk(750, rng.normal(0, 0.002), 100 + i), start="2023-11-01")
        frames[f"{i:06d}"] = quant.factor_frame(cs, long=True)
    q = quant.build(frames)
    v = q["validation"]
    cal = quant.all_dates(frames)
    pos = {d: k for k, d in enumerate(cal)}
    assert q["long"] and q["history_days"] == 750 - quant.MIN_ROWS_LONG + 1 and q["sample_step"] == quant.SAMPLE_STEP
    assert pos[v["train"][1]] + quant.HORIZON < pos[v["test"][0]]
    assert v["test_days"] >= 200 and v["train_days"] >= 180                    # 예전 2~3개월 → 약 1년씩
    assert v["sample_dates"] * quant.SAMPLE_STEP >= v["test_days"] - quant.SAMPLE_STEP
    assert "12개월" in next(f for f in q["factors"] if f["key"] == "rs")["about"]
    short = quant.build({k: quant.factor_frame(candles(walk(200, 0, int(k))), long=False) for k in list(frames)[:30]})
    assert "6개월" in next(f for f in short["factors"] if f["key"] == "rs")["about"]   # 짧은 표면 설명도 짧은 것


# ---------------- 일봉 저장본 ----------------

def _cs(closes, start="2026-01-01"):
    return candles(closes, start=start)


def test_merge_daily_appends_and_detects_adjustment():
    old = accumulation._pack(_cs([100.0 + i for i in range(50)]))
    d40 = accumulation._unpack(old)["date"].iloc[40]
    new = _cs([100.0 + i for i in range(40, 60)], start=d40)
    new[9]["close"] = 999                       # old 의 마지막 날(49) — 장중 값이었을 수 있어 비교에서 뺌, 새 값으로 바뀜
    m = accumulation.merge_daily(old, new)
    assert len(m["d"]) == 60 and m["x"][49, 3] == 999 and m["x"][-1, 3] == 159
    split = [dict(c, close=c["close"] / 2) for c in new]                     # 액면분할 → 수정주가가 바뀜
    assert accumulation.merge_daily(old, split) is None
    far = _cs([100.0] * 10, start="2026-12-01")                             # 오래 꺼져 있어 겹치는 날 없음
    assert accumulation.merge_daily(old, far) is None
    assert accumulation.merge_daily(None, new) is None and accumulation.merge_daily(old, []) is None
    big = accumulation._pack(_cs([100.0] * accumulation.QUANT_CANDLES))
    assert len(accumulation.merge_daily(big, _cs([100.0] * 30, start=accumulation._unpack(big)["date"].iloc[-10]))["d"]) \
        == accumulation.QUANT_CANDLES                                           # 3년 넘는 앞부분은 버림


def test_daily_candles_fetches_recent_only_after_first(monkeypatch):
    from app.services import kis_api
    calls = []
    hist = walk(800, 0, 3)

    def series_upto(n, scale=1.0):
        return [dict(c, close=c["close"] * scale) for c in _cs(hist, start="2023-06-01")[:n]]
    state = {"n": 760, "scale": 1.0}

    async def fake_chart(sym, count):
        calls.append(count)
        return {"candles": series_upto(state["n"], state["scale"])[-count:]}
    monkeypatch.setattr(kis_api.kis_client, "get_kr_chart", fake_chart)
    daily, cnt = {}, {}
    df = run(accumulation.daily_candles("A", daily, cnt))
    assert calls == [accumulation.QUANT_CANDLES] and len(df) == accumulation.QUANT_CANDLES and cnt == {"full": 1}
    state["n"] = 762                                                           # 다음 날: 새 봉 2개
    df2 = run(accumulation.daily_candles("A", daily, cnt))
    assert calls[-1] == accumulation.RECENT and cnt["recent"] == 1
    assert df2["date"].iloc[-1] > df["date"].iloc[-1] and len(df2) == accumulation.QUANT_CANDLES
    assert df2["close"].iloc[-1] == pytest.approx(hist[761], rel=1e-6)
    state.update(n=763, scale=0.5)                                             # 수정주가가 바뀜 → 처음부터
    run(accumulation.daily_candles("A", daily, cnt))
    assert calls[-2:] == [accumulation.RECENT, accumulation.QUANT_CANDLES] and cnt["full"] == 2
    accumulation._save_daily(daily)
    assert set(accumulation._load_daily()) == {"A"}


# ---------------- 연간 실적 ----------------

ANNUAL = [{"q": "202312", "eps": 100.0, "bps": 1000.0, "sales": 1000.0, "op": 100.0},
          {"q": "202412", "eps": 200.0, "bps": 1100.0, "sales": 1000.0, "op": 150.0},
          {"q": "202512", "eps": 300.0, "bps": 1200.0, "sales": 1000.0, "op": 200.0}]


def test_annual_metrics_known_after_deadline():
    assert fundamentals.known_from_annual("202412") == date(2025, 3, 31)
    assert fundamentals.known_from_annual("202503") == date(2025, 6, 29)       # 3월 결산도 +90일
    assert fundamentals.annual_metrics(ANNUAL, date(2024, 3, 29)) is None       # 2023 실적 공시 기한 전
    m = fundamentals.annual_metrics(ANNUAL, date(2025, 3, 30))
    assert m["q"] == "202312" and m["eps_ttm"] == 100 and m["roe"] == 10.0 and m["op_margin"] == 10.0
    assert fundamentals.annual_metrics(ANNUAL, date(2025, 3, 31))["q"] == "202412"
    assert fundamentals.annual_metrics(ANNUAL[:1], date(2025, 12, 1)) is None   # 다음 해 실적이 나왔어야 할 때 = 묵은 값


def test_factor_rows_falls_back_to_annual_without_future():
    q = [{"q": f"2026{m:02d}", "eps": 10.0, "bps": 1300.0, "sales": 100.0, "op": 30.0} for m in (3, 6)]   # 분기 2개뿐 → TTM 못 냄
    dates = pd.bdate_range("2024-03-01", "2026-09-30").strftime("%Y-%m-%d")
    fr = pd.DataFrame({"date": dates, "close": 5000.0})
    a = fundamentals.factor_rows(q, fr, ANNUAL)
    assert np.isnan(a.set_index("date").loc["2024-03-29", "ep"])              # 2023 연간 공시 기한(3/30) 전 → 값 없음
    row = a.set_index("date")
    assert row.loc["2025-03-28", "ep"] == pytest.approx(100 / 5000)          # 2023 연간 (2024-03-30 부터 알려짐)
    assert row.loc["2025-04-01", "ep"] == pytest.approx(200 / 5000) and row.loc["2026-04-01", "ep"] == pytest.approx(300 / 5000)
    later = [dict(x) for x in ANNUAL]
    later[-1]["eps"] = 9999                                                    # 2025 실적을 바꿔도 공시 기한 전 날은 같아야 함
    b = fundamentals.factor_rows(q, fr, later)
    cut = a["date"] < "2026-03-31"
    pd.testing.assert_frame_equal(a[cut], b[cut])
    assert fundamentals.factor_rows(q, fr)["ep"].isna().all()                  # 연간 없이 분기 2개면 예전처럼 값 없음


def test_refresh_kr_fetches_annual_and_backfills_old_entries(monkeypatch):
    got = []

    async def fake_fetch(client, s, period="quarter"):
        got.append((s, period))
        if period == "annual" and s == "000002":
            raise RuntimeError("연간 없음")
        return [{"q": "202512" if period == "annual" else "202609", "eps": 1.0}]
    today = date.today().isoformat()
    monkeypatch.setattr(fundamentals, "_fetch_kr", fake_fetch)
    monkeypatch.setattr(fundamentals, "_kr", {"000001": {"q": [], "fetched": today},          # 오늘 받았지만 연간 없음 → 다시
                                              "000003": {"q": [], "a": [], "fetched": today}})  # 다 있음 → 안 받음
    monkeypatch.setattr(fundamentals, "_save", lambda: None)
    run(fundamentals.refresh_kr(["000001", "000002", "000003"]))
    assert sorted(got) == [("000001", "annual"), ("000001", "quarter"), ("000002", "annual"), ("000002", "quarter")]
    assert fundamentals.kr_annual("000001")[0]["q"] == "202512"
    assert fundamentals.kr_annual("000002") == [] and fundamentals.kr_quarters("000002")    # 연간 실패해도 분기는 저장
    frames = {"000001": pd.DataFrame({"date": ["2026-05-01", "2026-05-04"], "close": [100.0, 100.0]})}
    out = fundamentals.kr_factor_frame(frames, keep={"2026-05-04"})
    assert list(out["date"]) == ["2026-05-04"]                                 # 퀀트가 쓰는 날짜만 계산


# ---------------- 네이버 과거 수급 ----------------

def nrow(d, f, o, p):
    return {"bizdate": d, "foreignerPureBuyQuant": f, "organPureBuyQuant": o, "individualPureBuyQuant": p}


def test_flow_history_parse():
    rows = flow_history.parse([nrow("20261130", "+5,140,224", "-1,067,230", "-4,001,612"), nrow("20261127", "-", "1", "2")])
    assert rows == [(20261130, 5140224.0, -1067230.0, -4001612.0)]             # 값이 빈 날은 뺌
    assert flow_history.parse([]) == []
    with pytest.raises(ValueError):
        flow_history.parse({"error": 1})
    with pytest.raises(ValueError):
        flow_history.parse([{"date": "x"}])


class FakeResp:
    def __init__(self, code, body):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


class FakeClient:
    """bizdate '전' 날짜를 최신순으로 pageSize 개 (네이버와 같음)"""
    def __init__(self, days):
        self.days, self.calls = sorted(days, reverse=True), []

    async def get(self, url, params=None):
        self.calls.append(dict(params or {}))
        b = params.get("bizdate")
        rows = [d for d in self.days if b is None or d < b][:params["pageSize"]]
        return FakeResp(200, [nrow(str(d), "+10", "+5", "-15") for d in rows])


def test_flow_history_fetch_pages_back_and_skips_today(monkeypatch):
    monkeypatch.setattr(flow_history.asyncio, "sleep", _nosleep)
    today = int(date.today().strftime("%Y%m%d"))
    days = [int(d) for d in pd.bdate_range(end=date.today(), periods=200).strftime("%Y%m%d")]
    c = FakeClient(days)
    rows = run(flow_history._fetch_impl(c, "A", 130))
    assert today not in [r[0] for r in rows] and len(rows) >= 130
    assert c.calls[0] == {"pageSize": 60} and all("bizdate" in x for x in c.calls[1:]) and len(c.calls) == 3
    short = FakeClient(days[-50:])
    assert len(run(flow_history._fetch_impl(short, "A", 500))) >= 48 and len(short.calls) == 1   # 상장 초기에서 멈춤


async def _nosleep(*a):
    return None


def test_flow_history_refresh_and_quant_flow_factor(monkeypatch):
    today = date.today().isoformat()
    days = [int(d) for d in pd.bdate_range(end="2026-11-27", periods=40).strftime("%Y%m%d")]

    async def fake_fetch(client, sym, n):
        return [(d, 100.0, 50.0, -150.0) for d in days[-n:]]
    monkeypatch.setattr(flow_history, "fetch", fake_fetch)
    st = run(flow_history.refresh(["A", "B"]))
    assert st["symbols"] == 2 and "2/2" in st["message"] and flow_history.todo(["A", "B"]) == []
    assert flow_history._load()["A"]["f"].dtype == np.float32 and flow_history._load()["A"]["fetched"] == today
    s = flow_history.series("A")
    assert len(s) == 40 and s[max(s)] == (100.0, 50.0)

    # 퀀트 수급: KIS 기록이 없는 날은 네이버, 있는 날은 KIS 우선
    dates = [f"{d // 10000:04d}-{d // 100 % 100:02d}-{d % 100:02d}" for d in days]
    f = pd.DataFrame({"date": dates, "close": 1000.0, "tv20": 1e6})
    monkeypatch.setattr(flows, "_mem", {"A": {dates[-2]: {"frgn_qty": -1000, "orgn_qty": 0, "prsn_qty": 0}}})
    out = flows.factor_frame({"A": f}).set_index("date")["flow"]
    assert out[dates[10]] == pytest.approx(5 * 150 * 1000 / 5e6)               # 네이버 값만으로 계산됨
    assert out[dates[-1]] == pytest.approx((4 * 150 - 1000) * 1000 / 5e6)     # 전날은 KIS 값(-1000)
    kept = flows.factor_frame({"A": f}, keep={dates[-1], dates[10]})
    assert sorted(kept["date"]) == sorted([dates[10], dates[-1]])


def test_startup_rescans_old_short_result_once(monkeypatch, tmp_path):
    """업데이트 직후: 예전(6개월 RS) 퀀트 결과면 서버 시작 때 한 번 다시 스캔, 1년 버전이면 안 함"""
    from app.services import market_calendar
    calls = []

    async def fake_scan(force=False):
        calls.append(1)

    async def nosleep(*a):
        return None
    monkeypatch.setattr(accumulation, "scan", fake_scan)
    monkeypatch.setattr(accumulation.asyncio, "sleep", nosleep)
    monkeypatch.setattr(accumulation, "_FRAMES", tmp_path / "qf.pkl")
    (tmp_path / "qf.pkl").write_bytes(b"x")
    monkeypatch.setattr(accumulation, "stale", lambda: False)
    monkeypatch.setattr(market_calendar, "is_market_open", lambda m: True)
    monkeypatch.setattr(accumulation, "_result", {"quant": {"date": "2026-11-28"}})
    run(accumulation.startup())
    assert calls == [1]
    monkeypatch.setattr(accumulation, "_result", {"quant": {"date": "2026-11-28", "long": True}})
    run(accumulation.startup())
    monkeypatch.setattr(accumulation, "_result", {"quant": None, "quant_error": "x"})
    run(accumulation.startup())
    assert calls == [1]
