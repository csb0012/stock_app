# 인증 · 보안 · 관리자 · KIS 주문 결정 사항

<!-- CLAUDE.md 에서 옮긴 내용 (2026-12-01 — CLAUDE.md 를 짧게: 매 작업에 필요한 규칙만 CLAUDE.md 에) -->

- JWT를 `localStorage`에 저장, **`X-Access-Token` 헤더**로 전송 (백엔드는 `Authorization: Bearer` 도 받음 — API 문서·스크립트용).
  클라우드에선 `Authorization` 헤더를 Caddy 접속 비밀번호(basic auth)가 쓰므로 화면이 거기에 토큰을 넣으면 안 됨.
- 유출 비밀번호(HIBP) 가입·변경 거부 + 로그인 경고(`password_leaked`, 상단 빨간 띠), 계정별 잠금(15분 안 10번 → 15분, 어느 IP 든),
  처음 보는 IP 로그인·잠금 알림 메일, 2단계 코드 재사용 불가(`totp_last_step`). IP 는 X-Forwarded-For **맨 뒤** 값 (맨 앞은 위조 가능).
- Caddy 응답 헤더: CSP(`script-src 'self'` — 페이지 안 스크립트 금지라 테마 초기화는 `frontend/public/theme-init.js`), Permissions-Policy, COOP, HSTS, X-Frame-Options.
  CSP 를 바꾸면 화면 테스트(`smoke.mjs` 가 Caddyfile 의 CSP 를 그대로 걸고 화면을 엶)로 확인.
- **관리자 페이지와 일반 화면 분리** (사용자 결정 2026-11-25): 관리 기능은 /admin · /kis (사이드바 '관리자 전용', AdminRoute + 서버 get_admin). 마이페이지엔 링크만.
- **KIS 모의투자 주문은 AI 자동 매매가 기본** (사용자 결정 2026-11-30 — 모의투자는 승인·2단계 없이 AI 판단만으로. 예전 결정 2026-11-25 'AI 제안 → 내가 승인' 은
  설정 '`auto_trade`' 를 0 으로 끄면 그대로). 켜져 있으면 AI 제안(매수·매도·물타기·목표가 매도·장중 매수)이 바로 approved(decided_by 없음 = AI) → 아래 장중 조건·안전장치를 거쳐 주문,
  끄기 전 남은 승인 대기도 tick 이 auto_approve_left. 설정 저장·다시 시작은 여전히 2단계 코드. 모의투자 서버 전용 — `docs/kis-mock-trading.md`.
  KIS 토큰·웹소켓 접속키 발급은 `kis_api.record_issue` → `backend/.kis_issue_log.json` → /kis 'KIS 키 사용 기록' (KIS 발급 알림과 비교, 값은 안 적음). 접속키는 `backend/.kis_ws_key.json` 에 저장해 재시작 때 재사용.
  승인한 매수는 장중에 조건이 맞을 때 지정가로, **손절가 도달 매도·급변 때 매수 취소는 승인 없이 자동 + 휴대폰 알림** (사용자 결정 2026-11-26). 목표가 매도는 제안(승인 필요).
  **장중에도 AI 가 정해진 시각에 다시 판단해 새 매수를 제안** (사용자 결정 2026-11-26 — 제안만, 승인해야 삼. 종가로 검증된 AI 의 장중 근사라 덜 검증됨)
- 회원가입은 **관리자가 준 초대 코드 + 이메일 또는 휴대폰 6자리 인증** (사용자 결정, 2026-11-25 — 믿는 사람만. 예전 '누구나'는 `INVITE_ONLY=false`).
  초대 코드가 틀리면 메일·문자를 안 보내고 IP 실패 횟수에 넣음(5번 → 15분 차단). 관리자 = 처음 만든 계정. `SIGNUP_OPEN=false` 로 초대 가입까지 막을 수 있음.
- **2단계 인증 필수** (`REQUIRE_TOTP`, 사용자 결정 2026-11-25): `get_current_user` = `get_user_before_totp` + 2단계 확인. 등록 전 토큰으로는 /me·setup/enable-totp·비밀번호 변경·logout-all 만.
  2단계 필수면 '끄기'는 '휴대폰 바꾸기'(지우면 바로 다시 등록해야 함). 로그인 유지 12시간 (`access_token_expire_minutes=720`).
  서버에서 직접: `create_admin.py <아이디> <비밀번호>` (관리자가 없으면 관리자), `--invite [메모]`, `--admin <아이디>`,
  `--reset-password <아이디> <새 비밀번호>` (이메일 없는 예전 계정), `--reset-totp <아이디>` (휴대폰 분실).
- 비밀번호를 바꾸면(변경·찾기·서버 명령) 그 전에 발급된 토큰은 무효 (토큰 pwv ≠ password_changed_at). 마이페이지 '모든 기기에서 로그아웃'도 같음 (sev ≠ session_epoch).
- 백엔드는 `127.0.0.1` 에만 바인딩 (같은 네트워크의 다른 PC 접속 차단). 클라우드에선 backend 는 공개하지 않고 Caddy(80/443)만 공개 — Caddy basic auth(`deploy/auth.caddy`, git 제외) 한 겹 + 앱 로그인.
- 로그인 5회 실패(10분 안) → 그 IP 15분 차단 (`auth.py`, X-Forwarded-For 맨 뒤 값 기준) + 계정별 10회(15분 안) → 그 계정 15분 잠금.
- TOTP(Google Authenticator): 필수(기본). 등록 `/api/auth/setup-totp` → `/api/auth/enable-totp`, 휴대폰 바꾸기 `/disable-totp`(현재 코드). 등록하면 인증된 이메일로 알림.
