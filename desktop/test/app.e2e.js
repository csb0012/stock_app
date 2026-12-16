// PC 앱을 실제 Electron 으로 띄워 흐름 시험 — `cd desktop && npm run test:app` (Linux 는 xvfb-run 으로 감쌈, Playwright 필요)
// 가짜 서버(접속 비밀번호 = Caddy basic auth 흉내)를 이 PC 주소(http://127.0.0.1)로 띄우고:
//   처음 실행 → 연결 설정 화면 · 인터넷 http 주소 거부 → 이 PC 주소 저장 → 접속 비밀번호 창 → 틀림 → 맞음 → 서버 화면
//   → 앱 안 링크는 창 안 / 밖 링크는 기본 브라우저(shell.openExternal) · 다시 켜면 저장된 비밀번호로 바로 열림
//   → 서버 꺼짐 → 연결 실패 화면 → 서버 켜고 '다시 시도' · 서버에서 비밀번호 바뀜 → 저장값 지우고 다시 물음
// 실제 서버로 띄우려면: STATIC=../frontend/dist API_TARGET=http://127.0.0.1:8000 (아래 serve())
"use strict";
const http = require("http");
const fs = require("fs");
const os = require("os");
const path = require("path");
const assert = require("assert");
const { _electron: electron } = require("playwright");

const ROOT = path.join(__dirname, "..");
const SHOTS = process.env.SHOTS || "";
let USER = "boss";
let PASS = "correct-horse-12";

const PAGE = `<!doctype html><html><head><meta charset="utf-8"><title>가짜 서버</title></head><body>
<h1 id="ok">서버 화면</h1>
<a id="inner" href="/kis?order=3">주문</a>
<a id="outer" href="https://example.com/news" target="_blank" rel="noopener">뉴스</a>
<a id="outer2" href="https://example.org/same-window">밖 링크(같은 창)</a>
<a id="file" href="file:///C:/Windows/system32/calc.exe" target="_blank">파일</a>
</body></html>`;

function serve(port) {
  const staticDir = process.env.STATIC ? path.resolve(process.env.STATIC) : "";
  const api = process.env.API_TARGET ? new URL(process.env.API_TARGET) : null;
  const srv = http.createServer((req, res) => {
    const want = "Basic " + Buffer.from(`${USER}:${PASS}`).toString("base64");
    if (req.headers.authorization !== want) {
      res.writeHead(401, { "WWW-Authenticate": 'Basic realm="restricted"' });
      return res.end();
    }
    if (api && req.url.startsWith("/api/")) {
      const headers = { ...req.headers };
      delete headers.authorization;
      const p = http.request({ host: api.hostname, port: api.port, path: req.url, method: req.method, headers }, (r) => {
        res.writeHead(r.statusCode, r.headers);
        r.pipe(res);
      });
      p.on("error", (e) => {
        res.writeHead(502);
        res.end(String(e));
      });
      return req.pipe(p);
    }
    if (staticDir) {
      const clean = decodeURIComponent(req.url.split("?")[0]);
      let f = path.join(staticDir, clean);
      if (!f.startsWith(staticDir) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(staticDir, "index.html");
      const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json" };
      res.writeHead(200, { "Content-Type": (types[path.extname(f)] || "application/octet-stream") + "; charset=utf-8" });
      return fs.createReadStream(f).pipe(res);
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(PAGE);
  });
  return new Promise((ok) => srv.listen(port, "127.0.0.1", () => ok(srv)));
}

async function launch(userData) {
  const app = await electron.launch({
    executablePath: require("electron"),
    args: [ROOT, "--no-sandbox"],
    env: { ...process.env, STOCKAPP_USER_DATA: userData, STOCKAPP_TEST_PLAIN_STORAGE: "1" },
  });
  // 기본 브라우저로 열기는 실제로 열지 않고 기록만
  await app.evaluate(({ shell }) => {
    global.__opened = [];
    shell.openExternal = async (u) => {
      global.__opened.push(u);
    };
  });
  return app;
}
const opened = (app) => app.evaluate(() => global.__opened);

async function shot(page, name) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, name + ".png") });
}

// 접속 비밀번호 창의 확인·취소 — 누르면 창이 바로 닫히므로 Playwright 의 클릭 대기 없이
const press = (w, sel) => w.evaluate((s) => document.querySelector(s).click(), sel).catch(() => {});

async function loginWindow(app) {
  const w = await app.waitForEvent("window", { predicate: (p) => p.url().includes("login.html"), timeout: 10000 });
  await w.waitForSelector("#user");
  return w;
}

const results = [];
async function step(name, fn) {
  await fn();
  results.push(name);
  console.log("  ✓ " + name);
}

(async () => {
  const port = 40000 + Math.floor(Math.random() * 20000);
  const url = `http://127.0.0.1:${port}`;
  const userData = fs.mkdtempSync(path.join(os.tmpdir(), "stockapp-e2e-"));
  let srv = await serve(port);
  let app = await launch(userData);
  let page = await app.firstWindow();

  try {
    await step("처음 실행 → 연결 설정 화면 + 이 PC 버튼", async () => {
      await page.waitForSelector("#url");
      assert.match(await page.title(), /연결 설정/);
      assert.match(await page.textContent("#presets"), /이 PC 에서 켠 앱/);
      await shot(page, "1-setup");
    });

    await step("인터넷 http 주소는 거부 (비밀번호가 그대로 보임)", async () => {
      await page.fill("#url", "http://mystock.duckdns.org");
      await page.click("#go");
      await page.waitForFunction(() => /https 만/.test(document.querySelector("#err").textContent));
    });

    await step("서버 화면은 앱 기능(window.desktop)을 못 씀", async () => {
      assert.strictEqual(await page.evaluate(() => typeof window.desktop), "object"); // 안내 화면은 씀
    });

    let lw;
    await step("이 PC 주소 저장 → 접속 비밀번호 창", async () => {
      await page.fill("#url", url);
      const wait = loginWindow(app);
      await page.click("#go", { noWaitAfter: true });
      lw = await wait;
      assert.match(await lw.textContent("#desc"), /127\.0\.0\.1/);
      await shot(lw, "2-login");
    });

    await step("틀린 비밀번호 → '틀렸어요'로 다시 물음", async () => {
      await lw.fill("#user", USER);
      await lw.fill("#pass", "wrong");
      await lw.uncheck("#remember");
      const again = loginWindow(app);
      await press(lw, "button[type=submit]");
      lw = await again;
      assert.match(await lw.textContent("#err"), /틀렸어요/);
    });

    await step("맞는 비밀번호 + 기억 → 서버 화면, auth.bin 저장(평문 아님)", async () => {
      await lw.fill("#user", USER);
      await lw.fill("#pass", PASS);
      assert.ok(await lw.isEnabled("#remember"), "기억하기를 쓸 수 없음 (암호화 저장 불가)");
      await lw.check("#remember");
      await press(lw, "button[type=submit]");
      await page.waitForSelector("#ok", { timeout: 10000 });
      assert.strictEqual(await page.evaluate(() => typeof window.desktop), "undefined");
      const cfg = JSON.parse(fs.readFileSync(path.join(userData, "config.json"), "utf8"));
      assert.strictEqual(cfg.url, url);
      const authFile = path.join(userData, "auth.bin");
      assert.ok(fs.existsSync(authFile), "기억하기를 골랐는데 저장 안 됨");
      assert.ok(!fs.readFileSync(authFile).includes(PASS), "비밀번호가 평문으로 저장됨");
      await shot(page, "3-server");
    });

    await step("앱 안 링크는 창 안 이동, 밖 링크는 기본 브라우저 (http(s)만)", async () => {
      await page.click("#inner");
      await page.waitForURL(url + "/kis?order=3");
      // 밖 링크 (창 안 이동이 막히므로 Playwright 의 이동 대기 없이 클릭)
      await page.evaluate(() => ["#outer", "#file", "#outer2"].forEach((id) => document.querySelector(id).click()));
      await page.waitForTimeout(800);
      assert.strictEqual(page.url(), url + "/kis?order=3", "밖 링크로 창이 이동함");
      const o = await opened(app);
      assert.deepStrictEqual(o, ["https://example.com/news", "https://example.org/same-window"]);
    });

    await step("서버 꺼짐 → 연결 실패 화면 → 켜고 '다시 시도'", async () => {
      await new Promise((ok) => srv.close(ok));
      srv.closeAllConnections && srv.closeAllConnections();
      await page.evaluate(() => location.reload());
      await page.waitForSelector("#retry", { timeout: 15000 });
      assert.match(await page.textContent("#text"), /꺼져/);
      assert.match(await page.textContent("#url"), /127\.0\.0\.1/);
      await shot(page, "4-error");
      srv = await serve(port);
      const maybeLogin = app.waitForEvent("window", { predicate: (p) => p.url().includes("login.html"), timeout: 4000 }).catch(() => null);
      await page.click("#retry", { noWaitAfter: true });
      assert.ok(!(await maybeLogin), "저장한 접속 비밀번호가 있는데 다시 물음");
      await page.waitForSelector("#ok", { timeout: 10000 });
    });

    await app.close();
    app = await launch(userData);
    page = await app.firstWindow();

    await step("다시 켜면 저장된 주소·접속 비밀번호로 바로 연결 (창 위치 기억)", async () => {
      const lw3 = await Promise.race([
        page.waitForSelector("#ok", { timeout: 10000 }).then(() => null),
        loginWindow(app),
      ]);
      assert.ok(!lw3, "저장한 접속 비밀번호가 있는데 다시 물음");
      const cfg = JSON.parse(fs.readFileSync(path.join(userData, "config.json"), "utf8"));
      assert.ok(cfg.bounds && cfg.bounds.width >= 400, "창 위치가 저장되지 않음");
    });

    await step("취소하면 '접속 비밀번호를 넣지 않았어요' 안내 + 주소 바꾸기 버튼", async () => {
      PASS = "changed-on-server-99"; // 서버에서 비밀번호를 바꾼 상황
      const wait = loginWindow(app);
      await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].webContents.session.clearAuthCache());
      await page.evaluate(() => location.reload());
      const lw4 = await wait;
      await press(lw4, "#cancel");
      await page.waitForSelector("#setup", { timeout: 10000 });
      assert.match(await page.textContent("#text"), /접속 비밀번호/);
      await page.click("#setup");
      await page.waitForSelector("#url");
      assert.match(await page.textContent("#foot"), new RegExp("127\\.0\\.0\\.1:" + port));
    });

    console.log(`\n${results.length}개 통과`);
  } catch (e) {
    console.error("\n실패:", e && e.stack ? e.stack : e);
    try {
      await shot(page, "fail");
    } catch {
      /* 무시 */
    }
    process.exitCode = 1;
  } finally {
    await app.close().catch(() => {});
    srv.close();
    fs.rmSync(userData, { recursive: true, force: true });
  }
})();
