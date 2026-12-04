"""장중 급변 (표시 전용) — 오늘 고점에서 크게 밀렸거나 저점에서 크게 오른 종목 + 그럴 만한 이유 후보

사용자 요청 2026-12-04: "오전엔 하이닉스 +4% 였는데 오후 −4% — 이런 장중 급락·급등도 볼 수 있게, 이유도"
- 국내: KIS 거래대금·하락률·상승률 순위(코스피·코스닥) → 멀티종목 시세(시가·고가·저가·전일 종가·거래대금)
  + 코스피·코스닥 지수 고가·저가. 거래대금 큰 종목부터 (많이 보는 종목이 묻히지 않게)
- 미국: Yahoo 일봉(마지막 거래일의 고가·저가 — 정규장 중이면 진행 중인 날, 15분 지연) — 대시보드·추천 목록 종목 + S&P 500·나스닥
- 급변 = 고점 대비 −SWING% 이하(급락) 또는 저점 대비 +SWING% 이상(급등). 둘 다면 지금 가격이 더 가까운 쪽.
  전일 대비 +TURN% 넘게 올랐다가 지금 0% 이하 = '상승→하락 반전', 그 반대 = '하락→상승 반전'
- 이유 후보 (원인 확정 아님): ① 시장 전체도 같이 움직였는지(지수 고점·저점 대비) ② 같은 테마 종목이 같이 움직였는지(국내 themes.json)
  ③ 그 종목 오늘 뉴스 제목 (네이버 증권 / Yahoo) — 오늘 기사만 (예전 기사를 이유처럼 보이지 않게)
- AI 판단에는 안 넣음 — 장중 되돌림을 사고팔 근거로 검증한 적 없음 (CLAUDE.md '표시 전용')
"""
import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.core.swr import SWRCache

log = logging.getLogger(__name__)

SWING = 4.0          # 종목: 고점·저점 대비 이 % 넘게 움직이면 급변
INDEX_SWING = 1.5    # 지수: 이 % 넘게면 '시장 전체' 로 봄
TURN = 2.0           # 장중 이만큼(%) 반대쪽에 갔다가 지금 0% 를 넘어오면 '반전'
TOP = 20             # 급락·급등 각각 최대
NEWS_TOP = 12        # 뉴스는 앞쪽 종목만 (외부 호출 수 제한)
THEME_MIN = 3        # 같은 테마에서 같은 방향 급변이 이만큼 이상이면 '테마 동반'
KR_INDEX = {"KOSPI": ("0001", "코스피"), "KOSDAQ": ("1001", "코스닥")}
US_INDEX = {"^GSPC": "S&P 500", "^IXIC": "나스닥"}
_KST = ZoneInfo("Asia/Seoul")


def _pct(a, b):
    return round((a / b - 1) * 100, 2) if a and b else None


def measure(r: dict) -> dict | None:
    """시세 한 줄(price, open, high, low, prev_close) → 지금·고가·저가 등락률과 고점·저점 대비. 값이 비면 None"""
    p, h, lo, pc = r.get("price"), r.get("high"), r.get("low"), r.get("prev_close")
    if not (p and h and lo and pc) or min(p, h, lo, pc) <= 0 or h < lo:
        return None
    return {**r, "change_rate": _pct(p, pc), "high_rate": _pct(h, pc), "low_rate": _pct(lo, pc),
            "from_high": _pct(p, h), "from_low": _pct(p, lo)}


def _eun(name: str) -> str:
    """이름 뒤 은/는 (마지막 글자 받침, 숫자는 읽는 소리 기준)"""
    c = name.strip()[-1:] or "가"
    if c.isdigit():
        return "은" if c in "013678" else "는"
    if "가" <= c <= "힣":
        return "은" if (ord(c) - 0xAC00) % 28 else "는"
    return "는"


def _index_note(ix: dict | None, kind: str) -> str | None:
    if not ix:
        return None
    if kind == "급락" and ix["from_high"] <= -INDEX_SWING:
        return f"{ix['name']}도 고점 대비 {ix['from_high']:+.1f}% — 시장 전체가 같이 밀림"
    if kind == "급등" and ix["from_low"] >= INDEX_SWING:
        return f"{ix['name']}도 저점 대비 {ix['from_low']:+.1f}% — 시장 전체가 같이 오름"
    v = ix["from_high"] if kind == "급락" else ix["from_low"]
    where = "고점" if kind == "급락" else "저점"
    return f"{ix['name']}{_eun(ix['name'])} {where} 대비 {v:+.1f}%로 조용함 — 이 종목(또는 업종)만의 이유일 가능성"


def compute(rows: list, indices: dict, market: str, themes: list | None = None, index_of=None) -> dict:
    """rows: [{symbol, name, price, open, high, low, prev_close, trading_value?}] · indices: {key: 같은 형식 + name}
    index_of(symbol) → 그 종목의 지수 key (국내: 코스피/코스닥). 없으면 첫 지수"""
    ix = {k: m for k, v in indices.items() if (m := measure({**v, "key": k}))}
    items = []
    for r in rows:
        m = measure(r)
        if not m:
            continue
        down, up = m["from_high"] <= -SWING, m["from_low"] >= SWING
        if not (down or up):
            continue
        kind = "급락" if down and (not up or abs(m["from_high"]) >= m["from_low"]) else "급등"
        m["kind"], m["swing"] = kind, abs(m["from_high"]) if kind == "급락" else m["from_low"]
        m["turn"] = ("상승→하락 반전" if kind == "급락" and m["high_rate"] >= TURN and m["change_rate"] <= 0 else
                     "하락→상승 반전" if kind == "급등" and m["low_rate"] <= -TURN and m["change_rate"] >= 0 else None)
        items.append(m)
    # 테마 동반: 같은 방향으로 급변한 종목이 THEME_MIN 개 이상인 테마 (종목마다 가장 많이 겹친 테마 하나)
    by_theme = {}
    for th in themes or []:
        members = set(th.get("symbols") or [])
        for kind in ("급락", "급등"):
            mem = [x for x in items if x["kind"] == kind and x["symbol"] in members]
            if len(mem) >= THEME_MIN:
                for x in mem:
                    best = by_theme.get((x["symbol"], kind))
                    if best is None or len(mem) > best[1]:
                        by_theme[(x["symbol"], kind)] = (th["name"], len(mem))
    first = next(iter(ix), None)
    for x in items:
        reasons = []
        k = (index_of(x["symbol"]) if index_of else None) or first
        note = _index_note(ix.get(k), x["kind"])
        if note:
            reasons.append(note)
        t = by_theme.get((x["symbol"], x["kind"]))
        if t:
            reasons.append(f"'{t[0]}' 테마 {t[1]}종목이 같이 {x['kind']}")
        x["reasons"] = reasons
        x["news"] = []
    # 거래대금이 있으면 큰 종목부터 (하이닉스처럼 많이 보는 종목이 묻히지 않게), 없으면 움직임 큰 순
    order = lambda x: (-(x.get("trading_value") or 0), -x["swing"])   # noqa: E731
    drops = sorted([x for x in items if x["kind"] == "급락"], key=order)[:TOP]
    pops = sorted([x for x in items if x["kind"] == "급등"], key=order)[:TOP]
    return {"market": market, "indices": list(ix.values()), "drops": drops, "pops": pops,
            "checked": len(rows), "rules": {"swing": SWING, "index_swing": INDEX_SWING, "turn": TURN}}


def today_news(items: list, today: str, limit: int = 3) -> list:
    """뉴스 목록 → 오늘 날짜 기사만 (없으면 빈 목록)"""
    return [{k: a.get(k) for k in ("title", "url", "press", "date")} for a in items
            if str(a.get("date") or "")[:10] == today][:limit]


async def _attach_news(out: dict, market: str, today: str):
    from app.services import news
    # 급락·급등 목록의 앞쪽부터 번갈아 (한쪽만 뉴스가 붙지 않게)
    picked = [x for pair in zip(out["drops"], out["pops"]) for x in pair]
    picked += out["drops"][len(out["pops"]):] + out["pops"][len(out["drops"]):]

    async def one(x):
        try:
            items, _src = await news.fetch_headlines(market, x["symbol"])
            x["news"] = today_news(items, today)
        except Exception as e:   # 부가 정보 — 급변 목록은 그대로
            x["news_error"] = f"뉴스 조회 실패: {str(e)[:80]}"
    await asyncio.gather(*(one(x) for x in picked[:NEWS_TOP]))


def _themes() -> list:
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "data" / "themes.json").read_text(encoding="utf-8"))["themes"]
    except (OSError, ValueError, KeyError):
        return []


async def _build_kr() -> dict:
    from app.services import stock_master
    from app.services.kis_api import kis_client
    top = list(await kis_client.get_trading_value_kr())
    for fn in (kis_client.get_losers_kr, kis_client.get_gainers_kr):   # 급변한 중소형주도 (순위 실패면 거래대금 상위만)
        try:
            top += await fn()
        except Exception as e:
            log.warning("장중 급변: 등락률 순위 실패 %s", e)
    syms = list(dict.fromkeys(c["symbol"] for c in top))
    quotes = {}
    for i in range(0, len(syms), 30):
        quotes.update(await kis_client.get_kr_multi_ohlc(syms[i:i + 30]))
    names = {c["symbol"]: c.get("name") for c in top}
    rows = [{"symbol": s, "name": names.get(s) or s, **q} for s, q in quotes.items()]
    indices = {}
    for key, (code, name) in KR_INDEX.items():
        try:
            indices[key] = {"name": name, **await kis_client.get_kr_index_ohlc(code)}
        except Exception as e:
            log.warning("장중 급변: %s 지수 실패 %s", name, e)

    def index_of(sym):
        ex = (stock_master.get("KR", sym) or {}).get("exchange") or ""
        return "KOSDAQ" if "KOSDAQ" in ex.upper() else "KOSPI"
    out = compute(rows, indices, "KR", _themes(), index_of)
    now = datetime.now(_KST)
    out["as_of"] = now.strftime("%Y-%m-%d %H:%M")
    await _attach_news(out, "KR", now.date().isoformat())
    return out


def _us_rows_sync(tickers: list) -> tuple[list, dict, str | None]:
    from app.services.quote import batch_yf_history_sync
    hist = batch_yf_history_sync(tickers + list(US_INDEX), "5d")
    rows, indices, last = [], {}, None
    for t, cs in hist.items():
        if len(cs) < 2:
            continue
        a, b = cs[-2], cs[-1]
        r = {"price": b["close"], "open": b.get("open"), "high": b.get("high"), "low": b.get("low"), "prev_close": a["close"]}
        last = max(last or "", str(b["date"])[:10])
        if t in US_INDEX:
            indices[t] = {"name": US_INDEX[t], **r}
        else:
            rows.append({"symbol": t, **r})
    return rows, indices, last


async def _build_us() -> dict:
    from app.api.routes.stocks import US_LONGTERM, US_SHORTTERM_EXTRA   # 순환 import 방지
    from app.services.market_data import BIGTECH_TICKERS, US_ETF_TICKERS
    names = {c["symbol"]: c["name"] for c in US_LONGTERM + US_SHORTTERM_EXTRA}
    names.update({**BIGTECH_TICKERS, **US_ETF_TICKERS})
    rows, indices, last = await asyncio.to_thread(_us_rows_sync, sorted(names))
    if not rows:
        raise RuntimeError("Yahoo 일봉을 못 받음")
    for r in rows:
        r["name"] = names.get(r["symbol"]) or r["symbol"]
    out = compute(rows, indices, "US")
    out["as_of"] = f"{last} 미국 거래일 (Yahoo 일봉 — 정규장 중이면 15분 지연)"
    await _attach_news(out, "US", last or "")
    return out


# 1분 넘게 지나면 뒤에서 새로 받음 (국내: 순위 6 + 멀티시세 약 4 + 지수 2 = KIS 약 12회)
_cache = SWRCache("swing", fresh=60, max_stale=6 * 3600)


async def get(market: str) -> dict:
    return await _cache.get(market, _build_kr if market == "KR" else _build_us)
