// 이 앱의 안내 화면(pages/*.html — file://)에만 앱 기능을 열어 줌. 서버 화면(https://)에는 아무것도 안 붙임.
"use strict";
const { contextBridge, ipcRenderer } = require("electron");

if (location.protocol === "file:") {
  contextBridge.exposeInMainWorld("desktop", {
    state: () => ipcRenderer.invoke("desktop:state"),
    setUrl: (url) => ipcRenderer.invoke("desktop:set-url", String(url)),
    retry: () => ipcRenderer.invoke("desktop:retry"),
    setup: () => ipcRenderer.invoke("desktop:setup"),
    login: (r) => ipcRenderer.send("desktop:login-result", r),
  });
}
