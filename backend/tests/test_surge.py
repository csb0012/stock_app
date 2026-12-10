"""급등주 레이더 (사용자 결정 2026-12-04 — 단기 탭) — 표시 전용. 그날 종가까지로 신호를 찾고, 신호마다 과거 검증 숫자를 붙임"""
import math

import numpy as np
import pandas as pd
import pytest

from tests.conftest import run
from app.services import surge


def _frame(n=300, drift=0.0, seed=0, price=10_000.0, volume=1_000_000.0, last_jump=None, last_vol=None):
    rng = np.random.default_rng(seed)
    c = price * np.cumprod(1 + rng.normal(drift, 0.01, n))
    v = np.full(n, volume)
    if last_jump is not None:
        c[-1] = c[-2] * (1 + last_jump)
    if last_vol is not None:
        v[-1] = last_vol
    idx = pd.bdate_range("2025-01-01", periods=n)
    return pd.DataFrame({"o": c, "h": c * 1.01, "l": c * 0.99, "c": c, "v": v}, index=idx)


def _universe():
    fr = {f"S{i:02d}": _frame(seed=i) for i in range(20)}
    fr["JUMP"] = _frame(seed=99, last_jump=0.20, last_vol=5_000_000)        # 오늘 +20% · 거래량 5배 → 급등·거래량 돌파
    fr["TREND"] = _frame(seed=98, drift=0.004)                             # 꾸준히 올라 52주 고점 근처
    fr["THIN"] = _frame(seed=97, volume=10.0, last_jump=0.25)               # 거래대금이 작아 빠짐
    return fr


def test_compute_finds_signals_and_attaches_past_stats():
    r = surge.compute(_universe(), "KR", {"JUMP": "점프"})
    by = {s["key"]: s for s in r["signals"]}
    assert set(by) == {"near_high", "breakout", "chase"}                    # 테마 목록이 없으면 테마 신호 없음
    chase = [x["symbol"] for x in by["chase"]["items"]]
    assert chase == ["JUMP"] and by["chase"]["items"][0]["name"] == "점프" and by["chase"]["items"][0]["ret1"] == 20.0
    assert "JUMP" in [x["symbol"] for x in by["breakout"]["items"]] and by["breakout"]["items"][0]["vol_x"] == 5.0
    assert "TREND" in [x["symbol"] for x in by["near_high"]["items"]]
    assert "THIN" not in json_syms(r)                                       # 거래대금 하한 미만은 어디에도 없음
    assert by["chase"]["stats"]["mean20"] < 0 and by["near_high"]["stats"]["mean20"] > 0   # 과거 검증 숫자 그대로
    assert r["universe"] == 22 and r["date"] == str(_frame().index[-1].date())
    for s in r["signals"]:                                                  # JSON 으로 보낼 수 있게 NaN/inf 없음
        for x in s["items"]:
            assert all(v is None or (not isinstance(v, float) or math.isfinite(v)) for v in x.values())


def json_syms(r):
    return {x["symbol"] for s in r["signals"] for x in s["items"]} | {x["symbol"] for t in r["themes"] for x in t["leaders"]}


def test_themes_rank_by_20d_and_leaders_are_top_half():
    fr = _universe()
    for i in range(4):
        fr[f"HOT{i}"] = _frame(seed=50 + i, drift=0.01 * (i + 1))
    themes = [{"name": "뜨거운 테마", "symbols": ["HOT0", "HOT1", "HOT2", "HOT3"]},
              {"name": "보통 테마", "symbols": ["S00", "S01", "S02", "S03"]},
              {"name": "작은 테마", "symbols": ["S04", "S05"]}]                # 4종목 미만은 순위에서 뺌
    r = surge.compute(fr, "KR", {}, themes)
    assert [t["name"] for t in r["themes"]] == ["뜨거운 테마", "보통 테마"]
    assert [x["symbol"] for x in r["themes"][0]["leaders"]] == ["HOT3", "HOT2"]
    theme = {s["key"]: s for s in r["signals"]}["theme"]
    assert {"HOT3", "HOT2"} <= {x["symbol"] for x in theme["items"]}


def test_uses_only_data_up_to_last_close_and_skips_halted():
    fr = _universe()
    fr["HALT"] = _frame(seed=7, last_jump=0.3).iloc[:-1]                    # 마지막 날 거래 없음 (거래정지)
    r = surge.compute(fr, "KR", {})
    assert "HALT" not in json_syms(r)
    a = surge.compute({k: v.iloc[:-1] for k, v in _universe().items()}, "KR", {})
    assert "JUMP" not in {x["symbol"] for s in a["signals"] for x in s["items"] if s["key"] == "chase"}   # 오늘 봉이 없으면 오늘 급등도 모름


def test_us_has_no_theme_signal_and_uses_10pct_chase():
    fr = _universe()
    fr["UP12"] = _frame(seed=11, last_jump=0.12, volume=100_000.0)
    r = surge.compute(fr, "US", {})
    by = {s["key"]: s for s in r["signals"]}
    assert "theme" not in by and "UP12" in [x["symbol"] for x in by["chase"]["items"]]


def test_empty_raises():
    with pytest.raises(RuntimeError):
        surge.compute({}, "KR", {})


def test_route(api_client, monkeypatch):
    client, _, _ = api_client

    async def fake(market):
        return {"market": market, "date": "2026-12-03", "universe": 1, "themes": [], "signals": []}
    monkeypatch.setattr(surge, "get", fake)
    assert client.get("/api/stocks/surge?market=US").json()["market"] == "US"
    assert client.get("/api/stocks/surge?market=JP").status_code == 400

    async def boom(market):
        raise RuntimeError("일봉 파일 없음")
    monkeypatch.setattr(surge, "get", boom)
    r = client.get("/api/stocks/surge")
    assert r.status_code == 502 and "일봉 파일 없음" in r.text
