// electron-builder 설정 (예전엔 package.json 의 "build") — package.json 의 dist 명령이 --config builder.config.js 로 읽음.
// 파일 이름을 electron-builder.js 로 하면 안 됨: Windows 는 현재 폴더의 '명령 이름.js' 를 진짜 명령보다 먼저 실행해서
// (PATHEXT 에 .JS) exe 를 만들지 않고 조용히 끝남 (2026-12-16 사용자 PC 에서 겪음)
// exe 아이콘·버전 정보는 build/after-pack.js: Windows(또는 wine 되는 Docker USE_WINE=1)에서 만들면 Electron 공식 rcedit,
// Linux(Claude Code 환경)에서 만들면 resedit. (2026-12-16: Windows 에서 화면 CSS 가 글자로 보이는 문제 — resedit 로 고친 exe 가 의심돼 Windows 는 rcedit)
"use strict";

module.exports = {
  "appId": "com.stockapp.desktop",
  "productName": "StockApp",
  "copyright": "개인용",
  "files": [
    "main.js",
    "lib.js",
    "preload.js",
    "pages/**",
    "build/icon.png"
  ],
  "directories": {
    "output": "dist",
    "buildResources": "build"
  },
  "afterPack": "./build/after-pack.js",   // 아이콘·버전 정보 — Windows 는 rcedit, Linux 는 resedit (after-pack.js)
  "win": {
    "target": "dir",   // 폴더(win-unpacked) — 한 파일 portable 은 회사 PC 에서 화면이 깨졌음 (2026-12-16), npm run dist:portable 로는 만들 수 있음
    "icon": "build/icon.ico",
    "signAndEditExecutable": false   // electron-builder 자체 방식(winCodeSign)은 회사 PC 권한 문제로 실패 → after-pack.js
  },
  "nsis": {
    "oneClick": true,
    "perMachine": false,
    "createDesktopShortcut": true,
    "createStartMenuShortcut": true,
    "shortcutName": "StockApp",
    "installerIcon": "build/icon.ico",
    "uninstallerIcon": "build/icon.ico",
    "uninstallDisplayName": "StockApp",
    "artifactName": "StockApp-Setup-${version}.exe"
  },
  "portable": {
    "artifactName": "StockApp-${version}-portable.exe"
  }
};
