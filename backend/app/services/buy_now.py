"""매수 추천 (사용자 요청 2026-12-16): KIS 모의투자 장중 AI 판단을 모의투자 밖으로 — 누구나 보는 '지금 살 만한 종목 + 적정가'.

판단은 새로 만들지 않고 **AI 모의투자·KIS 와 같은 함수**(`papertrade.analyze_live`)를 그대로 쓴다:
- 장중: `intraday=True` — 오늘 미완성 봉을 '지금 가격으로 마감한다면'으로 넣어 판단 (거래량 하루치 환산), INTERVAL_MIN 분마다
- 장 밖: 확정된 마지막 종가로 판단 (장 마감 AFTER_CLOSE_MIN 분 뒤 하루 한 번 + 결과가 없을 때) → '다음 장에 살 후보'

두 목록:
1. picks — 운용 방식 기본값(국내 반반(장기) · 미국 지수 ETF 보유 — 과거 검증으로 고른 방식)으로 빈 계좌가 지금 산다면 사는 종목 (`pe.decide`).
   KIS 모의투자 자동 매매가 실제로 사는 기준과 같음.
2. short — 단기 AI 점수(상승확률 45 + 퀀트 35 + 매집 20) 매수 조건 통과 종목 ('AI 종목 매매' 방식 기준). **참고용**:
   이 방식으로 사고판 과거 시뮬레이션은 지수 보유보다 못했음 (docs/ai-decision.md 운용 방식 표).
각 종목: 지금 상태(지금 매수 / 적정가 지정가 / 쫓지 않음 / 급락 지켜보기) + 추천 매입가(analysis._buy_zone) + 손절·목표(그 방식의 규칙).
장중 목록은 두 번 연속 통과해야 '확인됨' (KIS 장중 제안과 같은 생각 — 잠깐 튄 가격 하나로 추천하지 않게).
판단 점수·매매 규칙은 바꾸지 않음 → AI 모의투자·KIS 판단 반영: 안 함 (같은 판단을 보여 주기만).
"""
import asyncio
import time
from datetime import datetime

from app.core.bg import spawn
from app.services import paper_engine as pe
from app.services.market_calendar import _TZ, is_trading_day, session_hours

MARKETS = ("KR", "US")
INTERVAL_MIN = 10           # 장중 판단 간격 (분) — KIS 장중 판단(5분)보다 길게: 화면용이라 KIS 호출을 아낌
AFTER_CLOSE_MIN = 15        # 장 마감 몇 분 뒤 종가 판단
CONFIRM_GAP = 2.5           # 연속 통과로 볼 간격 = INTERVAL_MIN × 이 값 안
MANUAL_GAP_SEC = 120        # '지금 다시 판단' 버튼 최소 간격
CHASE_PCT = 3.0             # 오늘 이만큼(%) 넘게 오르면 쫓아가서 사지 않음 / ×2 넘게 빠지면 급락 중 (KIS 장중 기본 한도와 같은 값)
SHORT_TOP = 10
TIMEOUT_SEC = 300           # 판단 한 번 최대 시간 — KIS 장애로 응답이 없을 때 '판단 중'에 계속 머물지 않게 (평소 장중 판단은 수십 초)
# 빈 계좌 크기 — 큰 값(설정 최대)으로: 작은 계좌면 한 주 값이 1칸 금액보다 비싼 종목(예: 100만 원대)을 건너뛰어 목록이 실제 순위와 달라짐
CAPITAL = {m: pe.CAPITAL[m][2] for m in MARKETS}

_state: dict = {m: {"running": False, "result": None, "error": None, "started": None, "seen": {}, "last_close_day": None}
                for m in MARKETS}
_locks = {m: asyncio.Lock() for m in MARKETS}


def _now(market: str) -> datetime:
    return datetime.now(_TZ[market])


def phase(market: str, now: datetime | None = None) -> str:
    """'open' 장중 / 'closed' 그 밖 (휴장일 포함)"""
    now = now or _now(market)
    if not is_trading_day(market, now.date()):
        return "closed"
    o, c = session_hours(market, now.date())
    hm = now.hour * 60 + now.minute
    return "open" if o <= hm < c else "closed"


def _won(v: float, market: str) -> str:
    return f"{v:,.0f}원" if market == "KR" else f"${v:,.2f}"


def entry_status(close: float, prev: float | None, lv: dict | None, market: str = "KR") -> dict:
    """지금 사도 되나 → {key, label, note}. key: buy 지금 매수 · limit 적정가에 지정가 · chase 많이 올라 쫓지 않음 · falling 급락 지켜보기"""
    lv = lv or {}
    chg = round((close / prev - 1) * 100, 6) if prev else None   # 반올림: 딱 +3.0% 가 계산 오차로 '초과'가 되지 않게 (kis_trade.intraday_chase 와 같음)
    bp, hi = lv.get("buy_price"), lv.get("buy_high")
    if chg is not None and chg > CHASE_PCT:
        return {"key": "chase", "label": "쫓지 않음",
                "note": f"오늘 {chg:+.1f}% 올라 지금 사면 비쌈" + (f" — 적정가 {_won(bp, market)} 근처로 내려오면" if bp else "")}
    if chg is not None and chg < -2 * CHASE_PCT:
        return {"key": "falling", "label": "지켜보기", "note": f"오늘 {chg:+.1f}% 급락 중 — 하락이 멈추는지 확인 뒤"}
    if bp and hi and close > hi:
        gap = (bp / close - 1) * 100
        return {"key": "limit", "label": "적정가 대기", "note": f"적정가 {_won(bp, market)} (지금보다 {gap:.1f}%) 에 지정가로 걸어 두기"}
    return {"key": "buy", "label": "지금 매수", "note": "지금 가격이 적정가 범위 안 — 2~3번 나눠서"}


def _item(sym: str, r: dict, a: dict, params: dict, extra: dict, market: str) -> dict:
    lv = (a.get("levels") or {}).get(sym) or {}
    prev = (a.get("prev_close") or {}).get(sym)
    close = float(r["close"])
    hold_long = bool(params.get("hold_long")) or sym == params.get("core_symbol")
    return {
        "symbol": sym, "name": r.get("name") or sym, "price": close,
        "change_pct": round((close / prev - 1) * 100, 2) if prev else None,
        "score": r.get("score"), "prob": r.get("prob"), "quant": r.get("quant"), "grade": r.get("grade"),
        "lrank": r.get("lrank"), "tags": r.get("tags") or [],
        "status": entry_status(close, prev, lv, market),
        "levels": {k: lv.get(k) for k in ("buy_price", "buy_low", "buy_high", "buy_comment", "target_price", "stop_loss")},
        # 그 방식의 매매 규칙으로 정한 손절·목표 (KIS·AI 모의투자와 같은 값) — 장기 보유·지수 ETF 는 없음
        "rule_stop": None if hold_long else round(close * (1 - params["stop_pct"] / 100), 4),
        "rule_target": None if hold_long else round(close * (1 + params["take_pct"] / 100), 4),
        "max_hold": None if hold_long else params["max_hold"],
        **extra,
    }


def build(market: str, a: dict, default_params: dict, short_params: dict, intraday: bool, seen: dict, now_ts: float) -> tuple:
    """판단 결과 → (화면 결과, 이번에 통과한 종목 {종목: 시각}). 순수 계산 (테스트 대상)"""
    rows = a["rows"]
    state = {"cash": float(CAPITAL[market]), "positions": {}}
    orders, notes = pe.decide(state, rows, a["regime"], a["events"], default_params, market)
    buys = [o for o in orders if o["side"] == "buy" and o["symbol"] in rows]
    passed, gap = {}, INTERVAL_MIN * 60 * CONFIRM_GAP

    def confirmed(sym: str) -> bool:
        passed[sym] = now_ts
        return (not intraday) or now_ts - float(seen.get(sym) or 0) <= gap

    picks = []
    for o in buys:
        sym = o["symbol"]
        picks.append(_item(sym, rows[sym], a, default_params, {
            "reason": o.get("reason") or "", "weight_pct": round(float(o.get("budget") or 0) / CAPITAL[market] * 100, 1),
            "confirmed": confirmed(sym), "core": sym == default_params.get("core_symbol")}, market))
    short = []
    trend = bool(short_params.get("trend_filter", True))
    for sym, r in sorted(rows.items(), key=lambda kv: -(kv[1].get("score") or 0)):
        if sym == default_params.get("core_symbol") or not pe.ai_strong(r, short_params):
            continue
        if trend and r.get("ma50") and r["close"] < r["ma50"]:
            continue
        short.append(_item(sym, r, a, short_params, {"confirmed": confirmed("s:" + sym)}, market))
        if len(short) >= SHORT_TOP:
            break
    sv = pe.strategy_view({}, market)
    return {
        "market": market, "mode": "intraday" if intraday else "close", "base_date": a["last"],
        "regime": a.get("regime"), "events": a.get("events") or [], "notes": [n for n in notes if n][:6],
        "errors": (a.get("errors") or [])[:3], "universe": len(rows),
        "strategy": {"key": sv["key"], "label": sv["label"]},
        "picks": picks, "short": short,
        "short_rule": {"buy_score": short_params["buy_score"], "min_prob": pe.MIN_PROB, "trend_filter": trend,
                       "stop_pct": short_params["stop_pct"], "take_pct": short_params["take_pct"], "max_hold": short_params["max_hold"]},
    }, passed


def _params(market: str) -> tuple:
    default = pe.effective_params(pe.clean_params({}, market), market)       # 시장별 기본 운용 방식 (검증으로 고른 것)
    short = pe.effective_params(pe.clean_params({"strategy": "ai"}, market), market)   # 단기 AI 점수 방식 (참고용)
    return default, short


async def refresh(market: str, manual: bool = False) -> dict:
    """판단 한 번 → _state[market]['result']. 같은 시장은 한 번에 하나"""
    from app.services import papertrade
    from app.services.kis_api import mark_background
    st = _state[market]
    if st["running"]:
        raise RuntimeError("판단이 이미 진행 중 — 끝나면 결과가 보입니다")
    async with _locks[market]:
        st.update(running=True, started=time.time(), error=None)
        try:
            if not manual:
                mark_background()   # 화면 요청 뒤로 (KIS 호출 순서)
            intraday = phase(market) == "open"
            default, short = _params(market)
            try:
                a = await asyncio.wait_for(papertrade.analyze_live(market, 0, {}, default, intraday=intraday), TIMEOUT_SEC)
            except asyncio.TimeoutError:
                raise RuntimeError(f"{TIMEOUT_SEC // 60}분 안에 판단이 끝나지 않음 — 시세 서버(KIS) 응답이 없거나 느림. 다음 판단 때 다시 해요") from None
            now_ts = time.time()
            res, passed = build(market, a, default, short, intraday, st["seen"], now_ts)
            res["at"] = _now(market).isoformat(timespec="seconds")
            st["seen"] = passed if intraday else {}
            st["result"] = res
            if not intraday:
                st["last_close_day"] = _now(market).date().isoformat()
            return res
        except Exception as e:
            st["error"] = (str(e) or type(e).__name__)[:300]
            raise
        finally:
            st["running"] = False


def due(market: str, now: datetime | None = None) -> bool:
    """지금 판단할 때인가: 장중 INTERVAL_MIN 분마다 / 장 마감 AFTER_CLOSE_MIN 분 뒤 하루 한 번 / 결과가 아예 없으면 바로"""
    st = _state[market]
    if st["running"]:
        return False
    now = now or _now(market)
    res = st["result"]
    if res is None and st["error"] is None:
        return True
    last = st["started"] or 0
    if phase(market, now) == "open":
        return now.timestamp() - last >= INTERVAL_MIN * 60 - 3
    if not is_trading_day(market, now.date()):
        return res is None and now.timestamp() - last >= 30 * 60    # 휴장일: 실패했으면 30분 뒤 다시
    c = session_hours(market, now.date())[1]
    after = now.hour * 60 + now.minute >= c + AFTER_CLOSE_MIN
    if after and st["last_close_day"] != now.date().isoformat():
        return now.timestamp() - last >= 5 * 60                       # 실패하면 5분 뒤 다시
    return res is None and now.timestamp() - last >= 30 * 60


def view(market: str) -> dict:
    st = _state[market]
    nxt = None
    if phase(market) == "open" and st["started"]:
        nxt = datetime.fromtimestamp(st["started"] + INTERVAL_MIN * 60, _TZ[market]).isoformat(timespec="minutes")
    return {"result": st["result"], "running": st["running"], "error": st["error"], "phase": phase(market),
            "interval_min": INTERVAL_MIN, "next_at": nxt,
            "can_refresh": not st["running"] and time.time() - (st["started"] or 0) >= MANUAL_GAP_SEC}


async def loop():
    """1분마다 시장별로 판단할 때인지 보고 뒤에서 판단 (서버 시작 3분 뒤부터 — 시작 때 다른 작업과 겹치지 않게)"""
    await asyncio.sleep(180)
    while True:
        for m in MARKETS:
            try:
                if due(m):
                    async def go(mk=m):
                        try:
                            await refresh(mk)
                        except Exception as e:   # noqa: BLE001 — _state 의 error 로 화면에 보임
                            print(f"[buy_now] {mk} 판단 실패: {e}")
                    spawn(go())
            except Exception as e:   # noqa: BLE001
                print(f"[buy_now] {m} 확인 실패: {e}")
        await asyncio.sleep(60)
