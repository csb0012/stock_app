// electron-builder afterPack: exe 의 아이콘·버전 정보를 바꿈 (resedit — 순수 JS 라 Linux 에서 빌드해도 wine 이 필요 없음)
// package.json build.win.signAndEditExecutable=false 로 electron-builder 의 rcedit(wine 필요)를 끄고 이걸로 대신한다.
"use strict";
const fs = require("fs");
const path = require("path");

module.exports = async function afterPack(context) {
  if (context.electronPlatformName !== "win32") return;
  const ResEdit = await import("resedit");
  const info = context.packager.appInfo;
  const exe = path.join(context.appOutDir, `${info.productFilename}.exe`);
  const ico = path.join(__dirname, "icon.ico");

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
  console.log(`  • 아이콘·버전 정보 넣음: ${path.basename(exe)} ${info.version}`);
};
