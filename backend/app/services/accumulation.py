"""매집·바닥 다지기 탐지 — 급등 전에 흔히 보이는 '조용히 모으는' 패턴을 점수로 (국내 전 종목, 하루 1회)

점수 (100점, 그날까지의 데이터만 사용 — 미래 데이터 안 씀):
  횡보 25        최근 60거래일 가격 범위(고가-저가)/평균가 — 좁을수록 (20% 이하 만점)
  변동성 축소 15  최근 20일 하루 변동폭 / 그 전 40일 — 줄어들수록 (0.7배 이하 만점)
  OBV 매집 20    60일 동안 가격은 제자리(±10%)인데 OBV(상승일 거래량 - 하락일 거래량 누적)가 늘어남
  거래량 꿈틀 15  최근 5일 거래량이 60일 평균의 1.5배 이상인데 가격은 아직 ±8% 안
  저점 상승 10    최근 20일 최저가 > 그 전 20일 최저가
  바닥권 15       200일 가격 범위에서 아래쪽 35% 안
제외: 최근 20일 이미 +25% 넘게 오른 종목(이미 출발), 20일 평균 거래대금 1억 원 미만, 상장 120거래일 미만

검증 (validation): 같은 점수를 최근 몇 달의 각 날짜에 계산해 보고, 그 뒤 20거래일 안에 +20% 이상 오른 적이 있는지
→ 점수 구간별 적중률을 전체 평균(기준)과 비교. 점수가 높을수록 적중률이 기준보다 높아야 의미가 있음.

데이터: KIS 국내 일봉 약 3년(QUANT_CANDLES — 퀀트 1년 수익률·긴 검증용, 사용자 요청 2026-12-01).
  app/data/kr_daily.pkl 에 쌓아 두고 다음 날부터는 최근 100개만 받아 붙임 (종목당 1~2회 호출).
  겹치는 날 종가가 다르면(액면분할·증자로 수정주가가 바뀜) 그 종목만 처음부터 다시 받음.
  처음 한 번은 종목당 약 8회 호출 → 전 종목 약 2,500개 실서버 20~30분, 모의서버는 몇 시간.
  매집 점수의 '바닥권'은 예전처럼 200일 범위 (RANGE), 검증은 받은 기간 전체.
백그라운드 우선순위(화면 요청에 양보)로 국내 장 마감 후 하루 1회 + 결과가 없거나 오래됐으면 서버 시작 후 실행.
결과: app/data/accumulation.json
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from app.services import stock_master, quant

_FILE = Path(__file__).resolve().parents[1] / "data" / "accumulation.json"
_FRAMES = Path(__file__).resolve().parents[1] / "data" / "quant_frames.pkl"   # 퀀트 요인 원값 (재무·수급이 새로 들어오면 KIS 호출 없이 다시 계산)
_DAILY = Path(__file__).resolve().parents[1] / "data" / "kr_daily.pkl"         # 일봉 저장 (다음 날은 새 봉만 받음)
_QHIST = Path(__file__).resolve().parents[1] / "data" / "quant_hist.pkl"        # 퀀트 종합 백분위 과거 기록 (AI 판단 학습형 비중용)
CANDLES = 200                       # 매집 점수 '바닥권' 범위 (일)
QUANT_CANDLES = 750                 # 받아 두는 일봉 수 (약 3년 — 1년 수익률 + 검증 약 2년)
RECENT = 100                        # 저장본이 있을 때 새로 받는 개수
WINDOW, SHORT = 60, 20
HIT_UP, HORIZON = 0.20, 20          # 20거래일 안에 +20% 도달 = 적중
MAX_RET20, MIN_TV = 0.25, 1e8        # 이미 +25% 오른 종목, 거래대금 1억 미만 제외
BUCKETS = [0, 50, 60, 70, 80]

PARTS = [("횡보", 25), ("변동성 축소", 15), ("OBV 매집", 20), ("거래량 꿈틀", 15), ("저점 상승", 10), ("바닥권", 15)]

_status: dict = {"running": False, "done": 0, "total": 0, "errors": 0, "error_samples": [], "started_at": None,
                 "finished_at": None, "message": None}
_result: dict | None = None


# ---------------- 점수 ----------------

def score_frame(candles: list) -> pd.DataFrame:
    """날짜별 매집 점수·요소 (각 날짜는 그날까지의 데이터만 사용)"""
    df = pd.DataFrame(candles)
    c, h, l, v = (df[k].astype(float) for k in ("close", "high", "low", "volume"))
    out = pd.DataFrame({"date": df["date"], "close": c})

    mean60 = c.rolling(WINDOW).mean()
    range60 = (h.rolling(WINDOW).max() - l.rolling(WINDOW).min()) / mean60
    out["횡보"] = np.select([range60 <= 0.20, range60 <= 0.30, range60 <= 0.40], [25, 15, 5], 0)

    tr = (h - l) / c
    vc = tr.rolling(SHORT).mean() / tr.shift(SHORT).rolling(WINDOW - SHORT).mean()
    out["변동성 축소"] = np.select([vc <= 0.7, vc <= 0.85, vc <= 1.0], [15, 10, 5], 0)

    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    obv_slope = (obv - obv.shift(WINDOW)) / v.rolling(WINDOW).sum().replace(0, np.nan)
    ret60 = c / c.shift(WINDOW) - 1
    out["OBV 매집"] = np.select([(obv_slope > 0.10) & (ret60.abs() < 0.10), (obv_slope > 0.05) & (ret60.abs() < 0.15)], [20, 10], 0)

    vr = v.rolling(5).mean() / v.rolling(WINDOW).mean().replace(0, np.nan)
    ret5 = c / c.shift(5) - 1
    calm = ret5.abs() <= 0.08
    out["거래량 꿈틀"] = np.select([(vr >= 1.5) & calm, (vr >= 1.2) & calm], [15, 8], 0)

    out["저점 상승"] = np.where(l.rolling(SHORT).min() > l.shift(SHORT).rolling(SHORT).min(), 10, 0)

    hi, lo = h.rolling(CANDLES, min_periods=120).max(), l.rolling(CANDLES, min_periods=120).min()   # 200일 범위
    pos = (c - lo) / (hi - lo).replace(0, np.nan)
    out["바닥권"] = np.select([pos <= 0.35, pos <= 0.5], [15, 8], 0)

    out["score"] = out[[p for p, _ in PARTS]].sum(axis=1)
    out.loc[out.index < 119, "score"] = np.nan   # 120거래일 이상 있어야 계산
    out["ret20"] = c / c.shift(SHORT) - 1
    out["tv20"] = (c * v).rolling(SHORT).mean()
    out["eligible"] = (out["ret20"] <= MAX_RET20) & (out["tv20"] >= MIN_TV)
    # 검증용: 다음날부터 20거래일 안의 최고가 (미래 — 점수 계산에는 안 씀)
    fwd_max = h.iloc[::-1].rolling(HORIZON, min_periods=HORIZON).max().iloc[::-1].shift(-1)
    out["hit"] = np.where(fwd_max.isna(), np.nan, (fwd_max / c - 1 >= HIT_UP).astype(float))
    out["fwd_ret"] = c.shift(-HORIZON) / c - 1
    # 설명용 값
    out["range60"], out["vc"], out["obv_slope"], out["vr"], out["pos"], out["ret60"] = range60, vc, obv_slope, vr, pos, ret60
    return out


def _detail(row) -> list:
    def pct(x):
        return "-" if pd.isna(x) else f"{x * 100:.0f}%"
    txt = {
        "횡보": f"60일 가격 범위 {pct(row['range60'])}",
        "변동성 축소": f"하루 변동폭 {'-' if pd.isna(row['vc']) else f"{row['vc']:.2f}배"} (최근 20일 / 그 전 40일)",
        "OBV 매집": f"OBV 증가 {'-' if pd.isna(row['obv_slope']) else f"{row['obv_slope']:+.2f}"} · 60일 가격 {pct(row['ret60'])}",
        "거래량 꿈틀": f"5일 거래량 {'-' if pd.isna(row['vr']) else f"{row['vr']:.1f}배"} (60일 평균 대비)",
        "저점 상승": "최근 20일 저점이 그 전보다 높음" if row["저점 상승"] else "저점 상승 없음",
        "바닥권": f"200일 범위 중 {pct(row['pos'])} 위치",
    }
    return [{"name": p, "score": int(row[p]), "max": m, "detail": txt[p]} for p, m in PARTS]


def _empty_val() -> dict:
    return {str(b): {"n": 0, "hits": 0, "ret_sum": 0.0} for b in BUCKETS}


def _add_val(val: dict, f: pd.DataFrame):
    """검증: 점수가 있고 미래 결과가 있는 날짜만 (조건: 제외 기준 통과한 날)"""
    g = f[f["score"].notna() & f["hit"].notna() & f["eligible"]]
    for b in BUCKETS:
        s = g[g["score"] >= b]
        val[str(b)]["n"] += int(len(s))
        val[str(b)]["hits"] += int(s["hit"].sum())
        val[str(b)]["ret_sum"] += float(s["fwd_ret"].fillna(0).sum())


def _finish_val(val: dict) -> list:
    base = val["0"]
    base_rate = base["hits"] / base["n"] if base["n"] else None
    rows = []
    for b in BUCKETS:
        d = val[str(b)]
        rate = d["hits"] / d["n"] if d["n"] else None
        rows.append({"min_score": b, "n": d["n"], "hits": d["hits"],
                     "hit_rate": round(rate * 100, 1) if rate is not None else None,
                     "avg_ret20": round(d["ret_sum"] / d["n"] * 100, 2) if d["n"] else None,
                     "lift": round(rate / base_rate, 2) if rate is not None and base_rate else None})
    return rows


def analyze_one(symbol: str, candles: list):
    """→ (오늘 결과 dict 또는 None, 검증용 frame)"""
    if len(candles) < 120:
        return None, None
    f = score_frame(candles)
    last = f.iloc[-1]
    if pd.isna(last["score"]):
        return None, f
    m = stock_master.get("KR", symbol) or {}
    prev = f["close"].iloc[-2]
    row = {
        "symbol": symbol, "name": m.get("name", symbol), "exchange": m.get("exchange"),
        "price": float(last["close"]), "change_rate": round((last["close"] / prev - 1) * 100, 2) if prev else 0.0,
        "score": int(last["score"]), "eligible": bool(last["eligible"]),
        "ret20": None if pd.isna(last["ret20"]) else round(float(last["ret20"]) * 100, 1),
        "ret60": None if pd.isna(last["ret60"]) else round(float(last["ret60"]) * 100, 1),
        "tv20_eok": round(float(last["tv20"]) / 1e8, 1) if not pd.isna(last["tv20"]) else None,
        "date": str(last["date"])[:10], "parts": _detail(last),
    }
    if not row["eligible"]:
        row["excluded"] = ("최근 20일 이미 +25% 넘게 상승" if row["ret20"] is not None and row["ret20"] > MAX_RET20 * 100
                           else "거래대금 부족 (20일 평균 1억 원 미만)")
    return row, f


# ---------------- 일봉 저장 (3년 치를 매번 받지 않게) ----------------

_OHLCV = ("open", "high", "low", "close", "volume")


def _pack(candles: list) -> dict:
    """일봉 목록 → 작은 배열 (날짜 int32 YYYYMMDD, 가격·거래량 float32 — 3년 × 2,500종목도 약 45MB)"""
    return {"d": np.array([int(str(c["date"])[:10].replace("-", "")) for c in candles], dtype=np.int32),
            "x": np.array([[float(c.get(k) or 0) for k in _OHLCV] for c in candles], dtype=np.float32).reshape(-1, 5)}


_DSTR: dict = {}


def _dstr(d: int) -> str:
    """YYYYMMDD → 'YYYY-MM-DD' (같은 문자열 객체를 같이 써서 메모리 절약)"""
    s = _DSTR.get(d)
    if s is None:
        s = _DSTR[d] = f"{d // 10000:04d}-{d // 100 % 100:02d}-{d % 100:02d}"
    return s


def _unpack(p: dict) -> pd.DataFrame:
    x = p["x"].astype(float)
    return pd.DataFrame({"date": [_dstr(int(d)) for d in p["d"]], **{k: x[:, i] for i, k in enumerate(_OHLCV)}})


def merge_daily(old: dict | None, new: list) -> dict | None:
    """저장본 + 새로 받은 최근 일봉 → 합친 것. 이어 붙일 수 없으면 None (처음부터 다시 받아야 함):
    저장본이 없음 · 새 봉과 겹치는 날이 없음(오래 꺼져 있었음) · 겹치는 날 종가가 다름(수정주가 바뀜 — 마지막 날은 장중 값일 수 있어 빼고 비교)"""
    if not old or not len(old["d"]) or not new:
        return None
    nw = _pack(new)
    common = np.intersect1d(old["d"][:-1], nw["d"])
    if not len(common):
        return None
    oc = old["x"][np.searchsorted(old["d"], common), 3]
    nc = nw["x"][np.searchsorted(nw["d"], common), 3]
    if np.any(np.abs(oc - nc) > np.maximum(1.0, np.abs(nc) * 0.001)):
        return None
    keep = old["d"] < nw["d"][0]
    d = np.concatenate([old["d"][keep], nw["d"]])[-QUANT_CANDLES:]
    x = np.concatenate([old["x"][keep], nw["x"]])[-QUANT_CANDLES:]
    return {"d": d, "x": x}


def _load_daily() -> dict:
    import pickle
    try:
        with open(_DAILY, "rb") as f:
            return pickle.load(f)
    except Exception:
        return {}


def _save_daily(daily: dict):
    import pickle
    try:
        _DAILY.parent.mkdir(parents=True, exist_ok=True)
        tmp = _DAILY.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump(daily, f, protocol=4)
        tmp.replace(_DAILY)
    except OSError as e:
        print(f"[accumulation] 일봉 저장 실패: {e}")


async def daily_candles(sym: str, daily: dict, counter: dict | None = None) -> pd.DataFrame:
    """종목 일봉 약 3년 (저장본이 있으면 최근 RECENT 개만 KIS 에서 받아 붙임) → DataFrame. daily 를 고침"""
    from app.services.kis_api import kis_client
    old = daily.get(sym)
    if old is not None:
        new = (await kis_client.get_kr_chart(sym, RECENT))["candles"]
        merged = merge_daily(old, new)
        if merged is not None:
            daily[sym] = merged
            if counter is not None:
                counter["recent"] = counter.get("recent", 0) + 1
            return _unpack(merged)
    full = (await kis_client.get_kr_chart(sym, QUANT_CANDLES))["candles"]
    daily[sym] = _pack(full[-QUANT_CANDLES:])
    if counter is not None:
        counter["full"] = counter.get("full", 0) + 1
    return _unpack(daily[sym])


# ---------------- 전 종목 스캔 ----------------

def universe() -> list:
    return [i["symbol"] for i in stock_master._items
            if i["market"] == "KR" and i.get("type") == "stock" and stock_master.category(i) != "spac"]


async def scan(force: bool = False) -> dict:
    """국내 전 종목 매집 점수 계산 (백그라운드). 이미 실행 중이면 상태만 반환"""
    from app.services.kis_api import mark_background
    if _status["running"]:
        return status()
    mark_background()   # 화면 요청보다 KIS 호출 순서를 뒤로
    syms = universe()
    _status.update(running=True, done=0, total=len(syms), errors=0, error_samples=[],
                   started_at=datetime.now().isoformat(timespec="seconds"), finished_at=None, message=None)
    rows, scores, val = [], {}, _empty_val()
    qframes: dict = {}   # 퀀트 점수용 요인 (같은 일봉으로 계산 — KIS 추가 호출 없음)
    sem = asyncio.Semaphore(4)
    loop = asyncio.get_event_loop()
    daily = await loop.run_in_executor(None, _load_daily)
    daily = {s: v for s, v in daily.items() if s in set(syms)}       # 상장 폐지 등 빠진 종목 정리
    fetched: dict = {}

    async def one(sym):
        async with sem:
            try:
                cs = await daily_candles(sym, daily, fetched)
                row, f = await loop.run_in_executor(None, analyze_one, sym, cs)
                qframes[sym] = await loop.run_in_executor(None, lambda: quant.factor_frame(cs, long=True))
                if f is not None:
                    _add_val(val, f)
                if row:
                    scores[sym] = row["score"]
                    rows.append(row)
            except Exception as e:
                _status["errors"] += 1
                if len(_status["error_samples"]) < 5:
                    _status["error_samples"].append(f"{sym}: {str(e)[:120]}")
            finally:
                _status["done"] += 1
                if _status["done"] % 500 == 0:      # 처음 3년 치를 받는 중 서버가 꺼져도 받은 만큼은 남게
                    await loop.run_in_executor(None, _save_daily, dict(daily))

    try:
        await asyncio.gather(*[one(s) for s in syms])
        await loop.run_in_executor(None, _save_daily, daily)
        _status["fetched"] = dict(fetched)
        if not rows:
            raise RuntimeError("계산된 종목이 없음 — " + " / ".join(_status["error_samples"][:2]))
        dates = pd.Series([r["date"] for r in rows])
        cands = sorted((r for r in rows if r["eligible"] and r["score"] >= 50), key=lambda r: -r["score"])
        result = {
            "base_date": dates.mode().iloc[0], "finished_at": datetime.now().isoformat(timespec="seconds"),
            "universe": len(syms), "scanned": len(rows), "errors": _status["errors"],
            "error_samples": _status["error_samples"],
            "candidates": cands[:200], "scores": scores, "validation": _finish_val(val), "fetched": dict(fetched),
            "rules": {"hit_up_pct": int(HIT_UP * 100), "horizon_days": HORIZON, "max_ret20_pct": int(MAX_RET20 * 100),
                      "min_tv_eok": MIN_TV / 1e8},
        }
        await loop.run_in_executor(None, _save_frames, qframes)
        result.update(await _quant_from(qframes))
        _save(result)
        _status["message"] = f"{len(rows)}/{len(syms)}종목 계산, 후보 {len(cands)}개" + (
            f" · 실패 {_status['errors']}건" if _status["errors"] else "")
        print(f"[accumulation] {_status['message']}")
    except Exception as e:
        _status["message"] = f"실패: {e}"
        print(f"[accumulation] 스캔 실패: {e}")
    finally:
        _status.update(running=False, finished_at=datetime.now().isoformat(timespec="seconds"))
    return status()


def _save_frames(frames: dict):
    import pickle
    try:
        _FRAMES.parent.mkdir(parents=True, exist_ok=True)
        tmp = _FRAMES.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump({k: v for k, v in frames.items() if v is not None and not v.empty}, f, protocol=4)
        tmp.replace(_FRAMES)
    except OSError as e:
        print(f"[accumulation] 퀀트 요인 저장 실패: {e}")


def load_frames() -> dict | None:
    """마지막 스캔의 퀀트 요인 원값 (없거나 읽을 수 없으면 None — pandas 버전이 바뀐 경우 등)"""
    import pickle
    try:
        with open(_FRAMES, "rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def _extra(frames: dict):
    """일봉 밖 퀀트 요인 (재무 → 가치·수익성, 수급) — 실패해도 일봉 요인만으로 계산. 퀀트가 쓰는 날짜(5거래일마다)만"""
    from app.services import fundamentals, flows
    keep = quant.sample_dates(quant.all_dates(frames))
    parts = []
    for fn in (fundamentals.kr_factor_frame, flows.factor_frame):
        try:
            x = fn(frames, keep=keep)
            if x is not None and not x.empty:
                parts.append(x)
        except Exception as e:
            print(f"[accumulation] 퀀트 추가 요인 계산 실패 ({fn.__module__}): {e}")
    if not parts:
        return None
    out = parts[0]
    for x in parts[1:]:
        out = out.merge(x, on=["date", "symbol"], how="outer")
    return out


_qhist: dict = {"mtime": None, "data": None}


def _save_qhist(h: dict | None):
    import pickle
    if not h:
        return
    try:
        tmp = _QHIST.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump(h, f, protocol=4)
        tmp.replace(_QHIST)
    except OSError as e:
        print(f"[accumulation] 퀀트 과거 기록 저장 실패: {e}")


def quant_history() -> dict:
    """{날짜: {종목: 종합 백분위}} — 퀀트 점수와 같은 방식으로 과거 날짜를 매긴 것 (quant.history). 없으면 {}"""
    import pickle
    try:
        mt = _QHIST.stat().st_mtime
    except OSError:
        return {}
    if _qhist["mtime"] != mt:
        try:
            with open(_QHIST, "rb") as f:
                _qhist.update(mtime=mt, data=pickle.load(f))
        except Exception:
            _qhist.update(mtime=mt, data={})
    return _qhist["data"] or {}


def _quant_sync(frames: dict) -> dict:
    names = {s: (stock_master.get("KR", s) or {}).get("name", s) for s in frames}
    q = quant.build(frames, names, _extra(frames))
    if q is not None:
        _save_qhist(q.pop("history", None))    # 결과 JSON(화면 응답)에는 안 실음 — 크기
    out = {"quant": q, "quant_built_at": datetime.now().isoformat(timespec="seconds")}
    if q is None:
        out["quant_error"] = "퀀트 점수를 계산할 종목이 없음 (거래대금·데이터 기간 부족)"
    return out


async def _quant_from(frames: dict) -> dict:
    try:
        return await asyncio.get_event_loop().run_in_executor(None, _quant_sync, frames)
    except Exception as e:   # 퀀트 점수 실패가 매집 결과 저장을 막지 않게
        print(f"[accumulation] 퀀트 점수 계산 실패: {e}")
        return {"quant": None, "quant_error": f"퀀트 점수 계산 실패: {e}"}


_rebuild_lock = asyncio.Lock()


async def rebuild_quant() -> bool:
    """재무·수급이 새로 들어왔을 때 퀀트 점수만 다시 (KIS 호출 없음). 스캔 중이거나 요인 원값이 없으면 False"""
    if _status["running"] or _rebuild_lock.locked():
        return False
    async with _rebuild_lock:
        r = result()
        frames = await asyncio.get_event_loop().run_in_executor(None, load_frames)
        if not r or not frames:
            return False
        q = await _quant_from(frames)
        if q.get("quant") is None:
            return False
        r = {k: v for k, v in r.items() if k != "quant_error"}
        _save({**r, **q})
        print("[accumulation] 퀀트 점수 다시 계산 (재무·수급 반영)")
        return True


def _save(result: dict):
    global _result
    _result = result
    try:
        _FILE.parent.mkdir(parents=True, exist_ok=True)
        _FILE.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print(f"[accumulation] 결과 저장 실패: {e}")


def result() -> dict | None:
    global _result
    if _result is None and _FILE.exists():
        try:
            _result = json.loads(_FILE.read_text(encoding="utf-8"))
        except ValueError:
            _result = None
    return _result


def quant_of(symbol: str) -> dict | None:
    """국내 종목의 퀀트 점수 (마지막 스캔 기준) — 없으면 None"""
    q = (result() or {}).get("quant") or {}
    v = (q.get("scores") or {}).get(symbol)
    return {**v, "date": q.get("date"), "universe": q.get("universe")} if v else None


def score_of(symbol: str):
    r = result()
    return (r or {}).get("scores", {}).get(symbol)


def status() -> dict:
    return dict(_status)


def stale() -> bool:
    """결과가 없거나 최근 국내 거래일보다 오래됐으면 True"""
    from app.services.market_calendar import last_session_date
    r = result()
    return not r or r.get("base_date", "") < last_session_date("KR").isoformat()


def needs_long_ok(r: dict) -> bool:
    """결과가 1년 수익률 버전으로 계산됐는지 (퀀트 계산이 실패한 결과는 그대로 둠 — 다시 스캔해도 같음)"""
    q = r.get("quant")
    return q is None or bool(q.get("long"))


async def startup():
    """서버 시작 후 결과가 없거나 오래됐으면 2분 뒤 스캔 (장중에는 어제 결과로 충분하므로 결과가 아예 없을 때만)"""
    from app.services.market_calendar import is_market_open
    await asyncio.sleep(120)
    r = result()
    # 퀀트 점수가 없거나 요인 원값 파일이 없는 예전 결과도 다시 계산 (업데이트 직후 한 번)
    # 1년 수익률 버전(long) 전의 결과도 한 번 다시 (2026-12-01 — 처음엔 일봉 3년 치를 받아서 실서버 20~30분)
    if r is None or "quant" not in r or not _FRAMES.exists() or not needs_long_ok(r) or (stale() and not is_market_open("KR")):
        await scan()
