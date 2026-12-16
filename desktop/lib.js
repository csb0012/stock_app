// PC 앱(Electron)에서 쓰는 순수 함수 — Electron 없이 `node --test` 로 시험한다 (test/lib.test.js)
"use strict";
const fs = require("fs");
const path = require("path");

// 이 PC 에서 켠 앱 (start-docker.bat · start.bat — 화면 5173, /api 는 Vite 가 8000 으로 넘김)
const LOCAL_URL = "http://localhost:5173";
const PRESETS = [
  { label: "이 PC 에서 켠 앱", url: LOCAL_URL, hint: "먼저 start-docker.bat(집 PC) 또는 start.bat(회사 PC)으로 앱을 켜 두세요" },
];

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

/** 사용자가 적은 주소 → 'https://host[:port]' (사이트 주소만). 잘못이면 한국어 오류를 던짐.
 *  http 는 이 PC 주소만 — 인터넷 주소를 http 로 열면 접속 비밀번호가 그대로 보이기 때문 */
function normalizeServerUrl(input) {
  let s = String(input == null ? "" : input).trim();
  if (!s) throw new Error("주소를 입력해 주세요");
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) {
    const host = s.split(/[/:?#]/)[0].toLowerCase();
    s = (LOCAL_HOSTS.has(host) ? "http://" : "https://") + s;
  }
  let u;
  try {
    u = new URL(s);
  } catch {
    throw new Error("주소 모양이 아니에요 (예: mystock.duckdns.org)");
  }
  if (u.protocol !== "https:" && u.protocol !== "http:") throw new Error("http(s) 주소만 쓸 수 있어요");
  if (u.username || u.password) throw new Error("주소에 아이디·비밀번호를 넣지 마세요 (접속할 때 따로 물어봐요)");
  if (!u.hostname || !/^[a-z0-9.\-[\]:]+$/i.test(u.hostname)) throw new Error("주소 모양이 아니에요 (예: mystock.duckdns.org)");
  if (u.protocol === "http:" && !LOCAL_HOSTS.has(u.hostname.toLowerCase())) {
    throw new Error("인터넷 주소는 https 만 돼요 (http 는 비밀번호가 그대로 보임). 이 PC 주소만 http 가능");
  }
  return u.origin;
}

function originOf(url) {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

/** 연결한 서버와 같은 사이트인지 (그 안에서는 앱 창에서 이동) */
function isAppUrl(target, serverUrl) {
  const a = originOf(target);
  return !!a && a !== "null" && a === originOf(serverUrl);
}

/** 앱 밖 링크(뉴스 원문 등)를 기본 브라우저로 열어도 되는지 — http(s) 만 */
function isExternalSafe(url) {
  try {
    const p = new URL(url).protocol;
    return p === "https:" || p === "http:";
  } catch {
    return false;
  }
}

/** 이 앱의 안내 화면(pages 폴더 파일)인지 — 그 화면만 앱 기능(주소 저장 등)을 부를 수 있음 */
function isOwnPage(url, pagesDirUrl) {
  if (typeof url !== "string" || !url.startsWith("file://")) return false;
  const base = pagesDirUrl.endsWith("/") ? pagesDirUrl : pagesDirUrl + "/";
  const clean = url.split(/[?#]/)[0];
  return clean.startsWith(base) && !clean.slice(base.length).includes("..");
}

// Chromium 연결 오류 번호 → 쉬운 설명
const ERRORS = {
  "-102": "서버가 꺼져 있어요 (연결 거부)",
  "-105": "주소를 찾을 수 없어요 (주소 오타 또는 DuckDNS 설정 확인)",
  "-106": "인터넷이 끊겨 있어요",
  "-109": "서버에 닿지 않아요",
  "-118": "서버가 응답하지 않아요 (시간 초과)",
  "-130": "프록시 연결 실패",
  "-137": "주소를 찾는 중 오류 (DNS)",
  "-200": "보안 인증서가 이 주소와 맞지 않아요",
  "-201": "보안 인증서 날짜가 맞지 않아요 (PC 시계 확인)",
  "-202": "믿을 수 없는 보안 인증서예요",
  auth: "접속 비밀번호를 넣지 않았어요",
  crash: "화면이 갑자기 닫혔어요",
};

function errorText(code, desc) {
  const k = String(code);
  if (ERRORS[k]) return ERRORS[k];
  if (/^-2\d\d$/.test(k)) return "보안 인증서 오류 (" + (desc || k) + ")";
  return "연결하지 못했어요" + (desc ? " (" + desc + ")" : "");
}

/** 연결 실패 때 할 일 안내 */
function errorHint(serverUrl) {
  if (!serverUrl) return "서버 주소를 먼저 정해 주세요.";
  const host = originOf(serverUrl) ? new URL(serverUrl).hostname : "";
  if (LOCAL_HOSTS.has(host)) return "이 PC 의 앱이 켜져 있는지 확인하세요 — 집 PC 는 start-docker.bat, 회사 PC 는 start.bat 을 실행한 뒤 '다시 시도'.";
  return "클라우드 서버가 켜져 있는지, 인터넷이 되는지 확인하세요. 주소가 바뀌었으면 '서버 주소 바꾸기'.";
}

/** 설정 파일 읽기 — 없거나 깨졌으면 빈 설정 (앱이 멈추지 않게) */
function loadConfig(file) {
  try {
    const v = JSON.parse(fs.readFileSync(file, "utf8"));
    if (!v || typeof v !== "object" || Array.isArray(v)) return {};
    const out = {};
    if (typeof v.url === "string") {
      try {
        out.url = normalizeServerUrl(v.url);
      } catch {
        /* 잘못 저장된 주소는 버림 → 연결 설정 화면 */
      }
    }
    const b = v.bounds;
    if (b && [b.x, b.y, b.width, b.height].every((n) => Number.isFinite(n)) && b.width >= 400 && b.height >= 300) {
      out.bounds = { x: Math.round(b.x), y: Math.round(b.y), width: Math.round(b.width), height: Math.round(b.height) };
    }
    if (v.maximized === true) out.maximized = true;
    return out;
  } catch {
    return {};
  }
}

/** 설정 저장 — 임시 파일에 쓰고 바꿔 끼움 (쓰다 꺼져도 깨지지 않게) */
function saveConfig(file, cfg) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = file + ".tmp";
  fs.writeFileSync(tmp, JSON.stringify(cfg, null, 2));
  fs.renameSync(tmp, file);
}

/** 저장해 둔 창 위치가 지금 화면들 안에 보이는지 (모니터를 뺐으면 기본 위치) */
function boundsVisible(bounds, workAreas) {
  if (!bounds) return false;
  return workAreas.some(
    (a) =>
      bounds.x + 100 <= a.x + a.width &&
      bounds.x + bounds.width - 100 >= a.x &&
      bounds.y >= a.y - 10 &&
      bounds.y + 40 <= a.y + a.height
  );
}

module.exports = {
  LOCAL_URL,
  PRESETS,
  normalizeServerUrl,
  isAppUrl,
  isExternalSafe,
  isOwnPage,
  errorText,
  errorHint,
  loadConfig,
  saveConfig,
  boundsVisible,
};
