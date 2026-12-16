// electron-builder afterPack: exe 의 아이콘·버전 정보를 바꿈 (builder.config.js 가 signAndEditExecutable=false 로 electron-builder 자체 방식을 끔)
// - Windows(또는 wine 되는 Docker, USE_WINE=1): Electron 공식 rcedit (npm 'rcedit' 에 rcedit.exe 가 들어 있음)
//   electron-builder 자체 방식은 winCodeSign 압축을 푸는데, 그 안의 맥용 심볼릭 링크 때문에 관리자 권한·개발자 모드가 없으면 실패함
//   (2026-12-16 사용자 회사 PC: 'Cannot create symbolic link'). 실패해도 exe 는 그대로 만들고 아이콘만 기본값 (경고)
// - Linux(Claude Code 환경, wine 없음): resedit (순수 JS) — Windows 에서 켠 적은 없음 (docs/desktop.md 주의)
"use strict";
const fs = require("fs");
const path = require("path");

module.exports = async function afterPack(context) {
  if (context.electronPlatformName !== "win32") return;
  const info = context.packager.appInfo;
  const exe = path.join(context.appOutDir, `${info.productFilename}.exe`);
  const ico = path.join(__dirname, "icon.ico");
  if (process.platform === "win32" || process.env.USE_WINE === "1") {
    try {
      const rcedit = require("rcedit");
      await rcedit(exe, {
        icon: ico,
        "file-version": info.version,
        "product-version": info.version,
        "version-string": {
          ProductName: info.productName, FileDescription: info.productName, CompanyName: info.companyName || "StockApp",
          LegalCopyright: info.copyright || "", OriginalFilename: `${info.productFilename}.exe`, InternalName: info.productFilename,
        },
      });
      console.log(`  • 아이콘·버전 정보 넣음 (rcedit): ${path.basename(exe)} ${info.version}`);
    } catch (e) {
      console.warn(`  • [경고] 아이콘을 못 넣음 — exe 는 기본 아이콘으로 만듦: ${e.message || e}`);
    }
    return;
  }
  const ResEdit = await import("resedit");

  const exeObj = ResEdit.NtExecutable.from(fs.readFileSync(exe), { ignoreCert: true });
  const res = ResEdit.NtExecutableResource.from(exeObj);

  // 아이콘: Electron 기본 아이콘 묶음을 우리 아이콘으로
  const iconFile = ResEdit.Data.IconFile.from(fs.readFileSync(ico));
  const groups = ResEdit.Resource.IconGroupEntry.fromEntries(res.entries);
  if (!groups.length) throw new Error("exe 안에 아이콘 묶음이 없음");
  for (const g of groups) {
    ResEdit.Resource.IconGroupEntry.replaceIconsForResource(
      res.entries,
      g.id,
      g.lang,
      iconFile.icons.map((i) => i.data)
    );
  }

  // 버전 정보 (파일 속성 → 자세히)
  const [vi] = ResEdit.Resource.VersionInfo.fromEntries(res.entries);
  if (vi) {
    const v = info.version.split(".").map((n) => parseInt(n, 10) || 0);
    while (v.length < 4) v.push(0);
    vi.setFileVersion(v[0], v[1], v[2], v[3], 1033);
    vi.setProductVersion(v[0], v[1], v[2], v[3], 1033);
    const lang = { lang: 1033, codepage: 1200 };
    vi.setStringValues(lang, {
      ProductName: info.productName,
      FileDescription: info.productName,
      CompanyName: info.companyName || "StockApp",
      LegalCopyright: info.copyright || "",
      OriginalFilename: `${info.productFilename}.exe`,
      InternalName: info.productFilename,
      FileVersion: info.version,
      ProductVersion: info.version,
    });
    vi.outputToResourceEntries(res.entries);
  }

  res.outputResource(exeObj);
  fs.writeFileSync(exe, Buffer.from(exeObj.generate()));
  console.log(`  • 아이콘·버전 정보 넣음 (resedit): ${path.basename(exe)} ${info.version}`);
};
