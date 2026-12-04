"""한국투자증권 KIS API 서비스

- 모든 호출은 _get() 을 거친다: 초당 호출 제한, HTTP 오류, KIS 응답 오류(rt_cd != "0")를
  KISError 로 올려 보낸다. 실패를 빈 목록으로 숨기지 않는다.
"""
import time
import json
import hashlib
import asyncio
import contextvars
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

import httpx

from app.core.config import settings

KIS_REAL_BASE = "https://openapi.koreainvestment.com:9443"
KIS_MOCK_BASE = "https://openapivts.koreainvestment.com:29443"


# 발급받은 토큰 저장 파일 (git 제외)
_TOKEN_FILE = Path(__file__).resolve().parents[2] / ".kis_token.json"
# 이 앱이 KIS 에서 토큰·접속키를 받은 기록 (git 제외) — KIS 가 보내는 '토큰 발급' 알림과 비교용.
# 여기 없는 시각에 발급 알림이 오면 다른 곳에서 내 앱키를 쓰는 것 → KIS 에서 앱키 재발급
_ISSUE_LOG = Path(__file__).resolve().parents[2] / ".kis_issue_log.json"
ISSUE_KEEP = 50


def server_label(base_url: str) -> str:
    return "모의투자" if "openapivts" in (base_url or "") else "실서버"


def record_issue(kind: str, base_url: str, why: str = "", path: Path | None = None):
    """토큰·접속키를 새로 받은 기록 (시각·종류·서버·이유) — 키·토큰 값은 안 적음. 실패해도 앱은 계속"""
    path = path or _ISSUE_LOG
    try:
        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            items = []
        items.append({"at": datetime.now().isoformat(timespec="seconds"), "kind": kind, "server": server_label(base_url), "why": why})
        path.write_text(json.dumps(items[-ISSUE_KEEP:], ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print(f"[kis] 발급 기록 저장 실패: {e}")


def issue_history(path: Path | None = None) -> list:
    """최근 발급 기록 (최신 먼저)"""
    try:
        return list(reversed(json.loads((path or _ISSUE_LOG).read_text(encoding="utf-8"))))
    except (FileNotFoundError, ValueError, OSError):
        return []


# 백그라운드 작업(자동 예측 기록·추천 미리 계산·백테스트·수급 수집) 표시.
# 이 표시가 있는 호출은 화면 요청이 KIS 호출 차례를 기다리는 동안 양보한다
# → 백그라운드가 종목 수십 개를 받는 중에도 대시보드·관심종목 조회가 그 뒤에 줄 서지 않음.
_background = contextvars.ContextVar("kis_background", default=False)


def mark_background():
    """지금 실행 중인 asyncio 작업(과 거기서 만드는 하위 작업)을 백그라운드 우선순위로"""
    _background.set(True)


class KISError(RuntimeError):
    pass


class KISConnectionError(KISError):
    """KIS 에 연결 못 함·응답 못 받음 (네트워크). maybe_sent = 요청이 KIS 까지 갔을 수도 있음
    (응답 대기 중 시간 초과·연결 끊김) — 주문이면 들어갔을 수 있으니 '결과 모름'으로 다뤄야 함"""

    def __init__(self, msg: str, maybe_sent: bool):
        super().__init__(msg)
        self.maybe_sent = maybe_sent


def _net_error(what: str, e: Exception) -> "KISConnectionError":
    """httpx 연결 오류 → 이유가 보이는 KISError (httpx 는 str(e) 가 빈 문자열인 경우가 많음)"""
    not_sent = isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout))
    kind = "응답 시간 초과" if isinstance(e, httpx.TimeoutException) else "연결 실패"
    detail = f": {str(e)[:150]}" if str(e) else ""
    return KISConnectionError(f"{what} {kind} ({type(e).__name__}{detail}) — 인터넷·방화벽·KIS 점검 시간 확인", maybe_sent=not not_sent)


class KISRateLimitError(KISError):
    """초당 호출 제한(EGW00201)을 재시도 후에도 넘김 — 잠시 뒤 다시 하면 되는 오류"""
    pass


_RATE_RETRIES = 6      # EGW00201 재시도 횟수 (대기 1·2·3·4·5초 → 최대 약 15초 기다림)
_SLOW_SECONDS = 60     # EGW00201 이 나면 이 시간 동안 호출 간격을 2배로


def _int(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _float(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _tv_display(tv: int) -> str:
    return f"{tv // 100_000_000:,}억" if tv >= 100_000_000 else f"{tv // 1_000_000:,}백만"


class KISClient:
    def __init__(self, app_key: str | None = None, app_secret: str | None = None, base_url: str | None = None,
                 token_file: Path | None = None, interval: float | None = None):
        """기본값 = .env 의 시세용 키. 모의투자 주문(kis_order.py)은 모의서버 전용 키로 따로 만든다"""
        self._app_key, self._app_secret = app_key, app_secret
        self.base_url = base_url or (KIS_REAL_BASE if settings.kis_is_real else KIS_MOCK_BASE)
        self._token_file = token_file or _TOKEN_FILE
        self._access_token: Optional[str] = None
        self._token_expires: Optional[datetime] = None
        self._token_lock = asyncio.Lock()
        # 실서버 초당 20건, 모의서버 초당 2건 제한 → 여유 두고 간격 유지
        self._base_interval = interval or (0.07 if self.base_url == KIS_REAL_BASE else 0.55)
        self._min_interval = self._base_interval
        self._slow_until = 0.0
        self._rate_lock = asyncio.Lock()
        self._last_call = 0.0
        self._fg_waiting = 0   # 차례를 기다리는 화면 요청 수
        self._http: Optional[httpx.AsyncClient] = None

    @property
    def app_key(self) -> str:
        return self._app_key or settings.kis_app_key

    @property
    def app_secret(self) -> str:
        return self._app_secret or settings.kis_app_secret

    def _client(self) -> httpx.AsyncClient:
        # 연결 재사용(keep-alive) — 요청마다 새로 TLS 연결을 맺으면 호출당 0.1~0.3초씩 더 걸림
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                timeout=15.0,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=20),
            )
        return self._http

    def _load_saved_token(self):
        """재시작해도 토큰 재사용 (KIS는 토큰 발급이 1분에 1회로 제한되고, 발급에 시간이 걸림)"""
        try:
            saved = json.loads(self._token_file.read_text(encoding="utf-8"))
            if saved.get("key") != self._token_key():
                return
            expires = datetime.fromisoformat(saved["expires"])
            if datetime.now() < expires:
                self._access_token, self._token_expires = saved["token"], expires
        except (FileNotFoundError, ValueError, KeyError):
            pass

    def _token_key(self) -> str:
        return hashlib.sha256(f"{self.base_url}|{self.app_key}".encode()).hexdigest()[:16]

    async def _get_token(self) -> str:
        async with self._token_lock:
            if self._access_token is None:
                self._load_saved_token()
            if self._access_token and self._token_expires and datetime.now() < self._token_expires:
                return self._access_token
            why = getattr(self, "_reissue_why", None) or ("23시간 지나 만료" if self._token_expires else "서버 시작 — 저장된 토큰 없음·만료")
            self._reissue_why = None
            try:
                resp = await self._client().post(
                    f"{self.base_url}/oauth2/tokenP",
                    json={
                        "grant_type": "client_credentials",
                        "appkey": self.app_key,
                        "appsecret": self.app_secret,
                    },
                )
            except httpx.TransportError as e:
                raise _net_error("KIS 토큰 발급", e)
            try:
                data = resp.json() if resp.content else {}
            except ValueError:
                data = {}
            if resp.status_code != 200 or "access_token" not in data:
                raise KISError(
                    f"KIS 토큰 발급 실패 (HTTP {resp.status_code}): "
                    f"{data.get('error_description') or data.get('msg1') or resp.text[:200]}"
                )
            self._access_token = data["access_token"]
            self._token_expires = datetime.now() + timedelta(hours=23)
            record_issue("접근토큰", self.base_url, why)
            self._token_file.write_text(json.dumps({
                "key": self._token_key(), "token": self._access_token,
                "expires": self._token_expires.isoformat(),
            }), encoding="utf-8")
            try:
                self._token_file.chmod(0o600)   # 토큰 = 키와 같은 힘 → 이 계정만 읽기 (Windows 는 무시됨)
            except OSError:
                pass
            return self._access_token

    async def _throttle(self):
        bg = _background.get()
        if not bg:
            self._fg_waiting += 1
        try:
            while True:
                async with self._rate_lock:
                    if not (bg and self._fg_waiting):
                        if self._min_interval != self._base_interval and time.monotonic() > self._slow_until:
                            self._min_interval = self._base_interval  # 제한 걸린 뒤 1분 지나면 원래 속도로
                        wait = self._last_call + self._min_interval - time.monotonic()
                        if wait > 0:
                            await asyncio.sleep(wait)
                        self._last_call = max(self._last_call, time.monotonic())
                        return
                # 백그라운드 호출: 화면 요청이 기다리는 중이면 차례를 넘기고 잠시 뒤 다시
                await asyncio.sleep(self._min_interval)
        finally:
            if not bg:
                self._fg_waiting -= 1

    async def _rate_limited(self, attempt: int):
        """EGW00201: 다른 요청들도 같이 멈추고(한 앱키 기준 제한이라) 점점 길게 기다린 뒤 느린 속도로 재개"""
        wait = float(attempt + 1)
        async with self._rate_lock:
            self._last_call = max(self._last_call, time.monotonic() + wait)
            self._min_interval = self._base_interval * 2
            self._slow_until = time.monotonic() + _SLOW_SECONDS
        print(f"[KIS] 초당 호출 제한 — {wait:.0f}초 후 재시도 ({attempt + 1}/{_RATE_RETRIES - 1})")

    async def _get(self, path: str, tr_id: str, params: dict) -> dict:
        return await self._request("GET", path, tr_id, params=params)

    async def _post(self, path: str, tr_id: str, body: dict) -> dict:
        """주문류 (모의투자 주문 kis_order.py 만 씀). 재시도는 KIS 가 받기 전에 거절한 경우
        (초당 제한 EGW00201·토큰 만료)만이라 주문이 두 번 들어가지 않음"""
        return await self._request("POST", path, tr_id, body=body)

    async def _request(self, method: str, path: str, tr_id: str, params: dict | None = None, body: dict | None = None) -> dict:
        token = await self._get_token()
        headers = {
            "content-type": "application/json",
            "authorization": f"Bearer {token}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": tr_id,
            "custtype": "P",
        }
        for attempt in range(_RATE_RETRIES):
            await self._throttle()
            try:
                if method == "GET":
                    resp = await self._client().get(f"{self.base_url}{path}", headers=headers, params=params)
                else:
                    resp = await self._client().post(f"{self.base_url}{path}", headers=headers, json=body)
            except httpx.TransportError as e:
                raise _net_error(f"KIS {tr_id}", e)
            try:
                data = resp.json() if resp.content else {}
            except ValueError:  # 점검 시간 등 HTML 오류 페이지
                data = {}
            # 초당 호출 초과(EGW00201)는 기다렸다가 재시도
            if data.get("msg_cd") == "EGW00201":
                if attempt < _RATE_RETRIES - 1:
                    await self._rate_limited(attempt)
                    continue
                raise KISRateLimitError(
                    f"KIS {tr_id} 실패 (HTTP {resp.status_code}, EGW00201): "
                    f"{data.get('msg1') or '초당 거래건수를 초과하였습니다.'} ({_RATE_RETRIES - 1}회 재시도 후)"
                )
            # 원장 초당 건수 초과(EGW00215 — 모의투자 잔고·체결 조회에서 나옴)는 조회만 기다렸다가 재시도.
            # 주문(POST)은 다시 보내지 않음 (원장에서 거절된 것이라도 두 번 들어갈 가능성을 남기지 않게)
            if data.get("msg_cd") == "EGW00215" and method == "GET" and attempt < _RATE_RETRIES - 1:
                await self._rate_limited(attempt)
                continue
            # 토큰 만료/무효(EGW00123, EGW00121)는 토큰을 새로 받아 재시도
            if data.get("msg_cd") in ("EGW00123", "EGW00121") and attempt < _RATE_RETRIES - 1:
                self._access_token = None
                self._token_expires = None
                self._token_file.unlink(missing_ok=True)
                self._reissue_why = f"KIS 가 토큰 무효 응답 ({data.get('msg_cd')})"
                headers["authorization"] = f"Bearer {await self._get_token()}"
                continue
            if resp.status_code != 200 or data.get("rt_cd") != "0":
                raise KISError(
                    f"KIS {tr_id} 실패 (HTTP {resp.status_code}, {data.get('msg_cd', '')}): "
                    f"{data.get('msg1') or resp.text[:200]}"
                )
            return data
        raise KISError(f"KIS {tr_id} 실패: 재시도 횟수 초과")

    # ---------------- 국내 ----------------

    async def get_kr_stock_price(self, symbol: str) -> dict:
        """국내 주식 현재가 조회"""
        data = await self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-price", "FHKST01010100",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": symbol},
        )
        o = data.get("output", {})
        return {
            "symbol": symbol,
            "market": "KR",
            "price": _int(o.get("stck_prpr")),
            "change": _int(o.get("prdy_vrss")),
            "change_rate": _float(o.get("prdy_ctrt")),
            "volume": _int(o.get("acml_vol")),
            "open": _int(o.get("stck_oprc")),
            "high": _int(o.get("stck_hgpr")),
            "low": _int(o.get("stck_lwpr")),
            "market_cap": _int(o.get("hts_avls")),
            "per": _float(o.get("per")),
            "pbr": _float(o.get("pbr")),
            "vi": (o.get("vi_cls_code") or "").strip() not in ("", "N", "0"),     # 변동성 완화장치(VI) 발동 중
            "halted": (o.get("temp_stop_yn") or "").strip() == "Y",                # 임시 거래 정지
            "timestamp": datetime.now().isoformat(),
        }

    async def get_kr_chart(self, symbol: str, count: int = 120) -> dict:
        """국내 일봉 + 현재가 정보.

        KIS 일봉 API는 한 번에 최대 100개, 최신순으로 준다 → 필요한 개수만큼 기간을 나눠 받고
        날짜 오름차순(오래된 것 → 최신)으로 정렬해서 돌려준다. 장중이면 오늘 봉의 종가 = 현재가.
        """
        rows: dict = {}
        info: dict = {}
        end = datetime.now()
        for _ in range((count + 99) // 100 + 2):  # 연휴로 구간에 100일이 안 찰 수 있어 여유 1회
            start = end - timedelta(days=150)
            data = await self._get(
                "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice", "FHKST03010100",
                {
                    "FID_COND_MRKT_DIV_CODE": "J",
                    "FID_INPUT_ISCD": symbol,
                    "FID_INPUT_DATE_1": start.strftime("%Y%m%d"),
                    "FID_INPUT_DATE_2": end.strftime("%Y%m%d"),
                    "FID_PERIOD_DIV_CODE": "D",
                    "FID_ORG_ADJ_PRC": "0",  # 0 = 수정주가
                },
            )
            if not info:
                info = data.get("output1", {}) or {}
            batch = [r for r in (data.get("output2") or []) if r.get("stck_bsop_date")]
            for r in batch:
                rows[r["stck_bsop_date"]] = r
            if not batch or len(rows) >= count:
                break
            oldest = min(r["stck_bsop_date"] for r in batch)
            end = datetime.strptime(oldest, "%Y%m%d") - timedelta(days=1)

        candles = []
        for d in sorted(rows):
            r = rows[d]
            close = _int(r.get("stck_clpr"))
            if close <= 0:
                continue
            candles.append({
                "date": f"{d[:4]}-{d[4:6]}-{d[6:]}",
                "open": _int(r.get("stck_oprc")) or close,
                "high": _int(r.get("stck_hgpr")) or close,
                "low": _int(r.get("stck_lwpr")) or close,
                "close": close,
                "volume": _int(r.get("acml_vol")),
            })
        candles = candles[-count:]
        if not candles:
            raise KISError(f"KIS 일봉 데이터 없음: {symbol}")
        return {
            "name": (info.get("hts_kor_isnm") or "").strip(),
            "price": _int(info.get("stck_prpr")) or candles[-1]["close"],
            "change_rate": _float(info.get("prdy_ctrt")),
            "per": _float(info.get("per")),
            "pbr": _float(info.get("pbr")),
            "candles": candles,
        }

    async def get_kr_monthly(self, symbol: str, years: int = 30) -> list:
        """국내 월봉 (수정주가, 오래된 것 → 최신) — 장기 보유 분석용.
        일봉과 같은 API(FHKST03010100)에 기간 구분 M. 한 번에 최대 100개(약 8년)라 기간을 나눠 받음.
        상장 전 구간은 빈 응답 → 거기서 멈춤."""
        rows: dict = {}
        end = datetime.now()
        stop = end - timedelta(days=365 * years)
        while end > stop:
            start = max(stop, end - timedelta(days=365 * 8))
            data = await self._get(
                "/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice", "FHKST03010100",
                {
                    "FID_COND_MRKT_DIV_CODE": "J",
                    "FID_INPUT_ISCD": symbol,
                    "FID_INPUT_DATE_1": start.strftime("%Y%m%d"),
                    "FID_INPUT_DATE_2": end.strftime("%Y%m%d"),
                    "FID_PERIOD_DIV_CODE": "M",
                    "FID_ORG_ADJ_PRC": "0",  # 0 = 수정주가 (액면분할 등 반영)
                },
            )
            batch = [r for r in (data.get("output2") or []) if r.get("stck_bsop_date") and _int(r.get("stck_clpr")) > 0]
            for r in batch:
                rows[r["stck_bsop_date"]] = _int(r["stck_clpr"])
            if not batch:
                break
            oldest = min(r["stck_bsop_date"] for r in batch)
            end = datetime.strptime(oldest, "%Y%m%d") - timedelta(days=1)
        if not rows:
            raise KISError(f"KIS 월봉 데이터 없음: {symbol}")
        return [{"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "close": rows[d]} for d in sorted(rows)]

    async def get_kr_stock_history(self, symbol: str, count: int = 120) -> list:
        """국내 일봉 (오래된 것 → 최신 순)"""
        return (await self.get_kr_chart(symbol, count))["candles"]

    async def _volume_rank(self, market_iscd: str, blng: str) -> list:
        """거래량순위 (FHPST01710000)
        FID_BLNG_CLS_CODE: 0 평균거래량, 1 거래증가율, 2 평균거래회전율, 3 거래금액순, 4 평균거래금액회전율
        """
        data = await self._get(
            "/uapi/domestic-stock/v1/quotations/volume-rank", "FHPST01710000",
            {
                "FID_COND_MRKT_DIV_CODE": "J",
                "FID_COND_SCR_DIV_CODE": "20171",
                "FID_INPUT_ISCD": market_iscd,
                "FID_DIV_CLS_CODE": "0",           # 0 전체 (보통주+우선주)
                "FID_BLNG_CLS_CODE": blng,
                "FID_TRGT_CLS_CODE": "111111111",
                "FID_TRGT_EXLS_CLS_CODE": "0000000000",
                "FID_INPUT_PRICE_1": "",
                "FID_INPUT_PRICE_2": "",
                "FID_VOL_CNT": "",
                "FID_INPUT_DATE_1": "",
            },
        )
        out = []
        for item in data.get("output") or []:
            tv = _int(item.get("acml_tr_pbmn"))
            out.append({
                "symbol": item.get("mksc_shrn_iscd", ""),
                "name": item.get("hts_kor_isnm", ""),
                "market": "KR",
                "price": _int(item.get("stck_prpr")),
                "change_rate": _float(item.get("prdy_ctrt")),
                "volume": _int(item.get("acml_vol")),
                "volume_ratio": _float(item.get("vol_inrt")),
                "trading_value": tv,
                "trading_value_display": _tv_display(tv),
            })
        return out

    async def _fluctuation_rank(self, market_iscd: str, sort: str) -> list:
        """등락률순위 (FHPST01700000) — sort: 0 상승률순, 1 하락률순 (전일 종가 대비)"""
        data = await self._get(
            "/uapi/domestic-stock/v1/ranking/fluctuation", "FHPST01700000",
            {
                "fid_cond_mrkt_div_code": "J",
                "fid_cond_scr_div_code": "20170",
                "fid_input_iscd": market_iscd,
                "fid_rank_sort_cls_code": sort,
                "fid_input_cnt_1": "0",
                "fid_prc_cls_code": "1",  # 1 = 종가대비
                "fid_input_price_1": "",
                "fid_input_price_2": "",
                "fid_vol_cnt": "",
                "fid_trgt_cls_code": "0",
                "fid_trgt_exls_cls_code": "0",
                "fid_div_cls_code": "0",
                "fid_rsfl_rate1": "",
                "fid_rsfl_rate2": "",
            },
        )
        out = []
        for item in data.get("output") or []:
            out.append({
                "symbol": item.get("stck_shrn_iscd", ""),
                "name": item.get("hts_kor_isnm", ""),
                "market": "KR",
                "price": _int(item.get("stck_prpr")),
                "change_rate": _float(item.get("prdy_ctrt")),
                "volume": _int(item.get("acml_vol")),
            })
        return out

    async def _both_markets(self, fn, *args) -> list:
        """KOSPI(0001) + KOSDAQ(1001) 순위를 합친다 (API 한 번에 최대 30개라서)."""
        kospi = await fn("0001", *args)
        kosdaq = await fn("1001", *args)
        seen, merged = set(), []
        for r in kospi + kosdaq:
            if r["symbol"] and r["symbol"] not in seen:
                seen.add(r["symbol"])
                merged.append(r)
        return merged

    async def get_volume_surge_kr(self) -> list:
        """거래량 급증 (거래증가율순)"""
        rows = await self._both_markets(self._volume_rank, "1")
        return sorted(rows, key=lambda r: r["volume_ratio"], reverse=True)

    async def get_trading_value_kr(self) -> list:
        """거래대금 상위"""
        rows = await self._both_markets(self._volume_rank, "3")
        return sorted(rows, key=lambda r: r["trading_value"], reverse=True)

    async def get_gainers_kr(self) -> list:
        rows = await self._both_markets(self._fluctuation_rank, "0")
        return sorted(rows, key=lambda r: r["change_rate"], reverse=True)

    async def get_losers_kr(self) -> list:
        rows = await self._both_markets(self._fluctuation_rank, "1")
        return sorted(rows, key=lambda r: r["change_rate"])

    # ---------------- 해외 ----------------

    async def get_us_stock_price(self, symbol: str, exchange: str = "NAS") -> dict:
        """해외 주식 현재가 조회 (NAS=나스닥, NYS=뉴욕, AMS=아멕스)"""
        data = await self._get(
            "/uapi/overseas-price/v1/quotations/price", "HHDFS00000300",
            {"AUTH": "", "EXCD": exchange, "SYMB": symbol},
        )
        o = data.get("output") or {}
        if isinstance(o, list):
            o = o[0] if o else {}
        change, rate = _float(o.get("diff")), _float(o.get("rate"))
        if o.get("sign") in ("4", "5"):   # 하락인데 부호 없이 오는 경우 (국내 지수와 같은 방식)
            change, rate = -abs(change), -abs(rate)
        return {
            "symbol": symbol,
            "market": "US",
            "price": _float(o.get("last")),
            "change": change,
            "change_rate": rate,
            "volume": _int(o.get("tvol")),
            "open": _float(o.get("open")),
            "high": _float(o.get("high")),
            "low": _float(o.get("low")),
            "timestamp": datetime.now().isoformat(),
        }

    # 미국 주간거래(한국 낮 시간, 블루오션 ATS) 시세 거래소 코드 — 현재가 TR 은 같고 EXCD 만 다름
    DAYTIME_EXCD = {"NAS": "BAQ", "NYS": "BAY", "AMS": "BAA"}

    async def get_us_daytime_price(self, symbol: str, exchange: str = "NAS") -> dict:
        """미국 주간거래 현재가 (HHDFS00000300, EXCD=BAQ/BAY/BAA).
        price 0 = 오늘 주간거래 체결 없음. base = 기준가(직전 정규장 종가)"""
        excd = self.DAYTIME_EXCD.get((exchange or "").upper())
        if not excd:
            raise KISError(f"주간거래 거래소 코드를 모르는 거래소: {exchange}")
        data = await self._get(
            "/uapi/overseas-price/v1/quotations/price", "HHDFS00000300",
            {"AUTH": "", "EXCD": excd, "SYMB": symbol},
        )
        o = data.get("output") or {}
        if isinstance(o, list):
            o = o[0] if o else {}
        return {
            "price": _float(o.get("last")),
            "base": _float(o.get("base")),
            "change": _float(o.get("diff")),
            "change_rate": _float(o.get("rate")),
            "volume": _int(o.get("tvol")),
        }


    async def get_kr_investor(self, symbol: str) -> list:
        """주식현재가 투자자 (FHKST01010900) — 최근 약 30거래일 일별 외국인·기관·개인 순매수 수량
        → [{date, frgn_qty, orgn_qty, prsn_qty}] (오늘 장중처럼 값이 아직 없는 날은 뺌)"""
        data = await self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-investor", "FHKST01010900",
            {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": symbol},
        )
        rows = data.get("output") or []
        if isinstance(rows, dict):
            rows = [rows]
        out = []
        for r in rows:
            d = (r.get("stck_bsop_date") or "").strip()
            vals = [r.get(k) for k in ("frgn_ntby_qty", "orgn_ntby_qty", "prsn_ntby_qty")]
            if len(d) != 8 or all(v in (None, "") for v in vals):
                continue
            out.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "frgn_qty": _float(vals[0]),
                        "orgn_qty": _float(vals[1]), "prsn_qty": _float(vals[2])})
        if rows and not out:
            raise KISError(f"KIS 투자자 응답에 순매수 필드가 없음: {str(rows[0])[:150]}")
        return out

    async def get_kr_multi_price(self, symbols: list) -> dict:
        """관심종목(멀티종목) 시세 (FHKST11300006) — 최대 30종목을 호출 1번에. {코드: {price, change_rate, volume}}"""
        if not symbols or len(symbols) > 30:
            raise ValueError("멀티종목 시세는 1~30종목")
        params = {}
        for i, s in enumerate(symbols, 1):
            params[f"FID_COND_MRKT_DIV_CODE_{i}"] = "J"
            params[f"FID_INPUT_ISCD_{i}"] = s
        data = await self._get("/uapi/domestic-stock/v1/quotations/intstock-multprice", "FHKST11300006", params)
        rows = data.get("output") or []
        if isinstance(rows, dict):
            rows = [rows]
        out = {}
        for r in rows:
            code, price = (r.get("inter_shrn_iscd") or "").strip(), _int(r.get("inter2_prpr"))
            if code and price > 0:
                out[code] = {"price": price, "change_rate": _float(r.get("prdy_ctrt")), "volume": _int(r.get("acml_vol"))}
        return out

    async def get_kr_multi_ohlc(self, symbols: list) -> dict:
        """멀티종목 시세(FHKST11300006)의 오늘 시가·고가·저가·전일 종가까지 — 장중 급변용. {코드: {price, open, high, low, prev_close}}"""
        if not symbols or len(symbols) > 30:
            raise ValueError("멀티종목 시세는 1~30종목")
        params = {}
        for i, s in enumerate(symbols, 1):
            params[f"FID_COND_MRKT_DIV_CODE_{i}"] = "J"
            params[f"FID_INPUT_ISCD_{i}"] = s
        data = await self._get("/uapi/domestic-stock/v1/quotations/intstock-multprice", "FHKST11300006", params)
        rows = data.get("output") or []
        if isinstance(rows, dict):
            rows = [rows]
        out = {}
        for r in rows:
            code = (r.get("inter_shrn_iscd") or "").strip()
            q = {"price": _int(r.get("inter2_prpr")), "open": _int(r.get("inter2_oprc")), "high": _int(r.get("inter2_hgpr")),
                 "low": _int(r.get("inter2_lwpr")), "prev_close": _int(r.get("inter2_prdy_clpr")),
                 "trading_value": _int(r.get("acml_tr_pbmn"))}
            if code and q["price"] > 0:
                out[code] = q
        return out

    async def get_kr_index_ohlc(self, code: str) -> dict:
        """국내 업종 지수(FHPUP02100000)의 현재·시가·고가·저가·전일 종가 — 장중 급변용"""
        data = await self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-index-price", "FHPUP02100000",
            {"FID_COND_MRKT_DIV_CODE": "U", "FID_INPUT_ISCD": code},
        )
        o = data.get("output") or {}
        price, change = _float(o.get("bstp_nmix_prpr")), _float(o.get("bstp_nmix_prdy_vrss"))
        if price <= 0:
            raise KISError(f"KIS 지수({code}) 응답에 현재지수가 없음: {str(o)[:150]}")
        if o.get("prdy_vrss_sign") in ("4", "5"):
            change = -abs(change)
        return {"price": price, "open": _float(o.get("bstp_nmix_oprc")), "high": _float(o.get("bstp_nmix_hgpr")),
                "low": _float(o.get("bstp_nmix_lwpr")), "prev_close": round(price - change, 2)}

    async def get_kr_index(self, code: str) -> dict:
        """국내 업종 현재지수 (FHPUP02100000) — code: 0001 코스피, 1001 코스닥, 2001 코스피200"""
        data = await self._get(
            "/uapi/domestic-stock/v1/quotations/inquire-index-price", "FHPUP02100000",
            {"FID_COND_MRKT_DIV_CODE": "U", "FID_INPUT_ISCD": code},
        )
        o = data.get("output") or {}
        price = _float(o.get("bstp_nmix_prpr"))
        if price <= 0:
            raise KISError(f"KIS 지수({code}) 응답에 현재지수(bstp_nmix_prpr)가 없음: {str(o)[:150]}")
        change, rate = _float(o.get("bstp_nmix_prdy_vrss")), _float(o.get("bstp_nmix_prdy_ctrt"))
        if o.get("prdy_vrss_sign") in ("4", "5"):  # 하한·하락인데 부호 없이 오는 경우
            change, rate = -abs(change), -abs(rate)
        return {"price": price, "change": change, "change_rate": rate}

    async def get_us_valuation(self, symbol: str, exchange: str = "NAS") -> dict:
        """해외주식 현재가상세(HHDFS76200200) — PER·PBR·시가총액 (미국 종목은 yfinance 에 PER 이 없어서)"""
        data = await self._get(
            "/uapi/overseas-price/v1/quotations/price-detail", "HHDFS76200200",
            {"AUTH": "", "EXCD": exchange, "SYMB": symbol},
        )
        o = data.get("output", {}) or {}
        return {"per": _float(o.get("perx")), "pbr": _float(o.get("pbrx")), "market_cap": _float(o.get("tomv"))}


kis_client = KISClient()
