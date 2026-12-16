@echo off
chcp 65001 > nul
cd /d "%~dp0"
rem StockApp PC 앱 만들기 — 결과: desktop\dist\win-unpacked 폴더 → %LOCALAPPDATA%\Programs\StockApp 에 복사 + 바탕 화면 바로 가기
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
rem 만든 앱이 실제로 있는지 (도구가 조용히 끝나도 '완료'라고 하지 않게)
if not exist "dist\win-unpacked\StockApp.exe" (echo [오류] dist\win-unpacked 에 StockApp.exe 가 만들어지지 않았습니다. & goto fail)
rem 앱 폴더를 사용자 프로그램 폴더로 복사 (관리자 권한 필요 없음) + 바탕 화면 바로 가기
set "DEST=%LOCALAPPDATA%\Programs\StockApp"
echo [StockApp] %DEST% 에 복사합니다 - StockApp 이 켜져 있으면 먼저 닫으세요
robocopy "dist\win-unpacked" "%DEST%" /MIR /NFL /NDL /NJH /NJS /NP > nul
if errorlevel 8 (echo [오류] 복사하지 못했습니다 - StockApp 창을 모두 닫고 다시 실행하세요. & goto fail)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\StockApp.lnk'); $s.TargetPath='%DEST%\StockApp.exe'; $s.WorkingDirectory='%DEST%'; $s.Save()"
if errorlevel 1 echo [참고] 바탕 화면 바로 가기를 못 만들었습니다 - %DEST%\StockApp.exe 를 직접 켜세요.
echo.
echo 완료: 바탕 화면의 StockApp 아이콘으로 켜세요. 앱 위치: %DEST%
pause
exit /b 0

:fail
echo [오류] 만들지 못했습니다. 위 메시지를 확인하세요.
pause
exit /b 1
