"""과거 예측 백테스트 — 최근 1년(365일) 동안 매 거래일마다 "그날까지의 일봉만 보고" 다음 거래일을 예측해 채점

예) 대상일 11/19 → 11/18 종가까지의 일봉(최근 130개)으로 지표·확률 계산 → 11/19 실제 등락과 비교.
대상일 이후 데이터는 절대 쓰지 않는다 (미래 정보 누설 방지).

- 결과는 prediction_backtest 테이블(stock_app.db)에 저장 → 이미 계산한 날짜는 다시 계산하지 않음 (증분)
- 대상 종목: AI 추천 후보(국내 장기·미국 장기·미국 단기) + 관심종목 + 투자종목
- 뉴스·FRED·Finnhub·DART 는 과거 시점 기록이 없어 빼고, 가격·거래량·지수 데이터만 사용
- 방식 두 가지를 같이 계산해 비교: 규칙 점수(analysis.predict_next_day) / 학습 모델(ml_model, walk-forward)
  → 학습 모델이 규칙보다 적중률이 높을 때만 '채택'되어 실제 화면에 쓰임
- 서버 시작 후, 그리고 하루 한 번(30분 채점 주기에 확인) 자동 실행. 예측 검증 화면의 버튼으로도 실행
"""
import asyncio
import json

import numpy as np
import pandas as pd
from datetime import date, datetime

from sqlalchemy import delete, select

from app.core.database import AsyncSessionLocal
from app.models.prediction import BacktestLog
from app.models.watchlist import WatchlistItem
from app.models.portfolio import PortfolioItem
from app.services import stock_master
from app.services.kis_api import KISRateLimitError, kis_client
from app.services import ml_model
from app.services.analysis import calc_technical_indicators, predict_next_day
from app.services.market_calendar import market_today, is_market_open, _after_close

RETRY_WAITS = (10, 30, 60)  # 초당 호출 제한으로 실패한 종목만 이만큼 기다렸다가 다시 계산 (초)
DAYS = 365       # 대상일 기준 최근 1년 (달력 기준). 예전 90일 → 표본을 늘려 채택 판정·적중률을 더 믿을 수 있게
WINDOW = 130     # 예측에 쓰는 일봉 개수 (실시간 AI 추천과 같음)
KR_COUNT = 800   # 백테스트 1년 + 그 앞 학습용 약 2년 (KIS 100개씩 8~10회 호출)
SAVE_CHUNK = 300  # 백테스트 기록을 이만큼씩 나눠 저장 (한 번에 저장하면 그동안 DB 가 잠김)
US_PERIOD = "5y"  # yfinance 는 3y 가 없어 5y (학습은 대상일 전 2년만 씀 — ml_model.TRAIN_DAYS)
# 미국 학습 모델용으로 더 넣는 대형주 (2026-12-01) — AI 추천 후보 35종목만으로는 표본이 작고 급등주 위주라 학습이 안 됨.
# 112종목으로 넓혀 시장 상황 변형(USC)이 검증을 통과함. 일봉은 Yahoo 한 번에 받음 (KIS 호출 없음)
US_TRAIN_EXTRA = (
    "ORCL CRM ADBE CSCO INTC QCOM TXN IBM AMAT MU LRCX KLAC NOW INTU UBER SHOP PANW CRWD BAC WFC GS MS C SCHW AXP MA "
    "PYPL BLK UNH PFE TMO ABT DHR BMY AMGN GILD ISRG CVS PEP MCD NKE SBUX LOW TGT DIS CMCSA T VZ CVX COP SLB CAT DE "
    "BA GE HON UPS RTX LMT UNP NEE DUK SO LIN MMM F GM MRNA SNOW NET DDOG ZS MDB HOOD ARM ANET MRVL").split()

_lock = asyncio.Lock()
_status = {
    "running": False, "done": 0, "total": 0, "current": None, "added": 0,
    "started_at": None, "finished_at": None, "last_run_date": None, "errors": [], "retry_wait": None,
    "phase": None, "model_report": None, "days": DAYS,
}


def status() -> dict:
    return dict(_status)


def _closed(market: str, d: str) -> bool:
    """그 날짜 일봉이 확정됐는지 (오늘 장중이면 아직 미확정)"""
    today = market_today(market).isoformat()
    if d < today:
        return True
    return d == today and not is_market_open(market) and _after_close(market)


async def _universe() -> list:
    from app.api.routes.stocks import KR_LONGTERM, US_LONGTERM, US_SHORTTERM_EXTRA  # 순환 import 방지
    seen, out = set(), []

    def add(market, symbol, name):
        if (market, symbol) in seen:
            return
        seen.add((market, symbol))
        out.append({"market": market, "symbol": symbol, "name": name})

    for c in KR_LONGTERM + US_LONGTERM + US_SHORTTERM_EXTRA:
        m = stock_master.get(c["market"], c["symbol"]) or {}
        add(c["market"], c["symbol"], m.get("name") or c["name"])
    for s in US_TRAIN_EXTRA:
        add("US", s, (stock_master.get("US", s) or {}).get("name") or s)
    async with AsyncSessionLocal() as db:
        for model in (WatchlistItem, PortfolioItem):
            for r in (await db.execute(select(model))).scalars().all():
                add(r.market, r.symbol, r.name)
    return out


def _rule_preds(stock: dict, candles: list, cutoff: str, saved: dict | None = None) -> dict:
    """CPU 작업 (스레드): 대상일마다 전날까지의 일봉 130개로 규칙 점수 예측 → {대상일: (ti, 예측)}
    saved: 이미 DB 에 저장된 대상일 → 규칙 확률. 다시 계산하지 않고 그 값을 씀 (1년치 매일 재계산 방지 —
    규칙 점수는 그 전날까지의 일봉만으로 정해지므로 저장값과 같음)"""
    out = {}
    saved = saved or {}
    for ti in range(1, len(candles)):
        t = candles[ti]["date"][:10]
        if t < cutoff or not _closed(stock["market"], t):
            continue
        if t in saved:
            out[t] = (ti, {"probability": saved[t], "saved": True})
            continue
        hist = candles[max(0, ti - WINDOW):ti]  # 대상일 전날까지만
        if len(hist) < 30:
            continue
        out[t] = (ti, predict_next_day(hist, calc_technical_indicators(hist)))  # 뉴스·외부데이터 없음
    return out


def _model_stage(stocks: list, data: dict, idx: dict, cutoff: str, usctx: pd.DataFrame | None = None) -> dict:
    """CPU 작업 (스레드): 시장별로 특징값을 모아 walk-forward 로 학습·예측, 규칙과 적중률 비교 후 최종 모델 저장
    usctx: 미국 시장 상황 (ml_model.us_context) — 없으면 USC 변형은 학습 데이터가 없어 저장 안 됨

    반환: {(market, symbol, 대상일): {"KR_base"/"KR"/"US"/"USC": 확률}} 와 시장별 성적
    """
    from app.services.prediction_log import index_key
    from app.services import flows as flow_store
    frames = {"KR": [], "US": []}
    for st in stocks:
        d = data.get((st["market"], st["symbol"]))
        if not d:
            continue
        own = idx.get(ml_model.IDX_TICKERS[index_key(st["market"], st["symbol"])])
        spx = idx.get(ml_model.IDX_TICKERS["US"]) if st["market"] == "KR" else None
        ndx = idx.get(ml_model.IDX_TICKERS["NDX"]) if st["market"] == "KR" else None
        kr = st["market"] == "KR"
        fl = flow_store.model_series(st["symbol"]) if kr else None          # KIS + 네이버 과거 수급
        fd = ml_model.fund_frame(st["symbol"], d["candles"]) if kr else None   # 그날 알려진 실적
        s = ml_model.samples(d["candles"], ml_model.feature_frame(d["candles"], own, spx, ndx, fl, fd,
                                                                   None if kr else usctx))
        s = s[s["target_date"].map(lambda t: _closed(st["market"], t))]
        s["market"], s["symbol"] = st["market"], st["symbol"]
        # 같은 날짜의 규칙 점수 확률 (채택 비교용)
        s["rule_p"] = s["target_date"].map(lambda t: d["rules"][t][1]["probability"] / 100 if t in d["rules"] else None)
        frames[st["market"]].append(s)

    probs: dict = {}
    report: dict = {}
    for market, variants in (("KR", ml_model.KR_VARIANTS), ("US", ml_model.US_VARIANTS)):
        if not frames[market]:
            continue
        df = pd.concat(frames[market], ignore_index=True)
        for v in variants:
            feats = ml_model.VARIANT_FEATURES[v]
            wf = ml_model.walk_forward(df, feats, cutoff)
            test = df.loc[wf.dropna().index]
            test = test[test["rule_p"].notna()].copy()
            test["rule_p"] = test["rule_p"].astype(float)
            m_acc = ml_model._acc(wf.loc[test.index], test["change"])
            r_acc = ml_model._acc(test["rule_p"], test["change"])
            # 모델 + 규칙 결합·보정 (앞 구간으로 결합 → 다음 구간 예측)
            combo, stack, s_acc = ml_model.stack_fit(test, wf)
            final = ml_model.train_final(df, v, m_acc, r_acc, stack, s_acc)
            if final:
                ml_model.save(final)
            report[v] = {"model": m_acc, "rules": r_acc, "combo": s_acc, "adopted": bool(final and final["adopted"]),
                         "combo_usable": bool(final and final["stack_usable"]), "trained": bool(final)}
            for i, p in wf.dropna().items():
                r = df.loc[i]
                d = probs.setdefault((market, r["symbol"], r["target_date"]), {})
                d[v] = float(p)
                if i in combo.index and not np.isnan(combo.loc[i]):
                    d[v + "_combo"] = float(combo.loc[i])
    return {"probs": probs, "report": report}


async def run(force: bool = False) -> dict:
    """백테스트 실행 (이미 실행 중이면 상태만 반환). force=True 면 기존 기록을 지우고 다시 계산"""
    if _lock.locked():
        return status()
    async with _lock:
        _status.update(running=True, done=0, total=0, current=None, added=0, errors=[], retry_wait=None,
                       phase=None, started_at=datetime.now().isoformat(timespec="seconds"), finished_at=None)
        try:
            await _run(force)
            _status["last_run_date"] = date.today().isoformat()
            # 예측 검증 결과로 지표 비중 조정 (덜 맞은 지표 비중 축소 — 검증을 통과할 때만 실시간에 씀) — factor_weights.py
            _status["phase"] = "지표 비중 검증 중"
            try:
                from app.services import factor_weights
                await factor_weights.recompute()
            except Exception as e:   # 부가 기능 — 실패해도 백테스트 결과는 그대로
                _status["errors"].append(f"지표 비중 계산 실패: {e}")
        except Exception as e:
            _status["errors"].append(f"백테스트 실패: {e}")
            print(f"[backtest] 실패: {e}")
        finally:
            _status.update(running=False, current=None, phase=None,
                           finished_at=datetime.now().isoformat(timespec="seconds"))
    return status()


async def _fetch_all(stocks: list, us_hist: dict) -> dict:
    """종목별 일봉 (국내는 KIS 약 2년치 — 초당 호출 제한으로 실패한 종목은 기다렸다가 그 종목만 다시)"""
    data: dict = {}

    async def one(st: dict):
        _status["current"] = st["name"] or st["symbol"]
        if st["market"] == "KR":
            # 캐시(kr_chart)를 거치지 않음 — 2년치가 캐시에 남으면 다른 화면 응답이 커짐
            candles = (await kis_client.get_kr_chart(st["symbol"], KR_COUNT))["candles"]
        else:
            candles = us_hist.get(st["symbol"], [])
        if len(candles) < 80:
            raise ValueError(f"일봉 {len(candles)}개 — 데이터 부족")
        data[(st["market"], st["symbol"])] = {"candles": candles}

    def fail(st: dict, e: Exception):
        _status["errors"].append(f"{st['name'] or st['symbol']}({st['symbol']}): {e}")
        print(f"[backtest] {st['symbol']} 실패: {e}")

    retry = []
    for st in stocks:
        try:
            await one(st)
            _status["done"] += 1
        except KISRateLimitError:
            retry.append(st)  # 나중에 이 종목만 다시
        except Exception as e:
            fail(st, e)
            _status["done"] += 1

    # 초당 호출 제한으로 실패한 종목: 호출이 풀릴 때까지 기다렸다가 그 종목만 다시
    for n, wait in enumerate(RETRY_WAITS):
        if not retry:
            break
        names = ", ".join(s["name"] or s["symbol"] for s in retry[:3]) + (" 외" if len(retry) > 3 else "")
        _status["retry_wait"] = {"seconds": wait, "count": len(retry), "names": names, "round": n + 1}
        _status["current"] = f"초당 호출 제한 — {wait}초 후 {len(retry)}종목 다시 받기 ({names})"
        print(f"[backtest] {_status['current']}")
        await asyncio.sleep(wait)
        _status["retry_wait"] = None
        pending, retry = retry, []
        for st in pending:
            try:
                await one(st)
                _status["done"] += 1
            except KISRateLimitError as e:
                if n == len(RETRY_WAITS) - 1:
                    fail(st, e)
                    _status["done"] += 1
                else:
                    retry.append(st)
            except Exception as e:
                fail(st, e)
                _status["done"] += 1
    return data


async def _run(force: bool):
    # 순환 import 방지
    from app.services.quote import batch_yf_history
    from app.services.prediction_log import index_change_fn

    cutoff = date.fromordinal(date.today().toordinal() - DAYS).isoformat()
    stocks = await _universe()
    _status["total"] = len(stocks)

    async with AsyncSessionLocal() as db:
        # 학습 모델 도입 전 기록(method 없음)은 비교 정보가 없으므로 지우고 다시 계산
        q = delete(BacktestLog) if force else delete(BacktestLog).where(
            BacktestLog.method.is_(None) | (BacktestLog.combo_probability.is_(None) & BacktestLog.model_probability.isnot(None)))
        await db.execute(q)
        await db.commit()
        saved_rules: dict = {}
        existing = set()
        for m, s, t, rp in (await db.execute(select(BacktestLog.market, BacktestLog.symbol, BacktestLog.target_date,
                                                     BacktestLog.rule_probability))).all():
            existing.add((m, s, t))
            if rp is not None:
                saved_rules.setdefault((m, s), {})[t] = rp

    _status["phase"] = "일봉 받는 중"
    idx_hist = await batch_yf_history(list(ml_model.IDX_TICKERS.values()) + list(ml_model.CTX_TICKERS.values()), US_PERIOD)
    for t in ml_model.IDX_TICKERS.values():
        if len(idx_hist.get(t) or []) < 100:
            raise RuntimeError(f"지수 {t} 일봉 {len(idx_hist.get(t) or [])}개 — yfinance 조회 실패 (학습 모델에 필요)")
    usctx = ml_model.us_context(idx_hist)
    if usctx is None:   # 부가 변형 — 없으면 USC 만 빠지고 나머지는 그대로
        _status["errors"].append("미국 시장 상황(VIX·금리·러셀) 일봉 조회 실패 — USC 모델 학습 건너뜀")
    idx = {t: ml_model.index_returns(idx_hist[t]) for t in ml_model.IDX_TICKERS.values()}
    idx_change = index_change_fn(idx_hist)
    us_syms = [s["symbol"] for s in stocks if s["market"] == "US"]
    us_hist = await batch_yf_history(us_syms, US_PERIOD) if us_syms else {}
    data = await _fetch_all(stocks, us_hist)

    # 국내 수급(외국인·기관): KIS 는 최근 30일만 줘서 매번 받아 DB 에 쌓음 (실패해도 수급 없는 모델로 진행)
    _status["phase"] = "외국인·기관 수급 받는 중"
    from app.services import flows as flow_store
    await flow_store.collect([s["symbol"] for s in stocks if s["market"] == "KR" and (s["market"], s["symbol"]) in data])

    _status["phase"] = "규칙 점수 계산 중"
    for st in stocks:
        d = data.get((st["market"], st["symbol"]))
        if d:
            _status["current"] = st["name"] or st["symbol"]
            d["rules"] = await asyncio.to_thread(_rule_preds, st, d["candles"], cutoff,
                                                 saved_rules.get((st["market"], st["symbol"])))

    _status["phase"] = "학습 모델 walk-forward 검증 중"
    _status["current"] = "학습·검증"
    stage = await asyncio.to_thread(_model_stage, stocks, data, idx, cutoff, usctx)
    probs, report = stage["probs"], stage["report"]
    _status["model_report"] = report

    _status["phase"] = "저장 중"
    await _save(stocks, data, probs, report, existing, idx_change)


async def _save(stocks: list, data: dict, probs: dict, report: dict, existing: set, idx_change):
    """새 날짜의 백테스트 기록 저장 (SAVE_CHUNK 건씩 나눠 commit)"""
    from app.services.prediction_log import grade  # 순환 import 방지
    adopted = {v: r["adopted"] for v, r in report.items()}
    combo_ok = {v: r["combo_usable"] for v, r in report.items()}
    async with AsyncSessionLocal() as db:
        pending = 0
        for st in stocks:
            d = data.get((st["market"], st["symbol"]))
            if not d:
                continue
            for t, (ti, p) in d["rules"].items():
                key = (st["market"], st["symbol"], t)
                if key in existing:
                    continue
                mp = probs.get(key, {})
                rule_p = int(p["probability"])
                # 화면에 보일 확률: 실시간과 같은 규칙 — 검증 통과한 변형 중 판정 적중률이 가장 높은 것(이 날 예측이 있는 것만),
                # 그 변형은 결합(검증 통과) → 학습 모델(엄격한 채택) 순. 없으면 규칙 점수
                # (국내는 장 시작 전 자동 갱신 기준이라 간밤 미국장 변형도 후보)
                order = ml_model.KR_VARIANTS if st["market"] == "KR" else ml_model.US_VARIANTS
                v = ml_model.best({v: report[v] for v in order if v in report and (
                    (combo_ok.get(v) and v + "_combo" in mp) or (adopted.get(v) and v in mp))})
                main_v, shown_p = None, rule_p
                if v and combo_ok.get(v) and v + "_combo" in mp:
                    main_v, shown_p = v + "_combo", round(mp[v + "_combo"] * 100)
                elif v and v in mp:
                    main_v, shown_p = v, round(mp[v] * 100)
                use_model = main_v is not None
                base_v = "KR_base" if st["market"] == "KR" else "US"
                model_p = round(mp[base_v] * 100) if base_v in mp else None
                pct = lambda k: round(mp[k] * 100) if k in mp else None  # noqa: E731
                log = BacktestLog(
                    market=st["market"], symbol=st["symbol"], name=st["name"], sources="백테스트",
                    base_date=d["candles"][ti - 1]["date"][:10], target_date=t,
                    base_price=float(d["candles"][ti - 1]["close"]),
                    probability=shown_p,
                    method=(f"combo:{main_v[:-6]}" if main_v and main_v.endswith("_combo") else
                            f"model:{main_v}" if use_model else "rules"),
                    rule_probability=rule_p, model_probability=model_p,
                    preopen_probability=pct("KR"),
                    combo_probability=pct(base_v + "_combo"),
                    preopen_combo_probability=pct("KR_combo"),
                    signal=p.get("signal"),
                    summary=(f"학습 모델({main_v}) {shown_p}% · 지표 점수 {rule_p}% — {p.get('summary')}" if use_model
                             else p.get("summary")),
                    factors=json.dumps(p.get("factors", []), ensure_ascii=False),
                )
                grade(log, d["candles"], ti, idx_change)
                db.add(log)
                _status["added"] += 1
                pending += 1
                if pending >= SAVE_CHUNK:
                    # 1년치(1만 건 이상)를 한 번에 저장하면 그동안 DB 가 잠겨 다른 저장(모의투자·로그인 기록 등)이
                    # 'database is locked' 로 실패함 → 나눠서 저장하고 그 사이 다른 작업에 차례를 줌
                    await db.commit()
                    pending = 0
                    await asyncio.sleep(0)
        await db.commit()


def due() -> bool:
    """오늘 아직 안 돌았으면 True"""
    return not _status["running"] and _status["last_run_date"] != date.today().isoformat()
