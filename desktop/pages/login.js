"use strict";
const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);
if (q.get("host")) $("desc").textContent = q.get("host") + " — 서버 설치 때 정한 접속 비밀번호예요 (앱 로그인과 다름).";
if (q.get("failed")) $("err").textContent = "아이디나 비밀번호가 틀렸어요. 다시 넣어 주세요.";
if (!q.get("remember")) {
  $("remember").checked = false;
  $("remember").disabled = true;
  $("rememberRow").title = "이 PC 에서는 암호화 저장을 쓸 수 없어 기억하지 않아요";
}
$("form").addEventListener("submit", (e) => {
  e.preventDefault();
  const user = $("user").value.trim();
  if (!user || !$("pass").value) {
    $("err").textContent = "아이디와 비밀번호를 모두 넣어 주세요.";
    return;
  }
  window.desktop.login({ user, pass: $("pass").value, remember: $("remember").checked });
});
$("cancel").addEventListener("click", () => window.desktop.login(null));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") window.desktop.login(null);
});
$("user").focus();
