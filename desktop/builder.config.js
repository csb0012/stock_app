// electron-builder 설정 (예전엔 package.json 의 "build") — package.json 의 dist 명령이 --config builder.config.js 로 읽음.
// 파일 이름을 electron-builder.js 로 하면 안 됨: Windows 는 현재 폴더의 '명령 이름.js' 를 진짜 명령보다 먼저 실행해서
// (PATHEXT 에 .JS) exe 를 만들지 않고 조용히 끝남 (2026-12-16 사용자 PC 에서 겪음)
// Windows PC 에서 만들 때: Electron 공식 방식(rcedit)으로 exe 아이콘·버전 정보를 넣음.
// Linux(Claude Code 환경)에서 만들 때만: rcedit 에 필요한 wine 이 없어서 build/after-pack.js(resedit)로 대신.
// (2026-12-16: Windows 에서 화면 CSS 가 글자로 보이는 문제 — resedit 로 고친 exe 가 의심돼 Windows 빌드는 공식 방식으로)
"use strict";
// rcedit 를 쓸 수 있는 곳: Windows, 또는 wine 이 되는 Docker 이미지(build-exe.bat 의 electronuserland/builder:wine, USE_WINE=1)
const onWindows = process.platform === "win32" || process.env.USE_WINE === "1";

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
  "afterPack": onWindows ? undefined : "./build/after-pack.js",
  "win": {
    "target": "portable",
    "icon": "build/icon.ico",
    "signAndEditExecutable": onWindows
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
