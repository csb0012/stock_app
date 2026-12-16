// StockApp PC 앱 (Windows exe) — '주소 연결형' (사용자 결정 2026-12-16)
// 화면·기능은 전부 서버(클라우드 또는 이 PC 에서 켠 앱)에서 받아 온다 → 서버를 업데이트하면 exe 를 다시 설치하지 않아도 바로 바뀜.
// 이 파일이 하는 일: 창 하나 + 연결 설정 · 접속 비밀번호(Caddy) 묻기·기억 · 연결 실패 안내 · 앱 밖 링크는 기본 브라우저로.
"use strict";
const { app, BrowserWindow, Menu, ipcMain, shell, safeStorage, dialog, screen } = require("electron");
const path = require("path");
const fs = require("fs");
const { pathToFileURL } = require("url");
const lib = require("./lib");

// 시험용: 설정 폴더 바꾸기 (test/app.e2e.js). 실제로는 %APPDATA%\StockApp
if (process.env.STOCKAPP_USER_DATA) app.setPath("userData", process.env.STOCKAPP_USER_DATA);
// 시험용(Linux 만): 키링이 없는 시험 환경에서 비밀번호 저장소를 찾느라 멈추지 않게 기본 키로 암호화. 실제 Windows 는 DPAPI
const TEST_PLAIN_STORAGE = process.platform === "linux" && process.env.STOCKAPP_TEST_PLAIN_STORAGE === "1";
if (TEST_PLAIN_STORAGE) app.commandLine.appendSwitch("password-store", "basic");

const PAGES = path.join(__dirname, "pages");
const PAGES_URL = pathToFileURL(PAGES).href;
const ICON = path.join(__dirname, "build", "icon.png");
let cfgFile = "";
let authFile = "";
let cfg = {};
let win = null;
let usedSavedAuth = false; // 저장된 접속 비밀번호를 이번에 한 번 써 봤는지 (틀리면 지우고 다시 물음)
let triedAuth = false; // 이번 접속에서 비밀번호를 한 번 넣어 봤는지 (다시 물으면 '틀림' 표시)
let loginPrompt = null; // 지금 열린 접속 비밀번호 창 { promise, win }

const WEB_PREFS = {
  preload: path.join(__dirname, "preload.js"),
  contextIsolation: true,
  sandbox: true,
  nodeIntegration: false,
  spellcheck: false,
};

function save() {
  try {
    lib.saveConfig(cfgFile, cfg);
  } catch (e) {
    console.error("[desktop] 설정 저장 실패", e);
  }
}

// --- 접속 비밀번호 (클라우드 Caddy) — Windows 암호화(DPAPI, safeStorage)로만 저장 ---
function readAuth() {
  try {
    if (!safeStorage.isEncryptionAvailable() || !fs.existsSync(authFile)) return null;
    const v = JSON.parse(safeStorage.decryptString(fs.readFileSync(authFile)));
    return v && v.url === cfg.url && v.user ? v : null;
  } catch {
    return null;
  }
}
function writeAuth(user, pass) {
  if (!safeStorage.isEncryptionAvailable()) return false;
  fs.writeFileSync(authFile, safeStorage.encryptString(JSON.stringify({ url: cfg.url, user, pass })));
  return true;
}
function clearAuth() {
  try {
    fs.rmSync(authFile, { force: true });
  } catch {
    /* 없음 */
  }
}

function resetAuthState() {
  usedSavedAuth = false;
  triedAuth = false;
}

// --- 화면 이동 ---
function openPage(name, query) {
  if (win) win.loadFile(path.join(PAGES, name), { query: query || {} });
}
function openSetup(msg) {
  openPage("setup.html", msg ? { msg } : {});
}
function openServer() {
  if (!win) return;
  if (!cfg.url) return openSetup();
  resetAuthState();
  win.loadURL(cfg.url);
}
function openError(code, desc) {
  openPage("error.html", { text: lib.errorText(code, desc), hint: lib.errorHint(cfg.url), url: cfg.url || "" });
}

function promptLogin(host, failed) {
  if (loginPrompt) return loginPrompt.promise;
  const w = new BrowserWindow({
    parent: win,
    modal: true,
    width: 440,
    height: 470,
    useContentSize: true,
    resizable: false,
    minimizable: false,
    maximizable: false,
    title: "접속 비밀번호",
    icon: ICON,
    autoHideMenuBar: true,
    show: false,
    webPreferences: WEB_PREFS,
  });
  w.setMenu(null);
  let done;
  const promise = new Promise((resolve) => (done = resolve));
  loginPrompt = { promise, win: w };
  const finish = (r) => {
    if (!loginPrompt || loginPrompt.win !== w) return;
    loginPrompt = null;
    done(r);
    if (!w.isDestroyed()) w.close();
  };
  w.__finish = finish;
  w.on("closed", () => finish(null));
  w.once("ready-to-show", () => w.show());
  w.loadFile(path.join(PAGES, "login.html"), {
    query: { host, failed: failed ? "1" : "", remember: safeStorage.isEncryptionAvailable() ? "1" : "" },
  });
  return promise;
}

function createWindow() {
  const areas = screen.getAllDisplays().map((d) => d.workArea);
  const b = lib.boundsVisible(cfg.bounds, areas) ? cfg.bounds : null;
  win = new BrowserWindow({
    width: b ? b.width : 1400,
    height: b ? b.height : 900,
    x: b ? b.x : undefined,
    y: b ? b.y : undefined,
    minWidth: 400,
    minHeight: 400,
    title: "StockApp",
    icon: ICON,
    backgroundColor: "#0a0a0f",
    show: false,
    webPreferences: WEB_PREFS,
  });
  if (cfg.maximized) win.maximize();
  win.once("ready-to-show", () => win.show());
  win.on("close", () => {
    cfg.bounds = win.getNormalBounds();
    cfg.maximized = win.isMaximized();
    save();
  });
  win.on("closed", () => (win = null));
  // 마우스 뒤로/앞으로 버튼
  win.on("app-command", (_e, cmd) => {
    const h = win.webContents.navigationHistory;
    if (cmd === "browser-backward" && h.canGoBack()) h.goBack();
    if (cmd === "browser-forward" && h.canGoForward()) h.goForward();
  });

  const wc = win.webContents;
  // 새 창으로 여는 링크(뉴스 원문 등): 앱 안 주소면 이 창에서, 밖이면 기본 브라우저
  wc.setWindowOpenHandler(({ url }) => {
    if (cfg.url && lib.isAppUrl(url, cfg.url)) wc.loadURL(url);
    else if (lib.isExternalSafe(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  // 창 안 이동은 연결한 서버와 이 앱 안내 화면만
  const guard = (e, url) => {
    if (lib.isOwnPage(url, PAGES_URL)) return;
    if (cfg.url && lib.isAppUrl(url, cfg.url)) return;
    e.preventDefault();
    if (lib.isExternalSafe(url)) shell.openExternal(url);
  };
  wc.on("will-navigate", guard);
  wc.on("will-redirect", guard);
  wc.on("did-fail-load", (_e, code, desc, _url, isMainFrame) => {
    if (!isMainFrame || code === -3) return; // -3 = 이동 취소(정상)
    openError(code, desc);
  });
  wc.on("render-process-gone", (_e, d) => {
    if (d.reason !== "clean-exit") openError("crash");
  });
  // 서버 화면이 다 뜨면 접속 비밀번호 시도 기록 초기화
  wc.on("did-finish-load", () => {
    if (cfg.url && lib.isAppUrl(wc.getURL(), cfg.url)) triedAuth = false;
  });

  openServer();
}

// 접속 비밀번호(HTTP 기본 인증) 요청
app.on("login", (event, _wc, _details, authInfo, callback) => {
  event.preventDefault();
  if (authInfo.isProxy) return callback();
  const saved = readAuth();
  if (saved && !usedSavedAuth) {
    usedSavedAuth = true;
    return callback(saved.user, saved.pass);
  }
  const failed = triedAuth || (saved && usedSavedAuth);
  if (saved && usedSavedAuth) clearAuth(); // 저장한 비밀번호가 틀림 (서버에서 바꿈) → 지우고 다시 물음
  promptLogin(authInfo.host, failed).then((r) => {
    if (!r || !r.user) {
      callback();
      // 취소하면 서버의 401 화면이 뒤늦게 뜨며 안내 화면을 덮을 수 있음 → 불러오기가 끝난 뒤 안내 화면
      setImmediate(() => {
        if (!win) return;
        const wc = win.webContents;
        if (wc.isLoading()) wc.once("did-stop-loading", () => openError("auth"));
        else openError("auth");
      });
      return;
    }
    triedAuth = true;
    if (r.remember) writeAuth(r.user, r.pass);
    else clearAuth();
    callback(r.user, r.pass);
  });
});

// --- 안내 화면(pages) ↔ 앱 ---
function fromOwnPage(e) {
  const url = e.senderFrame ? e.senderFrame.url : "";
  return lib.isOwnPage(url, PAGES_URL);
}

ipcMain.handle("desktop:state", (e) => {
  if (!fromOwnPage(e)) return null;
  return {
    url: cfg.url || "",
    presets: lib.PRESETS,
    version: app.getVersion(),
    savedAuth: !!readAuth(),
  };
});

ipcMain.handle("desktop:set-url", (e, input) => {
  if (!fromOwnPage(e)) return { ok: false, error: "허용되지 않은 화면" };
  let url;
  try {
    url = lib.normalizeServerUrl(input);
  } catch (err) {
    return { ok: false, error: err.message };
  }
  if (url !== cfg.url) clearAuth(); // 다른 서버면 예전 접속 비밀번호는 지움
  cfg.url = url;
  save();
  openServer();
  return { ok: true, url };
});

ipcMain.handle("desktop:retry", (e) => {
  if (fromOwnPage(e)) openServer();
});
ipcMain.handle("desktop:setup", (e) => {
  if (fromOwnPage(e)) openSetup();
});

ipcMain.on("desktop:login-result", (e, r) => {
  if (!fromOwnPage(e) || !loginPrompt) return;
  const w = BrowserWindow.fromWebContents(e.sender);
  if (w !== loginPrompt.win) return;
  const ok = r && typeof r.user === "string" && typeof r.pass === "string";
  w.__finish(ok ? { user: r.user.slice(0, 200), pass: r.pass.slice(0, 500), remember: !!r.remember } : null);
});

// --- 메뉴 (한국어) ---
function buildMenu() {
  const nav = (fn) => () => {
    if (!win) return;
    const h = win.webContents.navigationHistory;
    fn(h);
  };
  const template = [
    {
      label: "앱",
      submenu: [
        { label: "홈 화면", accelerator: "Alt+Home", click: () => openServer() },
        { label: "새로고침", accelerator: "F5", click: () => win && win.webContents.reload() },
        { label: "새로고침", accelerator: "CmdOrCtrl+R", visible: false, click: () => win && win.webContents.reload() },
        { label: "뒤로", accelerator: "Alt+Left", click: nav((h) => h.canGoBack() && h.goBack()) },
        { label: "앞으로", accelerator: "Alt+Right", click: nav((h) => h.canGoForward() && h.goForward()) },
        { type: "separator" },
        { label: "서버 주소 바꾸기…", click: () => openSetup() },
        {
          label: "저장된 접속 비밀번호 지우기",
          click: () => {
            clearAuth();
            dialog.showMessageBox(win, { type: "info", message: "저장된 접속 비밀번호를 지웠어요", detail: "다음에 서버에 연결할 때 다시 물어봐요." });
          },
        },
        { type: "separator" },
        { label: "종료", role: "quit" },
      ],
    },
    {
      label: "편집",
      submenu: [
        { role: "undo", label: "실행 취소" },
        { role: "redo", label: "다시 실행" },
        { type: "separator" },
        { role: "cut", label: "잘라내기" },
        { role: "copy", label: "복사" },
        { role: "paste", label: "붙여넣기" },
        { role: "selectAll", label: "모두 선택" },
      ],
    },
    {
      label: "보기",
      submenu: [
        { role: "zoomIn", label: "크게" },
        { role: "zoomOut", label: "작게" },
        { role: "resetZoom", label: "원래 크기" },
        { type: "separator" },
        { role: "togglefullscreen", label: "전체 화면" },
        { role: "toggleDevTools", label: "개발자 도구" },
      ],
    },
    {
      label: "도움말",
      submenu: [
        {
          label: "버전 정보",
          click: () =>
            dialog.showMessageBox(win, {
              type: "info",
              title: "StockApp",
              message: `StockApp PC 앱 ${app.getVersion()}`,
              detail:
                `연결된 서버: ${cfg.url || "(없음)"}\n\n` +
                "화면과 기능은 서버에서 받아 와요. 서버를 업데이트하면 이 앱을 다시 설치하지 않아도 바로 바뀌어요.",
            }),
        },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

// --- 시작 ---
if (!app.requestSingleInstanceLock()) {
  app.quit(); // 이미 켜져 있으면 그 창을 앞으로 (second-instance)
} else {
  app.on("second-instance", () => {
    if (!win) return;
    if (win.isMinimized()) win.restore();
    win.focus();
  });
  app.whenReady().then(() => {
    if (TEST_PLAIN_STORAGE) safeStorage.setUsePlainTextEncryption(true);
    app.setAppUserModelId("com.stockapp.desktop"); // 작업 표시줄 아이콘·알림 묶음
    cfgFile = path.join(app.getPath("userData"), "config.json");
    authFile = path.join(app.getPath("userData"), "auth.bin");
    cfg = lib.loadConfig(cfgFile);
    buildMenu();
    createWindow();
  });
  app.on("window-all-closed", () => app.quit());
}
