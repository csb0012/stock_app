"""SEC 403(차단) 처리 — 원인 문구·바로 멈춤·User-Agent 설정 점검"""
import httpx
import pytest

from app.services import gurus
from tests.conftest import run

UNDECLARED = "<html><h1>Your Request Originates from an Undeclared Automated Tool</h1>please declare your traffic by updating your user agent</html>"
RATE = "<html><h1>Request Rate Threshold Exceeded</h1></html>"


@pytest.fixture
def no_files(monkeypatch, tmp_path):
    store = {}
    monkeypatch.setattr(gurus, "_read", lambda p, d: store.get(str(p), d))
    monkeypatch.setattr(gurus, "_write", lambda p, v: store.__setitem__(str(p), v))
    monkeypatch.setattr(gurus.asyncio, "sleep", _nosleep)
    monkeypatch.setattr(gurus, "_result", None)
    return store


async def _nosleep(*_a, **_k):
    return None


def _transport(body, calls, status=403):
    def handler(req):
        calls.append(str(req.url))
        return httpx.Response(status, text=body)
    return httpx.MockTransport(handler)


def _patch_client(monkeypatch, transport):
    real = httpx.AsyncClient

    def make(*a, **k):
        k["transport"] = transport
        return real(*a, **k)
    monkeypatch.setattr(gurus.httpx, "AsyncClient", make)


def test_block_reason_by_body(monkeypatch):
    monkeypatch.setattr(gurus.settings, "sec_user_agent", "", raising=False)
    a = gurus.sec_block_reason(403, UNDECLARED)
    assert "SEC HTTP 403" in a and "User-Agent" in a and "SEC_USER_AGENT" in a and "비어 있음" in a
    r = gurus.sec_block_reason(403, RATE)
    assert "요청이 너무 많아" in r and "1시간 뒤" in r
    o = gurus.sec_block_reason(403, "")
    assert "IP" in o
    assert "너무 많아" in gurus.sec_block_reason(429, "request rate threshold")


def test_ua_problem_and_fallback(monkeypatch):
    assert gurus.ua_problem("") is None
    assert gurus.ua_problem("Hong GilDong hong@naver.com") is None
    assert "한글" in gurus.ua_problem("홍길동 hong@naver.com")
    assert "이메일" in gurus.ua_problem("StockApp")
    assert "예시" in gurus.ua_problem("StockApp me@example.com")
    assert "예시" in gurus.ua_problem("StockApp 내이메일@example.com") or "한글" in gurus.ua_problem("StockApp 내이메일@example.com")
    # 잘못된 값(한글·이메일 없음)은 헤더로 안 보내고 기본값
    for bad in ("홍길동 hong@naver.com", "StockApp", ""):
        monkeypatch.setattr(gurus.settings, "sec_user_agent", bad, raising=False)
        assert gurus._ua() == gurus.DEFAULT_UA
    # 이메일만 적으면 앱 이름을 앞에 붙여 '이름 이메일' 형식으로
    monkeypatch.setattr(gurus.settings, "sec_user_agent", "someone@naver.com", raising=False)
    assert gurus._ua() == "StockApp/1.0 personal-research someone@naver.com"
    assert gurus.ua_problem("someone@naver.com") is None
    monkeypatch.setattr(gurus.settings, "sec_user_agent", " Hong GilDong hong@naver.com ", raising=False)
    assert gurus._ua() == "Hong GilDong hong@naver.com"
    st = gurus.status()
    assert st["sec_user_agent"] == {"set": True, "problem": None}


def test_sec_get_raises_blocked_with_reason():
    calls = []

    async def go():
        async with httpx.AsyncClient(transport=_transport(UNDECLARED, calls)) as c:
            await gurus._sec_get(c, "https://data.sec.gov/submissions/CIK0001067983.json")
    with pytest.raises(gurus.SecBlocked) as e:
        run(go())
    assert "User-Agent" in str(e.value)


def test_refresh_stops_after_first_403(monkeypatch, no_files):
    """차단되면 33명을 다 부르지 않고 첫 요청에서 멈춤 + 원인이 실패 문구에 들어감"""
    calls = []
    _patch_client(monkeypatch, _transport(UNDECLARED, calls))
    monkeypatch.setattr(gurus.settings, "sec_user_agent", "", raising=False)
    st = run(gurus.refresh())
    assert len(calls) == 1, calls
    assert st["message"].startswith("실패: SEC 13F 를 하나도 못 받음")
    assert "User-Agent" in st["message"] and "SEC_USER_AGENT" in st["message"]
    assert not st["running"]


def test_refresh_other_http_error_keeps_going(monkeypatch, no_files):
    """403 이 아닌 일시 오류(500)는 대가마다 따로 — 계속 다음 대가 시도"""
    calls = []
    _patch_client(monkeypatch, _transport("err", calls, status=500))
    st = run(gurus.refresh())
    assert len(calls) == len(gurus.GURUS)
    assert "SEC HTTP 500" in st["message"]
