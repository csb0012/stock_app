# PC 앱 (Windows exe) — `desktop/`

사용자 결정 2026-12-16: **주소 연결형**. exe 는 창 하나만 띄우고, 화면·기능은 전부 서버에서 받아 온다.

- 연결할 곳: **클라우드 서버**(`https://내이름.duckdns.org`) 또는 **이 PC 에서 켠 앱**(`http://localhost:5173` — `start-docker.bat`·`start.bat` 으로 먼저 켬)
- 그래서 **서버(백엔드·화면)를 업데이트하면 exe 를 다시 설치하지 않아도 새 기능이 바로 보인다.** exe 를 다시 만드는 건 `desktop/` 폴더를 고쳤을 때만.
- 파이썬·DB·KIS 키는 exe 안에 없다 (클라우드와 같은 KIS 키로 두 곳에서 동시에 돌리는 문제가 생기지 않음).

## 설치·사용

1. 사용자 PC 에서 `desktop\build-exe.bat` 더블클릭 → 앱 폴더(`dist\win-unpacked`)를 만들어 `%LOCALAPPDATA%\Programs\StockApp` 에 복사하고 **바탕 화면에 StockApp 아이콘** (관리자 권한 필요 없음).
   - 새 버전: 최신 코드를 받고(`git pull`) 같은 bat 을 다시 — 같은 자리에 덮어씀 (켜져 있으면 먼저 닫기). 설정은 `%APPDATA%\StockApp` 에 있어 그대로.
   - 서명하지 않은 exe 라 Windows 가 "Windows의 PC 보호" 창을 띄우면 **추가 정보 → 실행**.
   - 한 파일 portable(`npm run dist:portable`)·설치형(`npm run dist:setup`, Windows PC 에서만)도 만들 수 있지만, **portable 은 회사 PC 에서 화면 CSS 가 글자로 보였음** (아래 주의).
2. 처음 켜면 **어느 서버에 연결할까요?** → 클라우드 주소(예: `mystock.duckdns.org`)를 넣고 **연결**, 또는 **이 PC 에서 켠 앱** 버튼.
   - 인터넷 주소는 `https` 만 받는다 (http 면 접속 비밀번호가 그대로 보임). `http` 는 이 PC(localhost·127.0.0.1)만.
3. 클라우드면 **접속 비밀번호** 창 (서버 설치 때 정한 Caddy 비밀번호 — 앱 로그인과 다름). '이 PC 에 기억' 을 켜면 Windows 암호화(DPAPI)로 저장.
   서버에서 비밀번호를 바꿨으면 저장값이 틀린 걸 알아채고 지운 뒤 다시 묻는다.
4. 그다음은 웹과 같은 앱 로그인 화면 (12시간 유지 — 창을 닫아도 남음).

메뉴: **앱** (홈 화면 Alt+Home · 새로고침 F5 · 뒤로/앞으로 Alt+←/→ · 서버 주소 바꾸기 · 저장된 접속 비밀번호 지우기 · 종료) / 편집 / 보기 (확대·축소·전체 화면·개발자 도구) / 도움말 (버전·연결된 서버).

- 앱 밖 링크(뉴스 원문 등)는 기본 브라우저로 연다 (http(s) 만 — `file:`·다른 프로그램 주소는 무시).
- 서버에 연결이 안 되면 이유(서버 꺼짐·주소 못 찾음·인증서 등) + 할 일 + **다시 시도 / 서버 주소 바꾸기** 화면.
- 설정 위치: `%APPDATA%\StockApp\config.json` (주소·창 위치), `auth.bin` (암호화된 접속 비밀번호). 지우기: exe 파일과 이 폴더를 삭제 (설치형이면 설정 → 앱 → StockApp 제거).
- 휴대폰 ntfy 알림 링크는 그대로 휴대폰 브라우저에서 열린다 (exe 와 무관).

## 파일

| 파일 | 하는 일 |
|---|---|
| `desktop/main.js` | Electron 메인: 창(위치 기억·한 개만 실행) · 메뉴 · 접속 비밀번호(`login` 이벤트 → `pages/login.html`, safeStorage 저장) · 창 안 이동은 연결한 서버와 안내 화면만(`will-navigate`·`will-redirect`), 새 창 링크는 같은 서버면 창 안·밖이면 기본 브라우저 · 연결 실패 → `pages/error.html` |
| `desktop/lib.js` | Electron 없는 순수 함수 (주소 정리·같은 사이트·밖 링크·안내 화면 판별·오류 문구·설정 읽기/저장·창 위치) — 단위 테스트 대상 |
| `desktop/preload.js` | 안내 화면(`file://`)에만 `window.desktop`(주소 저장·다시 시도·로그인 결과) 노출. 서버 화면에는 아무것도 안 붙임 |
| `desktop/pages/` | 연결 설정 · 연결 실패 · 접속 비밀번호 화면 (CSP `script-src 'self'`, 색은 웹앱 index.css 와 같은 값, 밝은/어두운 모드) |
| `desktop/builder.config.js` | exe 만들기 설정 (`npm run dist` 가 `--config builder.config.js` 로 읽음 — **`electron-builder.js` 라는 이름은 금지**: Windows 가 그 파일을 진짜 명령보다 먼저 실행해 exe 를 안 만들고 조용히 끝남). exe 아이콘·버전 정보는 모두 `build/after-pack.js` (electron-builder 자체 방식 `signAndEditExecutable` 은 끔 — winCodeSign 압축의 심볼릭 링크 때문에 관리자 권한·개발자 모드 없는 PC 에서 실패) |
| `desktop/build/` | 아이콘(`icon.png`·`icon.ico`), `after-pack.js` — Windows(또는 wine 되는 Docker `USE_WINE=1`)에서 만들면 Electron 공식 rcedit(npm `rcedit`, 실패해도 경고만 하고 기본 아이콘으로 exe 를 만듦), Linux 에서 만들면 resedit (Windows 실행 미확인) |
| `desktop/test/lib.test.js` | 단위 테스트 (`npm test`, node 만 — `scripts/check.sh` 5단계) |
| `desktop/test/app.e2e.js` | 실제 Electron 을 띄워 흐름 시험 (`npm run test:app`, Playwright · Linux 는 `xvfb-run`) — 가짜 서버(Caddy basic auth 흉내)로 연결 설정 → 비밀번호 틀림/맞음/기억 → 링크 → 서버 꺼짐 → 다시 켜기 → 취소 |
| `desktop/build-exe.bat` | Windows 에서 앱 만들기 + `%LOCALAPPDATA%\Programs\StockApp` 복사 + 바탕 화면 바로 가기 — Node 있으면 그대로, 없으면 Docker(`electronuserland/builder:wine`). 앱이 실제로 생겼을 때만 '완료' |

## exe 만들기

- 기본 = **폴더** (`npm run dist` → `desktop/dist/win-unpacked/StockApp.exe` + 파일들, 2026-12-16 부터). 이 저장소의 Claude Code 환경(Linux)에서도 wine 없이 만들어짐.
  exe 아이콘·버전 정보: `build/after-pack.js` — Windows 에서 만들면 공식 rcedit(npm), Linux 에서 만들면 resedit.
- **주의 (2026-12-16 사용자 회사 PC)**: 1.0.0 (Windows 에서 만듦, 아이콘은 resedit, **portable**) 을 켜니 화면·개발자 도구의 CSS 가 글자로 보임(브라우저 기본 화면 규칙을 못 읽는 증상).
  1.0.1 (Windows 에서 만듦, 아이콘은 rcedit) 의 **`win-unpacked\StockApp.exe` 는 정상** → 기본을 폴더로. portable(켤 때마다 %TEMP% 에 풀어서 실행)과 resedit 중 어느 쪽 탓인지는 가리지 않음.
  Linux 에서 resedit 로 만든 앱은 Windows 에서 켠 적이 없으니 사용자에게 주지 않는다 (Windows 에서 `build-exe.bat` 로 만들게 안내).
- portable = `npm run dist:portable` · 설치형 = `npm run dist:setup` (NSIS, 제거 프로그램 포함) — 설치형은 **Windows PC 에서만** (Linux 는 32비트 wine 필요, 이 클라우드 환경 wine 은 멈춤).
- Windows PC: `desktop\build-exe.bat` 더블클릭 (Node 있으면 그대로, 없으면 Docker `electronuserland/builder:wine` + `USE_WINE=1` 로 rcedit)
- 결과 exe 는 git 에 올리지 않는다 (`desktop/.gitignore`). 사용자에게는 파일로 전달.
- 버전: `desktop/package.json` 의 `version` — `desktop/` 를 고쳐 새 exe 를 만들 때 올린다 (설정은 %APPDATA% 에 있어 exe 를 바꿔도 유지).

## 앞으로 작업할 때 (exe 도 같이 — 사용자 요청 2026-12-16)

- **화면(frontend)·API(backend)만 고쳤으면 exe 는 다시 만들 필요 없다.** 서버를 업데이트하면 exe 에도 바로 보인다. PROGRESS `검증:` 줄에 "PC 앱: 다시 만들 필요 없음" 정도로 적는다.
- 아래를 바꾸면 **PC 앱도 확인**한다 (`cd desktop && npm test && xvfb-run -a npm run test:app`):
  - 새 창으로 여는 링크·`window.open`·파일 내려받기 방식, 사이트 밖으로 나가는 이동(외부 로그인 등)
  - 로그인 토큰 헤더·Caddy 접속 비밀번호(basic auth)·CSP·HTTPS 설정 (`deploy/Caddyfile`)
  - 이 PC 실행 주소·포트(5173) — 바뀌면 `desktop/lib.js` 의 `LOCAL_URL` 도
- `desktop/` 를 고쳤으면: 단위·흐름 테스트 → `version` 올림 → push → 사용자가 `git pull` 후 `desktop\build-exe.bat` 로 다시 만듦 (같은 자리에 덮어써 설정 유지) → PROGRESS 기록.
