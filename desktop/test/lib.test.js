// PC 앱 순수 함수 시험 — `cd desktop && npm test` (Electron·설치 없이 node 만으로)
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const lib = require("../lib");

test("주소 정리: 도메인만 적으면 https, 경로는 버리고 사이트 주소만", () => {
  assert.strictEqual(lib.normalizeServerUrl("mystock.duckdns.org"), "https://mystock.duckdns.org");
  assert.strictEqual(lib.normalizeServerUrl("  https://MyStock.duckdns.org/kis?order=3 "), "https://mystock.duckdns.org");
  assert.strictEqual(lib.normalizeServerUrl("mystock.duckdns.org:8443/x"), "https://mystock.duckdns.org:8443");
});

test("주소 정리: 이 PC 는 http 허용", () => {
  assert.strictEqual(lib.normalizeServerUrl("localhost:5173"), "http://localhost:5173");
  assert.strictEqual(lib.normalizeServerUrl("http://127.0.0.1:5173/"), "http://127.0.0.1:5173");
  assert.strictEqual(lib.normalizeServerUrl(lib.LOCAL_URL), "http://localhost:5173");
});

test("주소 정리: 인터넷 http·다른 방식·아이디 포함·빈 값은 거부", () => {
  assert.throws(() => lib.normalizeServerUrl("http://mystock.duckdns.org"), /https 만/);
  assert.throws(() => lib.normalizeServerUrl("ftp://x.org"), /http\(s\)/);
  assert.throws(() => lib.normalizeServerUrl("file:///C:/a"), /http\(s\)/);
  assert.throws(() => lib.normalizeServerUrl("javascript:alert(1)"), /주소 모양|http\(s\)/);
  assert.throws(() => lib.normalizeServerUrl("https://user:pw@mystock.duckdns.org"), /아이디/);
  assert.throws(() => lib.normalizeServerUrl("   "), /입력/);
  assert.throws(() => lib.normalizeServerUrl(null), /입력/);
  assert.throws(() => lib.normalizeServerUrl("내 서버"), /주소 모양/);
});

test("같은 사이트 판별: 경로·쿼리는 달라도 같은 사이트, 포트·방식·호스트가 다르면 밖", () => {
  const s = "https://mystock.duckdns.org";
  assert.ok(lib.isAppUrl("https://mystock.duckdns.org/kis?order=12", s));
  assert.ok(!lib.isAppUrl("http://mystock.duckdns.org/", s));
  assert.ok(!lib.isAppUrl("https://mystock.duckdns.org.evil.com/", s));
  assert.ok(!lib.isAppUrl("https://news.naver.com/a", s));
  assert.ok(!lib.isAppUrl("not a url", s));
  assert.ok(!lib.isAppUrl("file:///C:/x", "file:///C:/y"));
});

test("밖 링크: http(s) 만 기본 브라우저로", () => {
  assert.ok(lib.isExternalSafe("https://finance.yahoo.com/x"));
  assert.ok(lib.isExternalSafe("http://example.com"));
  assert.ok(!lib.isExternalSafe("file:///C:/Windows/system32/calc.exe"));
  assert.ok(!lib.isExternalSafe("javascript:alert(1)"));
  assert.ok(!lib.isExternalSafe("ms-settings:"));
  assert.ok(!lib.isExternalSafe(""));
});

test("안내 화면 판별: pages 폴더 안 파일만 (쿼리 무시, 상위 폴더·다른 방식 거부)", () => {
  const base = "file:///C:/Program%20Files/StockApp/resources/app.asar/pages";
  assert.ok(lib.isOwnPage(base + "/setup.html?msg=x", base));
  assert.ok(lib.isOwnPage(base + "/login.html", base + "/"));
  assert.ok(!lib.isOwnPage(base + "/../main.js", base));
  assert.ok(!lib.isOwnPage("file:///C:/Program%20Files/StockApp/resources/app.asar/pagesX/a.html", base));
  assert.ok(!lib.isOwnPage("https://mystock.duckdns.org/pages/setup.html", base));
  assert.ok(!lib.isOwnPage(undefined, base));
});

test("오류 문구: 아는 번호는 쉬운 말, 인증서 계열·모르는 번호도 문장", () => {
  assert.match(lib.errorText(-102), /꺼져/);
  assert.match(lib.errorText("-105"), /주소를 찾을 수 없/);
  assert.match(lib.errorText(-213, "ERR_CERT_X"), /인증서/);
  assert.match(lib.errorText(-999, "ERR_X"), /ERR_X/);
  assert.match(lib.errorText("auth"), /접속 비밀번호/);
  assert.match(lib.errorHint("http://localhost:5173"), /start-docker\.bat/);
  assert.match(lib.errorHint("https://mystock.duckdns.org"), /클라우드/);
  assert.match(lib.errorHint(""), /서버 주소/);
});

test("설정 저장·읽기: 주소·창 위치 유지, 깨진 파일·잘못된 값은 버림", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "stockapp-"));
  const f = path.join(dir, "sub", "config.json");
  assert.deepStrictEqual(lib.loadConfig(f), {}); // 없음
  lib.saveConfig(f, { url: "https://mystock.duckdns.org", bounds: { x: 10, y: 20, width: 1200, height: 800 }, maximized: true });
  assert.deepStrictEqual(lib.loadConfig(f), {
    url: "https://mystock.duckdns.org",
    bounds: { x: 10, y: 20, width: 1200, height: 800 },
    maximized: true,
  });
  assert.ok(!fs.existsSync(f + ".tmp"));
  fs.writeFileSync(f, "{깨짐");
  assert.deepStrictEqual(lib.loadConfig(f), {});
  fs.writeFileSync(f, JSON.stringify({ url: "http://evil.example.com", bounds: { x: 0, y: 0, width: 10, height: 10 }, maximized: "yes" }));
  assert.deepStrictEqual(lib.loadConfig(f), {});
  fs.writeFileSync(f, "[1,2]");
  assert.deepStrictEqual(lib.loadConfig(f), {});
});

test("창 위치: 지금 화면 안이면 그대로, 뺀 모니터 위치면 기본", () => {
  const areas = [{ x: 0, y: 0, width: 1920, height: 1040 }];
  assert.ok(lib.boundsVisible({ x: 100, y: 50, width: 1200, height: 800 }, areas));
  assert.ok(!lib.boundsVisible({ x: 2500, y: 50, width: 1200, height: 800 }, areas)); // 오른쪽 모니터 뺌
  assert.ok(!lib.boundsVisible({ x: 100, y: -500, width: 1200, height: 800 }, areas));
  assert.ok(!lib.boundsVisible(undefined, areas));
});
