"use strict";
const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);
$("text").textContent = q.get("text") || "연결하지 못했어요";
$("hint").textContent = q.get("hint") || "";
$("url").textContent = q.get("url") ? "주소: " + q.get("url") : "";
$("retry").addEventListener("click", () => window.desktop.retry());
$("setup").addEventListener("click", () => window.desktop.setup());
$("retry").focus();
