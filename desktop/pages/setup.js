"use strict";
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);

async function connect(url) {
  $("err").textContent = "";
  $("go").disabled = true;
  try {
    const r = await window.desktop.setUrl(url);
    if (!r || !r.ok) $("err").textContent = (r && r.error) || "저장하지 못했어요";
  } finally {
    $("go").disabled = false;
  }
}

$("form").addEventListener("submit", (e) => {
  e.preventDefault();
  connect($("url").value);
});

(async () => {
  if (params.get("msg")) $("err").textContent = params.get("msg");
  const s = await window.desktop.state();
  if (!s) return;
  if (s.url && !/^http:\/\/(localhost|127\.0\.0\.1)/.test(s.url)) $("url").value = s.url.replace(/^https:\/\//, "");
  for (const p of s.presets) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "preset";
    b.textContent = p.label + " (" + p.url.replace(/^https?:\/\//, "") + ")";
    const small = document.createElement("small");
    small.textContent = p.hint;
    b.appendChild(small);
    b.addEventListener("click", () => connect(p.url));
    $("presets").appendChild(b);
  }
  $("foot").textContent = "지금 연결: " + (s.url || "없음") + " · 앱 버전 " + s.version + " · 나중에 바꾸려면 메뉴 '앱 → 서버 주소 바꾸기'";
  $("url").focus();
})();
