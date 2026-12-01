"""AI 판단 신호 보강 (사용자 요청 2026-12-01 — PER·PBR·ROE·외국인/기관 수급이 AI 판단에 실제로 들어가게):
상승확률 학습 모델의 수급(전날까지·네이버 과거 기록)·가치·수익성 특징값 · 변형 고르기(검증 성적 순) ·
AI 점수 학습형 비중을 오늘 쓰는 신호(백테스트 AI 확률·전 종목 퀀트 과거 기록)로 매기기 · 미래 데이터 미사용"""
import math

import numpy as np
import pandas as pd
import pytest

from app.services import ml_model, flows, flow_history, fundamentals, quant, accumulation
from app.services import paper_engine as pe
from app.services import papertrade
from tests.test_quant import candles, walk


# ---------------- 수급: KIS 우선 + 네이버 과거 ----------------

def test_model_series_merges_kis_over_naver(monkeypatch):
    monkeypatch.setattr(flow_history, "series", lambda s: {"2026-01-02": (10.0, 20.0), "2026-01-05": (30.0, 40.0)})
    monkeypatch.setattr(flows, "_mem", {"005930": {"2026-01-05": {"frgn_qty": 1, "orgn_qty": 2, "prsn_qty": 3},
                                                   "2026-01-06": {"frgn_qty": 5, "orgn_qty": None, "prsn_qty": 0}}})
    s = flows.model_series("005930")
    assert s["2026-01-02"] == {"frgn_qty": 10.0, "orgn_qty": 20.0}          # 네이버만 있는 날
    assert s["2026-01-05"] == {"frgn_qty": 1, "orgn_qty": 2}                # KIS 값이 있으면 KIS
    assert "2026-01-06" not in s                                            # 수량이 빠진 날은 안 씀
    monkeypatch.setattr(flow_history, "series", lambda s: {})
    monkeypatch.setattr(flows, "_mem", {})
    assert flows.model_series("000000") == {}


# ---------------- 특징값: 수급은 전날까지 · 실적은 그날 알려진 것만 ----------------

def _flows(cs, qty):
    return {c["date"][:10]: {"frgn_qty": q, "orgn_qty": -q} for c, q in zip(cs, qty)}


def test_flow_features_use_previous_day_only():
    cs = candles(walk(80, 0, 1))
    base = [1000.0] * 80
    f1 = ml_model.feature_frame(cs, None, flows=_flows(cs, base))
    changed = list(base)
    changed[60] = 99999.0                                    # 60번째 날 수급만 바꿈
    f2 = ml_model.feature_frame(cs, None, flows=_flows(cs, changed))
    for col in ml_model.FLOW:
        assert f1.loc[60, col] == f2.loc[60, col]            # 그날 행은 그날 수급을 안 봄 (저녁에 확정)
    assert f1.loc[61, "frgn1"] != f2.loc[61, "frgn1"]        # 다음 날 행부터 반영
    assert f1.loc[65, "frgn5"] != f2.loc[65, "frgn5"] and f1.loc[66, "frgn5"] == f2.loc[66, "frgn5"]
    assert math.isnan(ml_model.feature_frame(cs, None).loc[60, "frgn1"])   # 기록 없음 → NaN (가짜 값 없음)


def _quarters():
    # 2025년 4개 분기 (EPS 합 1000, BPS 10000) + 2026년 1분기 (5월 15일부터 알려짐)
    q = [{"q": f"2025{m:02d}", "eps": 250.0, "bps": 10000.0, "sales": 1000.0, "op": 100.0} for m in (3, 6, 9, 12)]
    return q + [{"q": "202603", "eps": 2500.0, "bps": 20000.0, "sales": 1000.0, "op": 900.0}]


def test_fund_features_only_known_results(monkeypatch):
    monkeypatch.setattr(fundamentals, "kr_quarters", lambda s: _quarters())
    monkeypatch.setattr(fundamentals, "kr_annual", lambda s: [])
    cs = candles([10000.0] * 120, start="2026-03-02")       # 3월~8월
    f = ml_model.feature_frame(cs, None, fund=ml_model.fund_frame("X", cs))
    before = f[f["date"] == "2026-05-14"].iloc[0]
    after = f[f["date"] == "2026-05-15"].iloc[0]
    # 2025 4분기 실적은 2026-03-31(+90일) 부터 → 그 전엔 3분기까지 4개가 안 됨 → NaN
    assert math.isnan(f[f["date"] == "2026-03-02"].iloc[0]["ep"])
    assert before["ep"] == pytest.approx(1000 / 10000) and before["bp"] == pytest.approx(1.0)
    assert before["roe"] == pytest.approx(0.10)
    # 1분기 실적은 공시 기한(5/15) 뒤에야 반영 — 전날 값이 미래 실적을 안 봄
    assert after["ep"] == pytest.approx(min(0.3, (250 * 3 + 2500) / 10000))
    assert after["roe"] != before["roe"]
    monkeypatch.setattr(fundamentals, "kr_quarters", lambda s: [])
    assert ml_model.fund_frame("X", cs) is None
    assert ml_model.feature_frame(cs, None)["ep"].isna().all()


def test_new_variants_listed():
    assert set(ml_model.KR_VARIANTS) <= set(ml_model.VARIANT_FEATURES)
    assert set(ml_model.FUND) <= set(ml_model.VARIANT_FEATURES["KRFV_base"])
    assert set(ml_model.FLOW) <= set(ml_model.VARIANT_FEATURES["KRFV"])
    assert not set(ml_model.OVERNIGHT) & set(ml_model.VARIANT_FEATURES["KRFV_base"])
    assert all(v in ml_model.PREOPEN for v in ml_model.KR_VARIANTS if set(ml_model.OVERNIGHT) <= set(ml_model.VARIANT_FEATURES[v]))


# ---------------- 변형 고르기: 검증 성적 순 ----------------

def test_best_picks_highest_validated_accuracy():
    cands = {
        "KR_base": {"adopted": True, "walk_forward": {"accuracy": 53.0}},
        "KRF_base": {"stack_usable": True, "stack_eval": {"accuracy": 58.0}, "adopted": False},
        "KRFV_base": {"adopted": False, "stack_usable": False, "walk_forward": {"accuracy": 70.0}},   # 검증 미통과 → 안 씀
    }
    assert ml_model.best(cands) == "KRF_base"
    assert ml_model.best({"A": {"adopted": True, "walk_forward": {"accuracy": 55}},
                          "B": {"adopted": True, "walk_forward": {"accuracy": 55}}}) == "A"   # 같으면 앞의 것
    assert ml_model.best({"A": None, "B": {"adopted": False}}) is None
    # 백테스트 보고 형식도 같은 규칙
    rep = {"KR_base": {"adopted": True, "model": {"accuracy": 52}, "combo_usable": True, "combo": {"accuracy": 54}},
           "KRF_base": {"adopted": True, "model": {"accuracy": 56}, "combo_usable": False, "combo": {}}}
    assert ml_model.best(rep) == "KRF_base"


def _fake_model(features, acc, stack=False):
    n = len(features)
    return {"features": features, "mean": [0.0] * n, "std": [1.0] * n, "intercept": 0.0, "coef": [0.01] * n,
            "adopted": not stack, "walk_forward": {"accuracy": acc}, "stack_usable": stack,
            "stack_eval": {"accuracy": acc}, "stack": {"mean": [0, 0], "std": [1, 1], "intercept": 0, "coef": [1, 0]},
            "n": 1000}


def test_live_predict_uses_best_ready_variant(monkeypatch):
    cs = candles(walk(140, 0, 3), start="2026-01-01")
    idx = ml_model.index_returns(candles(walk(220, 0, 9), start="2025-12-01"))   # 종목 일봉보다 길게
    monkeypatch.setattr(ml_model, "_ctx", {"ts": 1.0, "idx": {t: idx for t in ml_model.IDX_TICKERS.values()}, "error": None})
    monkeypatch.setattr(ml_model, "_us_session_closed", lambda d: False)     # 간밤 미국장 전 → *_base 만
    models = {"KR_base": _fake_model(ml_model.VARIANT_FEATURES["KR_base"], 52.0),
              "KRF_base": _fake_model(ml_model.VARIANT_FEATURES["KRF_base"], 55.0),
              "KRFV_base": _fake_model(ml_model.VARIANT_FEATURES["KRFV_base"], 58.0, stack=True),
              "KRFV": _fake_model(ml_model.VARIANT_FEATURES["KRFV"], 90.0)}          # 간밤 미국장 전이라 못 씀
    monkeypatch.setattr(ml_model, "load", lambda v: models.get(v))
    fl = _flows(cs, [1000.0] * len(cs))
    monkeypatch.setattr(flows, "model_series", lambda s: fl)
    monkeypatch.setattr(fundamentals, "kr_quarters", lambda s: [{"q": f"2025{m:02d}", "eps": 100.0, "bps": 5000.0,
                                                                 "sales": 10.0, "op": 1.0} for m in (3, 6, 9, 12)])
    monkeypatch.setattr(fundamentals, "kr_annual", lambda s: [])
    assert ml_model.live_predict("KR", "005930", cs)["variant"] == "KRFV_base"   # 다 있으면 성적이 가장 좋은 것
    monkeypatch.setattr(fundamentals, "kr_quarters", lambda s: [])
    monkeypatch.setattr(fundamentals, "kr_annual", lambda s: [])
    assert ml_model.live_predict("KR", "005930", cs)["variant"] == "KRF_base"    # 실적 없음 → 수급까지 있는 것
    monkeypatch.setattr(flows, "model_series", lambda s: {})
    assert ml_model.live_predict("KR", "005930", cs)["variant"] == "KR_base"     # 수급도 없음 → 기본


# ---------------- 퀀트 과거 기록 ----------------

def _frames(n_sym=40, n=320, seed=0, tail=None):
    rng = np.random.default_rng(seed)
    out = {}
    for i in range(n_sym):
        c = walk(n, rng.normal(0, 0.002), 500 + i)
        if tail is not None:
            c = c[:tail[0]] + [x * tail[1] for x in c[tail[0]:]]
        out[f"{i:06d}"] = quant.factor_frame(candles(c, start="2025-01-01"), long=True)
    return out


def test_quant_history_shape_and_no_future_data():
    q = quant.build(_frames())
    h = q["history"]
    assert 0 < len(h) <= quant.HIST_SAMPLES and max(h) == q["date"]
    last = h[q["date"]]
    assert all(1 <= v <= 99 for v in last.values()) and len(last) == q["universe"]
    # 290번째 날 뒤 가격을 바꿔도 그 전 날짜의 과거 점수는 같음 (비중은 그날까지 결과가 난 날짜로만)
    a = quant.build(_frames(tail=(290, 1.0)))["history"]
    b = quant.build(_frames(tail=(290, 1.8)))["history"]
    cut = candles([1.0] * 320, start="2025-01-01")[289]["date"]
    early = [d for d in a if d <= cut]
    assert early and all(a[d] == b[d] for d in early)
    assert any(a[d] != b[d] for d in a if d > cut)


def test_quant_history_saved_outside_result(tmp_path, monkeypatch):
    monkeypatch.setattr(accumulation, "_QHIST", tmp_path / "qh.pkl")
    monkeypatch.setattr(accumulation, "_extra", lambda frames: None)
    monkeypatch.setattr(accumulation.stock_master, "get", lambda m, s: {"name": s})
    out = accumulation._quant_sync(_frames(n_sym=25))
    assert "history" not in out["quant"]                  # 화면 응답엔 안 실음
    h = accumulation.quant_history()
    assert h and out["quant"]["date"] in h
    assert accumulation.quant_history() is h               # 파일이 그대로면 다시 안 읽음


# ---------------- AI 점수 학습형 비중: 과거를 오늘 신호로 ----------------

def _feats(days, syms, prob=50, qv=50):
    return {d: {s: {"prob": prob, "quant": qv, "grade": "B", "accum": None, "accum_ok": False, "close": 1.0, "ma50": None}
                for s in syms} for d in days}


def test_align_past_uses_backtest_prob_and_full_quant():
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-01-01", periods=30)]
    syms = [f"S{i}" for i in range(6)]
    feats = _feats(days, syms)
    last = days[-1]
    pp = {(d, s): 60 + i for d in days[:-1] for i, s in enumerate(syms[:5])}          # S5 는 백테스트 기록 없음
    qh = {days[0]: {s: 10 * (i + 1) for i, s in enumerate(syms[:4])}, days[10]: {"S0": 99}}
    out, info = pe.align_past(feats, last, pp, qh)
    assert out[last] is feats[last]                                                   # 오늘 행은 그대로
    assert set(out[days[3]]) == set(syms[:5]) and out[days[3]]["S1"]["prob"] == 61    # 기록 있는 종목만, AI 확률로
    assert out[days[3]]["S1"]["quant"] == 20 and out[days[3]]["S4"]["quant"] is None  # 기록 없는 종목은 퀀트 중립
    assert out[days[12]]["S0"]["quant"] == 99 and out[days[12]]["S1"]["quant"] is None   # 가장 가까운 이전 기록
    assert feats[days[3]]["S1"]["prob"] == 50                                         # 원본은 안 바꿈
    assert info == {"prob": "AI 확률(백테스트)", "quant": "전 종목 퀀트"}
    # 기록 날짜보다 QHIST_GAP 일 넘게 지난 날은 퀀트 없음 (오래된 점수 안 씀)
    far = [d for d in days[:-1] if (pd.Timestamp(d) - pd.Timestamp(days[10])).days > pe.QHIST_GAP]
    assert far and all(r["quant"] is None for r in out[far[0]].values())


def test_align_past_falls_back_when_records_short():
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-01-01", periods=30)]
    feats = _feats(days, [f"S{i}" for i in range(6)])
    few = {(d, "S0"): 70 for d in days}                       # 날짜마다 1종목뿐 → 쓸 수 없음
    out, info = pe.align_past(feats, days[-1], few, {})
    assert out[days[2]]["S0"]["prob"] == 50 and len(out[days[2]]) == 6 and out[days[2]]["S0"]["quant"] == 50
    assert info == {"prob": "규칙 점수 확률", "quant": "후보 종목 가격 요인"}


def test_align_past_changes_learned_weights():
    """과거 '확률'이 결과와 맞던 신호면, 원래(규칙) 확률로는 비중이 안 붙어도 백테스트 AI 확률로는 붙음"""
    days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-01-01", periods=60)]
    syms = [f"S{i}" for i in range(8)]
    feats = _feats(days, syms, prob=50, qv=None)
    labels, pp = {}, {}
    rng = np.random.default_rng(1)
    for k, d in enumerate(days[:-pe.ADAPT_HORIZON - 1]):
        rets = rng.normal(0, 0.03, len(syms))
        for s, r in zip(syms, rets):
            labels[(d, s)] = (days[k + pe.ADAPT_HORIZON], float(r))
            pp[(d, s)] = int(50 + r * 300)                    # AI 확률이 결과와 같은 방향
    last = days[-1]
    plain = pe.adaptive_weights(feats, labels, last)
    af, _ = pe.align_past(feats, last, pp, {})
    aligned = pe.adaptive_weights(af, labels, last)
    assert plain["ic"]["prob"] == 0                           # 규칙 확률이 모두 같아 순위 상관 없음
    assert aligned["ic"]["prob"] > 0.5 and aligned["weights"]["prob"] > pe.WEIGHTS["prob"]


def test_weights_text_shows_basis():
    aw = {"weights": pe.WEIGHTS, "dates": 100, "fallback": False, "ic": {},
          "basis": {"prob": "AI 확률(백테스트)", "quant": "전 종목 퀀트"}}
    assert "과거 채점: AI 확률(백테스트)·전 종목 퀀트" in pe.weights_text(aw)
    assert "과거 채점" not in pe.weights_text({**aw, "basis": None})


def test_full_quant_only_neutralizes_unscored(monkeypatch):
    rows = {"A": {"quant": 80, "grade": "A"}, "B": {"quant": 70, "grade": "B+"}}
    monkeypatch.setattr(accumulation, "result", lambda: {"quant": {"scores": {"A": {"pct": 80}}}})
    papertrade._full_quant_only("KR", rows, {"A": {"quant": 80}})
    assert rows["A"]["quant"] == 80 and rows["B"]["quant"] is None      # 전 종목 점수에 없는 종목 → 중립
    rows = {"B": {"quant": 70, "grade": "B+"}}
    papertrade._full_quant_only("US", rows, {})
    assert rows["B"]["quant"] == 70                                     # 미국은 그대로
    monkeypatch.setattr(accumulation, "result", lambda: None)
    papertrade._full_quant_only("KR", rows, {})
    assert rows["B"]["quant"] == 70                                     # 전 종목 점수가 아직 없으면 그대로


def test_past_probs_reads_backtest_records(monkeypatch):
    """백테스트 기록(walk-forward AI 확률) → {(기준일, 종목): 확률}: 시장·기간·종목으로 거름"""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from sqlalchemy.pool import StaticPool
    from app.core.database import Base
    from app.models.prediction import BacktestLog
    from tests.conftest import run
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(papertrade, "AsyncSessionLocal", Session)

    async def fill():
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
        async with Session() as s:
            for m, sym, d, p in [("KR", "A", "2026-06-01", 61), ("KR", "A", "2026-05-01", 70), ("KR", "B", "2026-04-02", 66),
                                 ("US", "A", "2026-06-01", 40), ("KR", "C", "2026-06-03", 55)]:
                s.add(BacktestLog(market=m, symbol=sym, base_date=d, target_date=d, base_price=1, probability=p))
            await s.commit()
    run(fill())
    got = run(papertrade._past_probs("KR", ["A", "B"] + [f"X{i}" for i in range(900)], "2026-05-15"))
    assert got == {("2026-06-01", "A"): 61}      # 기간 전·다른 시장·대상 밖 종목 제외, 종목이 많아도(나눠 물음) 됨
