"""미국 상승확률 학습 모델 USC (사용자 요청 2026-12-01 — 미국 학습 모델이 효율이 좋으면 채택):
시장 상황 특징값(VIX·10년 금리·나스닥/러셀 대비·S&P 20일) · 미래 데이터 미사용 · 실시간 변형 고르기 ·
백테스트에서 US·USC 둘 다 학습·채택 판정 · 시장 상황 지수를 못 받아도 나머지는 그대로"""
import math

import numpy as np
import pandas as pd
import pytest

from app.services import ml_model, backtest
from tests.conftest import run
from tests.test_quant import candles, walk


def _hist(n=320, seed=0, start="2025-01-01", skip=()):
    out = {}
    for i, t in enumerate(list(ml_model.IDX_TICKERS.values()) + list(ml_model.CTX_TICKERS.values())):
        if t in skip:
            continue
        base = 20.0 if t == "^VIX" else 4.0 if t == "^TNX" else 5000.0
        out[t] = candles([base * x / 10000 for x in walk(n, 0, seed + i, 0.015)], start=start)
    return out


def test_us_context_columns_and_bounds():
    ctx = ml_model.us_context(_hist())
    assert list(ctx.columns) == ml_model.US_CTX
    last = ctx.iloc[-1]
    assert not last.isna().any()                                          # 60거래일 넘으면 다 있음
    assert not np.isinf(ctx.to_numpy(dtype=float)).any()
    assert ctx["vixz"].iloc[:59].isna().all()                             # 60일 평균 전엔 NaN (가짜 값 없음)
    assert ml_model.us_context(_hist(skip=("^VIX",))) is None             # 지수 하나라도 없으면 None
    assert ml_model.us_context(_hist(n=40)) is None                       # 데이터 부족


def test_us_context_no_future_data():
    h1 = _hist()
    h2 = {t: [dict(c) for c in cs] for t, cs in h1.items()}
    for t in h2:                                                          # 250번째 날 이후 지수를 크게 바꿈
        for c in h2[t][250:]:
            c["close"] *= 3
    a, b = ml_model.us_context(h1), ml_model.us_context(h2)
    pd.testing.assert_frame_equal(a.iloc[:250], b.iloc[:250])             # 그날까지 값은 뒤 데이터와 무관
    assert not a.iloc[250:].equals(b.iloc[250:])


def test_feature_frame_maps_context_by_date():
    h = _hist()
    ctx = ml_model.us_context(h)
    cs = candles(walk(140, 0, 3), start="2025-06-02")
    f = ml_model.feature_frame(cs, None, usctx=ctx)
    row = f.iloc[-1]
    for col in ml_model.US_CTX:
        assert row[col] == pytest.approx(ctx.loc[row["date"], col])
    assert ml_model.feature_frame(cs, None)[ml_model.US_CTX].isna().all().all()   # 없으면 NaN
    assert set(ml_model.US_CTX) <= set(ml_model.VARIANT_FEATURES["USC"])
    assert ml_model.VARIANT_FEATURES["US"] == ml_model.BASE_FEATURES
    assert ml_model.US_VARIANTS == ("US", "USC")


def _fake_model(features, acc, adopted=True):
    n = len(features)
    return {"features": features, "mean": [0.0] * n, "std": [1.0] * n, "intercept": 0.0, "coef": [0.01] * n,
            "adopted": adopted, "walk_forward": {"accuracy": acc}, "stack_usable": False, "stack_eval": {}, "n": 1000}


def test_live_predict_us_uses_context_variant(monkeypatch):
    h = _hist(start="2025-06-02")
    idx = {t: ml_model.index_returns(h[t]) for t in ml_model.IDX_TICKERS.values()}
    cs = candles(walk(140, 0, 5), start="2025-10-01")
    models = {"US": _fake_model(ml_model.VARIANT_FEATURES["US"], 50.0, adopted=False),
              "USC": _fake_model(ml_model.VARIANT_FEATURES["USC"], 52.2)}
    monkeypatch.setattr(ml_model, "load", lambda v: models.get(v))
    monkeypatch.setattr(ml_model, "_ctx", {"ts": 1.0, "idx": idx, "usctx": ml_model.us_context(h), "error": None})
    r = ml_model.live_predict("US", "AAPL", cs)
    assert r["variant"] == "USC" and r["use"] == "model" and 0 < r["prob"] < 1
    models["USC"]["coef"] = [0.0] * len(ml_model.BASE_FEATURES) + [5.0] + [0.0] * (len(ml_model.US_CTX) - 1)   # VIX 가 주된 이유
    d = ml_model.live_predict("US", "AAPL", cs)["drivers"][0]
    assert d["feature"] == "vix" and 5 < float(d["value"]) < 100                  # 로그값이 아니라 실제 VIX 로 표시
    models["USC"]["coef"] = [0.01] * len(ml_model.VARIANT_FEATURES["USC"])
    # 시장 상황 지수를 못 받음 → USC 못 씀 → US 기본 변형(미채택이라 화면은 규칙 점수)
    monkeypatch.setattr(ml_model, "_ctx", {"ts": 1.0, "idx": idx, "usctx": None, "error": "x"})
    r = ml_model.live_predict("US", "AAPL", cs)
    assert r["variant"] == "US" and r["use"] is None
    # USC 가 검증 미통과면 쓰지 않음
    models["USC"]["adopted"] = False
    monkeypatch.setattr(ml_model, "_ctx", {"ts": 1.0, "idx": idx, "usctx": ml_model.us_context(h), "error": None})
    assert ml_model.live_predict("US", "AAPL", cs)["use"] is None


def test_refresh_ctx_keeps_index_when_context_missing(monkeypatch):
    from app.services import quote

    async def full(tickers, period="6mo"):
        assert period == "6mo"
        return _hist(n=130, start="2026-05-01")

    async def no_ctx(tickers, period="6mo"):
        return _hist(n=130, start="2026-05-01", skip=tuple(ml_model.CTX_TICKERS.values()))

    async def kr_index(code):
        raise RuntimeError("KIS 없음")
    from app.services.kis_api import kis_client
    monkeypatch.setattr(kis_client, "get_kr_index", kr_index)
    monkeypatch.setattr(ml_model, "_ctx", {"ts": 0.0, "idx": {}, "error": None})
    monkeypatch.setattr(quote, "batch_yf_history", full)
    run(ml_model.refresh_ctx())
    assert set(ml_model._ctx["idx"]) == set(ml_model.IDX_TICKERS.values()) and ml_model._ctx["usctx"] is not None
    assert ml_model._ctx["error"] is None
    monkeypatch.setattr(quote, "batch_yf_history", no_ctx)
    run(ml_model.refresh_ctx())
    assert set(ml_model._ctx["idx"]) == set(ml_model.IDX_TICKERS.values())   # 지수 특징은 그대로
    assert ml_model._ctx["usctx"] is None and "USC" in ml_model._ctx["error"]


def _stage_inputs(n_sym=5, n=700):
    h = _hist(n=n + 40, start="2023-06-01")
    idx = {t: ml_model.index_returns(h[t]) for t in ml_model.IDX_TICKERS.values()}
    stocks, data = [], {}
    for i in range(n_sym):
        cs = candles(walk(n, 0.0003, 100 + i), start="2023-08-01")
        sym = f"S{i}"
        stocks.append({"market": "US", "symbol": sym, "name": sym})
        rules = {c["date"][:10]: (ti, {"probability": 50}) for ti, c in enumerate(cs) if ti > 0}
        data[("US", sym)] = {"candles": cs, "rules": rules}
    cutoff = candles([1] * n, start="2023-08-01")[n - 200]["date"]
    return stocks, data, idx, h, cutoff


def test_model_stage_trains_both_us_variants(monkeypatch):
    saved = {}
    monkeypatch.setattr(ml_model, "save", lambda m: saved.__setitem__(m["variant"], m))
    monkeypatch.setattr(backtest, "_closed", lambda market, d: True)
    stocks, data, idx, h, cutoff = _stage_inputs()
    out = backtest._model_stage(stocks, data, idx, cutoff, ml_model.us_context(h))
    assert {"US", "USC"} <= set(out["report"]) and {"US", "USC"} <= set(saved)
    assert saved["USC"]["features"] == ml_model.VARIANT_FEATURES["USC"]
    assert any("USC" in v for v in out["probs"].values())
    rep = out["report"]["USC"]
    assert rep["model"]["n"] > 0 and rep["adopted"] == saved["USC"]["adopted"]   # 채택 판정은 기존 기준(adoption) 그대로
    # 시장 상황이 없으면 USC 는 학습 데이터가 없어 저장 안 됨, US 는 그대로
    saved.clear()
    out = backtest._model_stage(stocks, data, idx, cutoff, None)
    assert "US" in saved and "USC" not in saved


def test_backtest_universe_list_has_training_extra():
    assert len(backtest.US_TRAIN_EXTRA) >= 70 and len(set(backtest.US_TRAIN_EXTRA)) == len(backtest.US_TRAIN_EXTRA)
    assert all(s.isupper() and " " not in s for s in backtest.US_TRAIN_EXTRA)
