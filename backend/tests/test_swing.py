"""장중 급변: 고점 대비 급락·저점 대비 급등 판정 · 반전 · 시장/테마 동반 이유 · 정렬 · 오늘 뉴스만 · API"""
import pytest

from tests.conftest import run
from app.services import swing


def q(sym, prev, open_, high, low, price, tv=None, name=None):
    r = {"symbol": sym, "name": name or sym, "prev_close": prev, "open": open_, "high": high, "low": low, "price": price}
    if tv is not None:
        r["trading_value"] = tv
    return r


IDX_DOWN = {"KOSPI": {"name": "코스피", "prev_close": 100, "open": 101, "high": 103, "low": 96.5, "price": 97},   # 고점 대비 −5.8%
            "KOSDAQ": {"name": "코스닥", "prev_close": 100, "open": 100, "high": 100.5, "low": 99.8, "price": 100}}   # 조용함


def test_measure_and_bad_rows():
    m = swing.measure(q("A", 100, 101, 107, 95.3, 96.7))
    assert m["high_rate"] == 7.0 and m["change_rate"] == -3.3 and m["from_high"] == -9.63 and m["from_low"] == 1.47
    for bad in (q("B", 0, 1, 1, 1, 1), q("C", 100, 100, 90, 95, 92), {"symbol": "D", "price": 10}, q("E", 100, 100, 101, 99, None)):
        assert swing.measure(bad) is None


def test_drop_pop_turn_and_threshold():
    rows = [
        q("HYNIX", 100, 103, 107, 95.3, 96.7, tv=5e12),   # +7% 갔다가 −3.3% → 급락 + 상승→하락 반전
        q("SMALL", 100, 100, 100, 95.5, 96.0, tv=1e9),    # 고점 대비 −4.0% 정확히 → 급락 (경계 포함)
        q("CALM", 100, 100, 103, 99.5, 100.0),            # 고점 대비 −2.9% → 아님
        q("POP", 100, 97, 106, 96, 105.5, tv=2e11),       # 저점 −4% → 지금 +5.5% → 급등 + 하락→상승 반전
        q("RALLY", 100, 101, 122, 100.6, 121.5, tv=1e11),  # 그냥 오른 날: 급등이지만 반전 아님
    ]
    out = swing.compute(rows, IDX_DOWN, "KR")
    d = {x["symbol"]: x for x in out["drops"]}
    p = {x["symbol"]: x for x in out["pops"]}
    assert set(d) == {"HYNIX", "SMALL"} and set(p) == {"POP", "RALLY"} and out["checked"] == 5
    assert d["HYNIX"]["turn"] == "상승→하락 반전" and d["SMALL"]["turn"] is None
    assert p["POP"]["turn"] == "하락→상승 반전" and p["RALLY"]["turn"] is None
    # 거래대금 큰 종목부터 (움직임이 더 작아도 하이닉스가 위)
    assert [x["symbol"] for x in out["drops"]] == ["HYNIX", "SMALL"]
    # 지수도 같은 형식으로 계산
    assert {i["key"]: i["from_high"] for i in out["indices"]}["KOSPI"] == -5.83


def test_both_sides_pick_closer_and_no_trading_value_sorts_by_swing():
    # 고가 +8, 저가 −8, 지금 +1 → 고점 대비 −6.5, 저점 대비 +9.8 → 급등
    out = swing.compute([q("WHIP", 100, 100, 108, 92, 101), q("A", 100, 100, 100, 90, 95), q("B", 100, 100, 100, 80, 90)], {}, "US")
    assert [x["symbol"] for x in out["pops"]] == ["B", "WHIP", "A"]   # 저점 대비 +12.5 · +9.8 · +5.6
    assert out["drops"] == [] and out["indices"] == []
    assert all(x["reasons"] == [] for x in out["pops"])   # 지수 없음 → 시장 이유 없음


def test_reasons_market_and_theme():
    rows = [q(s, 100, 100, 106, 98, 99, tv=1e10) for s in ("S1", "S2", "S3")] + [q("K1", 100, 100, 106, 98, 99)]
    themes = [{"name": "반도체", "symbols": ["S1", "S2", "S3", "Z"]}, {"name": "작은테마", "symbols": ["S1", "S2"]}]
    out = swing.compute(rows, IDX_DOWN, "KR", themes, index_of=lambda s: "KOSDAQ" if s == "K1" else "KOSPI")
    r = {x["symbol"]: x["reasons"] for x in out["drops"]}
    assert "시장 전체가 같이 밀림" in r["S1"][0] and r["S1"][1] == "'반도체' 테마 3종목이 같이 급락"
    assert "코스닥은 고점 대비" in r["K1"][0] and "조용함" in r["K1"][0] and len(r["K1"]) == 1   # 테마 2종목은 동반 아님


def test_josa():
    assert [swing._eun(n) for n in ("코스피", "코스닥", "S&P 500", "나스닥", "다우 30", "ABC")] == ["는", "은", "은", "은", "은", "는"]


def test_today_news_only():
    items = [{"title": "오늘", "date": "2026-12-04", "url": "u", "press": "p", "extra": 1},
             {"title": "어제", "date": "2026-12-03"}, {"title": "날짜 없음"}]
    assert swing.today_news(items, "2026-12-04") == [{"title": "오늘", "url": "u", "press": "p", "date": "2026-12-04"}]
    assert swing.today_news(items, "2026-12-05") == []


def test_build_kr_with_fake_kis(monkeypatch):
    from app.services import kis_api, news

    async def tv():
        return [{"symbol": "000660", "name": "SK하이닉스"}, {"symbol": "005930", "name": "삼성전자"}]

    async def losers():
        raise RuntimeError("순위 실패")   # 실패해도 거래대금 상위로 계속

    async def gainers():
        return [{"symbol": "999999", "name": "급등주"}]

    async def multi(syms):
        data = {"000660": dict(price=1297000, open=1387000, high=1431000, low=1274000, prev_close=1337000, trading_value=5.6e12),
                "005930": dict(price=194700, open=203000, high=210500, low=192000, prev_close=201000, trading_value=3.4e12),
                "999999": dict(price=1210, open=1000, high=1250, low=1000, prev_close=1000, trading_value=1e10)}
        return {s: data[s] for s in syms if s in data}

    async def index(code):
        return {"price": 5375.0, "open": 5619.0, "high": 5682.0, "low": 5326.0, "prev_close": 5518.0}

    async def heads(market, sym):
        if sym == "005930":
            raise RuntimeError("네이버 막힘")
        return [{"title": "오픈AI 매출 부진에 하락 전환", "date": swing.datetime.now(swing._KST).date().isoformat(), "url": "u", "press": "p"},
                {"title": "옛날 기사", "date": "2020-01-01"}], "네이버 증권"
    c = kis_api.kis_client
    monkeypatch.setattr(c, "get_trading_value_kr", tv)
    monkeypatch.setattr(c, "get_losers_kr", losers)
    monkeypatch.setattr(c, "get_gainers_kr", gainers)
    monkeypatch.setattr(c, "get_kr_multi_ohlc", multi)
    monkeypatch.setattr(c, "get_kr_index_ohlc", index)
    monkeypatch.setattr(news, "fetch_headlines", heads)
    out = run(swing._build_kr())
    d = {x["symbol"]: x for x in out["drops"]}
    assert list(d) == ["000660", "005930"] and d["000660"]["turn"] == "상승→하락 반전"
    assert [n["title"] for n in d["000660"]["news"]] == ["오픈AI 매출 부진에 하락 전환"]
    assert d["005930"]["news"] == [] and "네이버 막힘" in d["005930"]["news_error"]
    assert [x["symbol"] for x in out["pops"]] == ["999999"] and out["checked"] == 3
    assert len(out["indices"]) == 2 and out["as_of"]


def test_route_swing(api_client, monkeypatch):
    async def fake(market):
        if market == "US":
            raise RuntimeError("Yahoo 일봉을 못 받음")
        return {"market": "KR", "indices": [], "drops": [], "pops": [], "checked": 0, "rules": {}, "as_of": "x"}
    monkeypatch.setattr(swing, "get", fake)
    client = api_client[0]
    r = client.get("/api/market/swing?market=KR")
    assert r.status_code == 200 and r.json()["market"] == "KR"
    assert client.get("/api/market/swing?market=JP").status_code == 400
    r = client.get("/api/market/swing?market=US")
    assert r.status_code == 502 and "Yahoo" in r.json()["detail"]


@pytest.mark.parametrize("raw,expect", [
    ({"inter_shrn_iscd": "000660", "inter2_prpr": "1297000", "inter2_oprc": "1387000", "inter2_hgpr": "1431000", "inter2_lwpr": "1274000",
      "inter2_prdy_clpr": "1337000", "acml_tr_pbmn": "5647238849000"},
     {"000660": {"price": 1297000, "open": 1387000, "high": 1431000, "low": 1274000, "prev_close": 1337000, "trading_value": 5647238849000}}),
    ({"inter_shrn_iscd": "000001", "inter2_prpr": "0"}, {}),   # 가격 없음 → 뺌
])
def test_kis_multi_ohlc_parse(monkeypatch, raw, expect):
    from app.services import kis_api
    c = kis_api.kis_client

    async def fake_get(path, tr, params):
        assert tr == "FHKST11300006" and params["FID_INPUT_ISCD_1"] == raw["inter_shrn_iscd"]
        return {"output": [raw]}
    monkeypatch.setattr(c, "_get", fake_get)
    assert run(c.get_kr_multi_ohlc([raw["inter_shrn_iscd"]])) == expect
    with pytest.raises(ValueError):
        run(c.get_kr_multi_ohlc([]))


def test_kis_index_ohlc_sign(monkeypatch):
    from app.services import kis_api
    c = kis_api.kis_client

    async def fake_get(path, tr, params):
        return {"output": {"bstp_nmix_prpr": "5375.36", "bstp_nmix_prdy_vrss": "142.91", "prdy_vrss_sign": "5",
                           "bstp_nmix_oprc": "5619.51", "bstp_nmix_hgpr": "5682.55", "bstp_nmix_lwpr": "5326.70"}}
    monkeypatch.setattr(c, "_get", fake_get)
    r = run(c.get_kr_index_ohlc("0001"))
    assert r["prev_close"] == 5518.27 and r["high"] == 5682.55   # 하락인데 부호 없이 와도 전일 종가 = 현재 + 하락폭
