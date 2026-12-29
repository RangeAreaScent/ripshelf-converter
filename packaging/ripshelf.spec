# -*- mode: python ; coding: utf-8 -*-
# 배포용 앱 묶음. packaging/build.sh가 환경 변수를 채워서 부른다.
import os

ROOT = os.path.dirname(SPECPATH)
VERSION = os.environ["VERSION"]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=[(os.path.join(os.environ["TOOLS_DIR"], t), "bin") for t in ("ffmpeg", "ffprobe", "lame", "cd-paranoia")],
    datas=[(os.path.join(ROOT, f), ".") for f in ("index.html", "i18n.js", "icon.icns")]
          + [(os.environ["LICENSE_DIR"], "licenses")],
)
pyz = PYZ(a.pure)
# X utf8: Finder에서 켠 앱은 로케일이 없을 수 있다. 한글 파일명·태그가 섞인 출력을 항상 UTF-8로 읽는다
exe = EXE(pyz, a.scripts, [("X utf8", None, "OPTION")], exclude_binaries=True, name="RipShelfConverter",
          console=False, target_arch="arm64", codesign_identity=os.environ.get("SIGN_ID") or None)
coll = COLLECT(exe, a.binaries, a.datas, name="RipShelfConverter")
app = BUNDLE(
    coll,
    name="RipShelf Converter.app",
    icon=os.path.join(ROOT, "icon.icns"),
    bundle_identifier="app.ripshelf.converter",
    version=VERSION,
    info_plist={
        "CFBundleDisplayName": "RipShelf Converter",
        "LSMinimumSystemVersion": "13.0",
        "LSApplicationCategoryType": "public.app-category.music",
        "NSHighResolutionCapable": True,
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},     # 화면은 127.0.0.1에서 읽는다
    },
)
