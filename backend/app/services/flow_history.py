"""국내 수급 과거 기록 (네이버 증권 모바일 '투자자별 매매동향') — 퀀트 '수급' 요인을 먼 과거까지 검증하려고 (사용자 요청 2026-12-01)

KIS 투자자 API(flows)는 최근 약 30거래일만 줘서, 앱이 쌓기 시작한 뒤의 날짜만 있음 → 퀀트 '수급' 요인은 검증 날짜가 모자라 비중 0('쌓는 중').
그래서 네이버에서 종목마다 약 2년(HIST_DAYS 거래일) 치를 한 번 받아 둠.
- m.stock.naver.com/api/stock/{코드}/trend?pageSize=60&bizdate=YYYYMMDD → 그날 '전' 60거래일 (외국인·기관·개인 순매수 수량, 최신순)
- 처음엔 종목당 약 9번 요청 (전 종목 약 2,000개 → 1시간 안팎, 뒤에서 천천히), 그 뒤엔 REFRESH_DAYS 마다 최근 60일만 1번
- 쓰는 곳: flows.factor_frame (퀀트 '수급' 요인) 만. KIS 값이 있는 날은 KIS 를 씀. 수급 동향 화면·쌍끌이 신호·학습 모델은 그대로 KIS
- 오늘 행은 버림 (장중엔 잠정치일 수 있음 — KIS 가 저녁에 확정치를 줌)
- 저장: app/data/flow_history.pkl {종목: {"d": int32 YYYYMMDD, "f","o","p": float32 수량(오래된 순), "fetched": 날짜}} — 메모리 절약
- 비공식 API 라 형식이 바뀌면 오류로 남김 (가짜 값으로 채우지 않음). 실패한 종목은 그날 다시 안 물음
"""
import asyncio
import pickle
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import numpy as np

_FILE = Path(__file__).resolve().parents[1] / "data" / "flow_history.pkl"
_UA = {"User-Agent": "Mozilla/5.0 (StockApp)", "Referer": "https://m.stock.naver.com/"}
URL = "https://m.stock.naver.com/api/stock/{sym}/trend"
PAGE = 60                 # 네이버가 받는 최대 pageSize
HIST_DAYS = 520           # 퀀트 일봉(약 3년)에서 1년(252일)을 빼면 점수가 있는 날이 약 500일
REFRESH_DAYS = 20         # 이 날짜보다 오래되면 최근 60일만 다시 (KIS 30일과 겹치게)
CONC, PAUSE = 3, 0.15     # 동시 요청 수 · 요청 사이 쉬는 시간(초) — 네이버에 부담 안 주게

_data: dict | None = None
_lock = asyncio.Lock()
_status = {"running": False, "done": 0, "total": 0, "errors": 0, "error_samples": [], "started_at": None,
           "finished_at": None, "message": None}


def _num(v) -> float | None:
    if v in (None, "", "-"):
        return None
    try:
        return float(str(v).replace(",", "").replace("+", ""))
    except ValueError:
        return None


def parse(rows) -> list:
    """네이버 trend 응답 → [(YYYYMMDD int, 외국인, 기관, 개인)] (수량이 하나라도 없으면 그 날은 뺌)"""
    if not isinstance(rows, list):
        raise ValueError("수급 응답 형식이 예상과 다름 (목록이 아님)")
    out = []
    for r in rows:
        d = str((r or {}).get("bizdate") or "")
        f, o, p = (_num(r.get(k)) for k in ("foreignerPureBuyQuant", "organPureBuyQuant", "individualPureBuyQuant"))
        if len(d) == 8 and d.isdigit() and None not in (f, o, p):
            out.append((int(d), f, o, p))
    if rows and not out:
        raise ValueError("수급 응답에서 날짜·순매수 수량을 읽지 못함 (형식 변경?)")
    return out


def _load() -> dict:
    global _data
    if _data is None:
        try:
            with open(_FILE, "rb") as f:
                _data = pickle.load(f)
        except Exception:
            _data = {}
    return _data


def _save():
    try:
        _FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _FILE.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump(_load(), f, protocol=4)
        tmp.replace(_FILE)
    except OSError as e:
        print(f"[flow_history] 저장 실패: {e}")


def _merge(old: dict | None, rows: list, fetched: str) -> dict:
    by = {}
    if old and len(old.get("d", [])):
        for d, f, o, p in zip(old["d"], old["f"], old["o"], old["p"]):
            by[int(d)] = (float(f), float(o), float(p))
    for d, f, o, p in rows:
        by[d] = (f, o, p)                      # 새로 받은 값이 우선 (정정 반영)
    ds = sorted(by)[-HIST_DAYS - PAGE:]
    return {"d": np.array(ds, dtype=np.int32),
            "f": np.array([by[d][0] for d in ds], dtype=np.float32),
            "o": np.array([by[d][1] for d in ds], dtype=np.float32),
            "p": np.array([by[d][2] for d in ds], dtype=np.float32), "fetched": fetched}


async def _fetch_impl(client: httpx.AsyncClient, sym: str, days: int) -> list:
    """최근 days 거래일 (오늘 행 제외). 상장 전까지 가면 빈 응답에서 멈춤"""
    today = int(date.today().strftime("%Y%m%d"))
    out, before = [], None
    while len(out) < days:
        params = {"pageSize": PAGE, **({"bizdate": before} if before else {})}
        r = await client.get(URL.format(sym=sym), params=params)
        if r.status_code != 200:
            raise RuntimeError(f"네이버 HTTP {r.status_code}")
        rows = parse(r.json())
        if not rows:
            break
        out += [x for x in rows if x[0] < today]
        before = min(x[0] for x in rows)
        await asyncio.sleep(PAUSE)
        if len(rows) < PAGE:
            break
    return out


fetch = _fetch_impl      # 테스트는 이것만 가짜로 바꿈 (진짜 동작은 _fetch_impl 로 검사)


def todo(symbols: list, today: str | None = None) -> list:
    """받아야 할 종목: 기록 없음 · REFRESH_DAYS 지남 (그날 실패한 종목은 빼고)"""
    today = today or date.today().isoformat()
    cut = (date.fromisoformat(today) - timedelta(days=REFRESH_DAYS)).isoformat()
    d = _load()
    return [s for s in symbols if (d.get(s) or {}).get("tried") != today
            and ((d.get(s) or {}).get("fetched") or "") < cut]


async def refresh(symbols: list) -> dict:
    """대상 종목 과거 수급 받기 (기록 없으면 HIST_DAYS, 있으면 최근 60일). 이미 실행 중이면 상태만"""
    if _lock.locked():
        return status()
    async with _lock:
        data, today = _load(), date.today().isoformat()
        work = todo(symbols, today)
        _status.update(running=True, done=0, total=len(work), errors=0, error_samples=[], message=None,
                       started_at=datetime.now().isoformat(timespec="seconds"), finished_at=None)
        sem = asyncio.Semaphore(CONC)

        async def one(client, s):
            async with sem:
                try:
                    old = data.get(s)
                    have = old is not None and len(old.get("d", [])) > 0
                    rows = await fetch(client, s, PAGE if have else HIST_DAYS)
                    data[s] = _merge(old if have else None, rows, today)
                except Exception as e:
                    _status["errors"] += 1
                    if len(_status["error_samples"]) < 5:
                        _status["error_samples"].append(f"{s}: {str(e)[:120]}")
                    data[s] = {**(data.get(s) or {}), "tried": today, "error": str(e)[:120]}
                finally:
                    _status["done"] += 1
                    if _status["done"] % 300 == 0:
                        await asyncio.get_event_loop().run_in_executor(None, _save)

        try:
            if work:
                async with httpx.AsyncClient(headers=_UA, timeout=10.0, follow_redirects=True) as client:
                    await asyncio.gather(*[one(client, s) for s in work])
                await asyncio.get_event_loop().run_in_executor(None, _save)
            ok = _status["done"] - _status["errors"]
            _status["message"] = f"{ok}/{len(work)}종목 과거 수급 갱신" + (f" · 실패 {_status['errors']}건" if _status["errors"] else "")
            if work and ok == 0:
                _status["message"] = "실패: 과거 수급을 하나도 못 받음 — " + " / ".join(_status["error_samples"][:2])
            if work:
                print(f"[flow_history] {_status['message']}")
        finally:
            _status.update(running=False, finished_at=datetime.now().isoformat(timespec="seconds"))
        return status()


_DSTR: dict = {}


def _dstr(d: int) -> str:
    s = _DSTR.get(d)
    if s is None:
        s = _DSTR[d] = f"{d // 10000:04d}-{d // 100 % 100:02d}-{d % 100:02d}"
    return s


def series(symbol: str) -> dict:
    """{YYYY-MM-DD: (외국인, 기관)} — 퀀트 수급 요인용"""
    e = _load().get(symbol) or {}
    if not len(e.get("d", [])):
        return {}
    return {_dstr(d): (f, o) for d, f, o in zip(e["d"].tolist(), e["f"].tolist(), e["o"].tolist())}


def status() -> dict:
    d = _load()
    full = [v for v in d.values() if len(v.get("d", []))]
    return {**_status, "symbols": len(full),
            "from": min((int(v["d"][0]) for v in full), default=None),
            "last": max((v.get("fetched") or "" for v in full), default=None)}
