# 환경변수 (backend/.env)

<!-- CLAUDE.md 에서 옮긴 내용 (2026-12-01 — CLAUDE.md 를 짧게: 매 작업에 필요한 규칙만 CLAUDE.md 에) -->

| 변수 | 필수 | 용도 |
|---|---|---|
| `KIS_APP_KEY` / `KIS_APP_SECRET` | 필수 | KIS OAuth 토큰 — 없거나 예시값이면 서버가 시작되지 않음 |
| `KIS_ACCOUNT_NO` | 필수 | 증권 계좌번호 (위와 동일하게 필수 검증) |
| `KIS_IS_REAL` | — | `false` = 모의서버, `true` = 실서버 |
| `KIS_MOCK_APP_KEY`·`KIS_MOCK_APP_SECRET`·`KIS_MOCK_ACCOUNT_NO` | 선택 | KIS 모의투자 주문(AI 제안 → 관리자 승인, 국내·미국 같은 계좌) 전용 키·계좌 — 비우면 주문 기능 꺼짐. `KIS_IS_REAL=false` 면 비워 둬도 시세용 키·계좌를 씀. 실거래 서버로는 주문 안 함 (`docs/kis-mock-trading.md`) |
| `NTFY_TOPIC`·`NTFY_SERVER`·`NTFY_TOKEN`·`NTFY_CLICK_URL` | 선택 | 휴대폰 푸시(ntfy 앱, 날씨 알림과 같은 JSON 방식·다른 주제) — KIS 모의투자 제안·체결·막힘·정지. 주제를 비우면 끔. 주제 이름은 비밀처럼(로그·화면·오류에 안 냄). 알림을 누르면 웹 `/kis?order=번호` — 사이트 주소 = `NTFY_CLICK_URL`(주소 부분만) 또는 클라우드 `DOMAIN`(docker-compose.cloud.yml 이 deploy/.env 를 backend 에도 넘김) |
| `SECRET_KEY` | 권장 | JWT 서명 키 — 예시값이면 무작위 키를 만들어 `backend/.secret_key` 에 저장해 사용 |
| `TOTP_ISSUER` | — | Google Authenticator 에 보이는 이름 (기본 `StockApp`) |
| `FINNHUB_API_KEY` | 선택 | 미국 종목 애널리스트 의견·실적 요인 (경제 캘린더는 Finnhub 유료라 안 씀) |
| `DART_API_KEY` | 선택 | 국내 종목 최근 공시 요인 (opendart.fss.or.kr) |
| `FRED_API_KEY` | 선택 | 거시환경 요인 (VIX·하이일드 스프레드·금리) + 경제 캘린더 일정·발표값 |
| `SEC_USER_AGENT` | 선택 | 투자 대가(SEC 13F) 요청의 User-Agent — SEC 는 '이름 이메일' 을 요구 (영문, 예: `Hong GilDong hong@naver.com`. 비우면 앱 이름 + 예시 주소 — 403 이면 넣기). 키는 필요 없음 |
| `SMTP_HOST`·`SMTP_PORT`·`SMTP_USER`·`SMTP_PASSWORD`·`SMTP_FROM` | 선택 | 회원가입·비밀번호 찾기·이메일 변경 인증 코드 메일 (네이버 smtp.naver.com 465). 없으면 그 기능만 503 |
| `SMS_API_KEY`·`SMS_API_SECRET`·`SMS_FROM`·`SMS_DAILY_LIMIT` | 선택 | 휴대폰 문자 인증 (솔라피 solapi.com, SMS_FROM = 등록한 발신번호, 하루 기본 50건). 없으면 휴대폰 인증만 503 |
| `SIGNUP_OPEN` | — | 기본 true. false 면 가입 자체를 막음 (초대 코드가 있어도) |
| `INVITE_ONLY` | — | 기본 true — 관리자가 만든 1회용 초대 코드 + 이메일/휴대폰 인증이 있어야 가입. false = 인증만 하면 누구나 (예전 방식) |
| `REQUIRE_TOTP` | — | 기본 true — 2단계 인증(Google Authenticator) 필수. 안 켠 계정은 2단계 등록 API·/me·비밀번호 변경·로그아웃만 되고 나머지는 403 + `X-Totp-Required` |
| `PWNED_CHECK` | — | 기본 true — 가입·비밀번호 변경 때 유출 비밀번호(HIBP, 해시 앞 5글자만 전송) 거부, 로그인 때 경고 |
| `LOGIN_ALERT` | — | 기본 true — 처음 보는 IP 로그인·계정 잠금을 인증된 이메일로 알림 (SMTP 설정 있을 때) |

예시 파일: `backend/.env.example`. 설치 방법별 위치는 `docs/setup-*.md`.
