@echo off
chcp 65001 > nul
cd /d "%~dp0"
rem StockApp PC 앱 설치 파일(exe) 만들기 — 결과: desktop\dist\StockApp-버전-portable.exe (설치 없이 실행)
rem Node 가 있으면(회사 PC) 그대로, 없으면(집 PC) Docker 로 만듦. 서버 화면만 바꿨으면 다시 만들 필요 없음 (docs\desktop.md)

where npm > nul 2>&1
if not errorlevel 1 (
  echo [StockApp] Node 로 만드는 중...
  call npm install --no-audit --no-fund || goto fail
  call npm test || goto fail
  call npm run dist || goto fail
  goto ok
)
docker info > nul 2>&1
if errorlevel 1 (
  echo [오류] Node 도 Docker Desktop 도 없습니다. Docker Desktop 을 켜고 다시 실행하세요.
  goto fail
)
echo [StockApp] Docker 로 만드는 중... (처음엔 몇 분)
docker run --rm -e USE_WINE=1 -v "%cd%:/project" -v stockapp-desktop-modules:/project/node_modules -w /project electronuserland/builder:wine bash -c "npm install --no-audit --no-fund && npm test && npm run dist" || goto fail

:ok
rem 만든 exe 가 실제로 있는지 (도구가 조용히 끝나도 '완료'라고 하지 않게)
dir /b "dist\StockApp-*-portable.exe" > nul 2>&1 || (echo [오류] dist 폴더에 exe 가 만들어지지 않았습니다. & goto fail)
echo.
echo 완료: desktop\dist 폴더의 StockApp-*-portable.exe 를 원하는 곳에 두고 실행하세요.
start "" "%~dp0dist"
pause
exit /b 0

:fail
echo [오류] 만들지 못했습니다. 위 메시지를 확인하세요.
pause
exit /b 1
