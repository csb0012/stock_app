"""AI 모의투자·KIS 모의투자 판단(papertrade.analyze_live)에 각 메뉴의 신호가 실제로 들어가는지 — 기능 점검 (2026-12-01)

메뉴 → 판단에 들어가는 방식
  AI 추천 상승확률 → 행의 prob (analyze_candles 확률로 덮어씀) · AI 점수
  퀀트 점수        → 전 종목 퀀트 백분위로 덮어씀 (점수 없는 종목은 중립) · 상위 10 후보
  매집 탐지        → 매집 점수·제외 여부로 덮어씀 · 상위 10 후보
  가치주 찾기·쌍끌이 → 후보 + 이유(tags) — 점수는 안 바꿈
  개인만 순매수     → 과거 검증 통과 때만 감점
  투자 대가(미국)   → 이유(tags) 항상, 후보는 검증 통과 때만
"""
import datetime as dt

import pytest

from tests.conftest import run
from tests.test_papertrade import _recent_universe, series
from app.services import paper_engine as pe


def _setup(monkeypatch, syms):
    from app.services import papertrade, quote
    base = _recent_universe(len(syms), 320)
    data = {s: v for s, v in zip(syms, base.values())}

    async def fetch_stocks(market, items, kr_count, us_period, progress=None):
        return {i["symbol"]: {"name": i.get("name") or i["symbol"], "candles": [dict(c) for c in data[i["symbol"]]["candles"]]}
                for i in items if i["symbol"] in data}, []

    async def fetch_index(market, period):
        return series(320, 99, 0.0003, start=dt.date.today() - dt.timedelta(days=450))
    monkeypatch.setattr(papertrade, "fetch_stocks", fetch_stocks)
    monkeypatch.setattr(papertrade, "fetch_index", fetch_index)
    monkeypatch.setattr(quote, "analyze_candles", lambda market, candles, *a: {"prediction": {"probability": 63}})
    return papertrade


def test_kr_decision_gets_every_menu_signal(api_client, monkeypatch):
    client, Session, user = api_client
    from app.services import accumulation, signals
    syms = ["B1", "Q1", "A1", "V1", "D1", "N1"]
    papertrade = _setup(monkeypatch, syms)
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "B1", "name": "기본"}, {"symbol": "N1", "name": "퀀트없음"}])
    monkeypatch.setattr(accumulation, "result", lambda: {
        "candidates": [{"symbol": "A1", "name": "매집"}],
        "scores": {"A1": 72, "B1": 30},
        "quant": {"top": [{"symbol": "Q1", "name": "퀀트"}],
                  "scores": {s: {"pct": p, "grade": "A"} for s, p in (("Q1", 95), ("B1", 40), ("A1", 60), ("V1", 70), ("D1", 55))}}})
    monkeypatch.setattr(signals, "live_candidates", lambda market, us=None: {
        "items": [{"symbol": "V1", "name": "가치"}, {"symbol": "D1", "name": "쌍끌이"}],
        "tags": {"V1": ["가치주(고수익 저평가)"], "D1": ["쌍끌이 3일"]}, "penalty": {"D1": (5, "개인만 순매수 −5점(과거 검증)")}, "notes": []})
    a = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False})))
    rows = a["rows"]
    assert set(rows) == set(syms)                                              # 기본·퀀트 상위·매집 상위·가치주·쌍끌이 후보 모두
    assert all(r["prob"] == 63 for r in rows.values())                         # AI 추천 확률
    assert rows["Q1"]["quant"] == 95 and rows["B1"]["quant"] == 40             # 전 종목 퀀트 백분위
    assert rows["N1"]["quant"] is None                                         # 전 종목 퀀트 점수 없는 종목 = 중립
    assert rows["A1"]["accum"] == 72 and rows["A1"]["accum_ok"] is True        # 매집 후보(제외 기준 통과)
    assert rows["B1"]["accum"] == 30 and rows["B1"]["accum_ok"] is False       # 매집 점수는 있지만 후보 아님 → 가산 없음
    assert rows["V1"]["tags"] == ["가치주(고수익 저평가)"]
    assert "쌍끌이 3일" in rows["D1"]["tags"] and "개인만 순매수 −5점(과거 검증)" in rows["D1"]["tags"]
    # 점수 = 고정 비중 AI 점수 (감점 반영) — 퀀트 높은 종목이 실제로 점수가 높음
    assert rows["Q1"]["score"] == pe.ai_score(63, 95, rows["Q1"]["accum"], rows["Q1"]["accum_ok"])
    assert rows["D1"]["score"] == pe.ai_score(63, 55, rows["D1"]["accum"], rows["D1"]["accum_ok"]) - 5
    assert rows["Q1"]["score"] > rows["B1"]["score"]


def test_us_decision_guru_candidates_only_when_validated(api_client, monkeypatch):
    client, Session, user = api_client
    from app.services import gurus, signals
    syms = ["AAA", "GURU", "VAL"]
    papertrade = _setup(monkeypatch, syms)
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "AAA", "name": "기본"}])

    async def us_value():
        return [{"symbol": "VAL", "name": "가치", "why": ["고수익 저평가"]}]
    monkeypatch.setattr(signals, "us_value_candidates", us_value)
    stock = {"ticker": "GURU", "name": "대가", "n_buyers": 2, "n_holders": 3, "buyers": [{"name": "버핏"}], "recent": []}
    res = {"stocks": {"GURU": stock}, "validation_ai": {"validated": False, "avg_excess": -1.0}}
    monkeypatch.setattr(gurus, "result", lambda: res)
    a = run(papertrade.analyze_live("US", user.id, {}, pe.clean_params({"adaptive": False})))
    assert set(a["rows"]) == {"AAA", "VAL"} and a["rows"]["VAL"]["tags"] == ["가치주(고수익 저평가)"]   # 검증 미달 → 대가 종목은 후보 아님
    res["validation_ai"] = {"validated": True}
    b = run(papertrade.analyze_live("US", user.id, {}, pe.clean_params({"adaptive": False})))
    assert "GURU" in b["rows"] and b["rows"]["GURU"]["tags"][0].startswith("대가 매수(버핏")
    assert b["rows"]["GURU"]["score"] == pe.ai_score(63, b["rows"]["GURU"]["quant"], b["rows"]["GURU"]["accum"],
                                                     b["rows"]["GURU"]["accum_ok"])          # 대가 신호는 점수에 안 더함(이유만)


def test_failed_signal_source_does_not_block_decision(api_client, monkeypatch):
    """가치주·쌍끌이 후보를 못 만들어도 판단은 그대로 (부가 기능 실패는 주 판단을 막지 않음)"""
    client, Session, user = api_client
    from app.services import accumulation, signals
    papertrade = _setup(monkeypatch, ["B1", "B2"])
    monkeypatch.setattr(papertrade, "base_universe", lambda m: [{"symbol": "B1", "name": "가"}, {"symbol": "B2", "name": "나"}])
    monkeypatch.setattr(accumulation, "result", lambda: None)

    def boom(*a, **k):
        raise RuntimeError("후보 계산 실패")
    monkeypatch.setattr(signals, "live_candidates", boom)
    a = run(papertrade.analyze_live("KR", user.id, {}, pe.clean_params({"adaptive": False})))
    assert set(a["rows"]) == {"B1", "B2"} and all("tags" not in r for r in a["rows"].values())
