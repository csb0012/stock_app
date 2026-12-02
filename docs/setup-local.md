# 설치·실행 — 직접 설치 방식 (회사 PC)

Python 3.13 과 Node.js 를 PC에 직접 설치하고, 가상환경(venv)에서 실행한다.

> Python 버전 맞추기가 번거로우면 [setup-docker.md](setup-docker.md) (Docker 방식) — 두 방법을 섞지 말 것.

---

## 처음 한 번 (설치)

### 1. 프로그램 3개 설치 — Git, Python 3.13, Node.js LTS
PowerShell 에서 (Visual Studio 는 필요 없음):
```powershell
winget install --id Git.Git -e
```
```powershell
winget install --id Python.Python.3.13 -e
```
```powershell
winget install --id OpenJS.NodeJS.LTS -e
```
`winget` 이 없으면 직접 설치: Git for Windows / Python 3.13 (설치 첫 화면 **"Add python.exe to PATH" 체크**) / Node.js LTS.

PowerShell 을 **새로 열고** 확인:
```powershell
git --version
python --version
node --version
```

### 2. 코드 받기
```powershell
mkdir C:\claude
cd C:\claude
git clone -b claude/dazzling-darwin-et76zj https://github.com/csb0012/stock_app.git
```

### 3. 비밀·데이터 파일 → `C:\claude\stock_app\backend\`
- 다른 PC에서 옮길 때: `.env`, `stock_app.db`, `.secret_key`(있으면) 복사
- 처음 만드는 경우: `backend\.env.example` 을 `backend\.env` 로 복사해서 KIS 키·계좌번호 입력
- (선택) 회원가입·비밀번호 찾기 메일·문자를 쓰려면 `.env` 의 `SMTP_*`·`SMS_*` 입력 — 설정 방법은 `docs/setup-cloud.md` 7-1(네이버 메일)·7-2(솔라피 문자)

### 4. 백엔드 패키지 — 가상환경은 루트 `C:\claude\stock_app\.venv`
```powershell
cd C:\claude\stock_app
python -m venv .venv
.venv\Scripts\Activate
cd backend
pip install -r requirements.txt
```
`Activate` 에서 "스크립트를 실행할 수 없습니다" 가 나오면 한 번만:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
DB 를 안 옮겼다면 계정 만들기 (가상환경 켜진 상태, backend 폴더에서):
```powershell
python create_admin.py <아이디> <비밀번호>
```

처음 로그인하면 **2단계 인증(Google Authenticator) 등록 화면**이 먼저 나온다 (필수) — 휴대폰 앱으로 QR 을 스캔해 6자리를 입력해야 다른 화면을 쓸 수 있다. 처음 만든 계정이 관리자다 — 왼쪽 메뉴 맨 아래 **관리자 전용**(관리자 페이지: 회원·초대 코드·보안 기록 / KIS 모의투자 주문)이 관리자에게만 보인다.
KIS 모의투자 주문(AI 제안 → 내가 승인)을 쓰려면 `backend/.env` 에 모의투자 키 세 줄을 넣는다 — [kis-mock-trading.md](kis-mock-trading.md).

**관리자 메뉴(관리자 전용)가 안 보이면:** ① 최신 코드를 받고(`git pull`) `start.bat` 를 **껐다가 다시** 켰는지 (백엔드를 다시 켜야 새 기능이 생김) → 브라우저 새로고침(Ctrl+F5)
② 가상환경 켜고 `backend` 폴더에서 `python create_admin.py --list` → '관리자' 표시가 있는 계정으로 로그인했는지 ③ 다른 계정이 관리자면 `python create_admin.py --admin <내 아이디>` → 새로고침.
마이페이지 맨 위 카드에 '관리자' / '일반 회원' 이 표시된다.

### 5. 프론트엔드 패키지 (새 PowerShell 창)
```powershell
cd C:\claude\stock_app\frontend
npm install
```

### 6. 실행
`C:\claude\stock_app\start.bat` 더블클릭 → 브라우저 `http://localhost:5173`

최종 폴더 구조:
```
C:\claude\stock_app\
├─ .venv\                ← 4번에서 생성
├─ start.bat             ← 이걸로 실행
├─ backend\
│  ├─ .env
│  ├─ stock_app.db
│  └─ .secret_key        (있으면)
└─ frontend\
   └─ node_modules\      ← 5번에서 생성
```

---

## 매일 쓰는 명령

**켜기:** `start.bat` 더블클릭 (가상환경 자동 활성화). 수동으로 켜려면:
```powershell
cd C:\claude\stock_app
.venv\Scripts\Activate
cd backend
python -m uvicorn app.main:app --reload --reload-dir app --port 8000
```
```powershell
cd C:\claude\stock_app\frontend
npm run dev
```

**최신 코드 받기:**
```powershell
cd C:\claude\stock_app
git pull origin claude/dazzling-darwin-et76zj
```
push 된 코드는 테스트를 마친 것이다 (수정 → 충분한 테스트 → push → pull, [PROGRESS.md](../PROGRESS.md) 맨 위 규칙). pull 후 화면이 이상하면 PROGRESS.md 의 최근 작업 이력 `검증:` 줄과 "알려진 이슈"의 실서버 미검증 항목부터 확인한다.

pull 후 `requirements.txt` 가 바뀌었으면 (가상환경 켜진 상태):
```powershell
cd C:\claude\stock_app\backend
pip install -r requirements.txt
```
⚠️ `--upgrade` 붙이지 말 것 — bcrypt 가 5.x 로 올라가 로그인이 500 오류로 깨짐. 로그인이 갑자기 안 되면 `pip install "bcrypt==4.0.1"` 후 재시작.

pull 후 `package.json` 이 바뀌었으면:
```powershell
cd C:\claude\stock_app\frontend
npm install
```

**계정 추가:** 가상환경 켜고 `cd C:\claude\stock_app\backend` 후 `python create_admin.py <아이디> <비밀번호>`
