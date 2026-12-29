#!/bin/bash
# 배포용 DMG를 만든다. FFmpeg·LAME·libcdio·cd-paranoia를 소스에서 빌드해 앱 안에 담는다.
#
# 필요: Apple Silicon Mac, Xcode 명령줄 도구, setup.command를 한 번 실행한 상태
# 사용: packaging/build.sh                 서명·공증 없이 (시험용)
#       SIGN_ID="Developer ID Application: 이름 (팀ID)" NOTARY_PROFILE=이름 packaging/build.sh
#       NOTARY_PROFILE은 'xcrun notarytool store-credentials 이름'으로 미리 만든다.
set -euo pipefail

VERSION=1.0.0
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK:-${TMPDIR%/}/ripshelf-build}"
PREFIX="$WORK/prefix"
SIGN_ID="${SIGN_ID:-}"
NOTARY_PROFILE="${NOTARY_PROFILE:-}"
APP_NAME="RipShelf Converter"
APP="$ROOT/dist/$APP_NAME.app"
DMG="$ROOT/dist/RipShelf-Converter-$VERSION-arm64.dmg"
PY="$ROOT/.venv/bin/python"
export MACOSX_DEPLOYMENT_TARGET=13.0
CFLAGS="-arch arm64 -mmacosx-version-min=$MACOSX_DEPLOYMENT_TARGET -O2"
JOBS="$(sysctl -n hw.ncpu)"

[[ "$WORK" != *" "* ]] || { echo "WORK must not contain spaces: $WORK" >&2; exit 1; }   # configure가 실패한다
[ -x "$PY" ] || { echo "Run setup.command first" >&2; exit 1; }

# ---- 소스 받기: SHA-256은 Homebrew 수식에 적힌 값 ----
fetch() {  # 이름 URL SHA256 → $WORK/이름/src 에 푼다
    local dir="$WORK/$1" file
    file="$dir/$(basename "$2")"
    mkdir -p "$dir/src"
    [ -f "$file" ] || curl -fsSL --retry 3 -o "$file" "$2"
    echo "$3  $file" | shasum -a 256 -c -
    tar -xf "$file" -C "$dir/src"
}
fetch ffmpeg https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz \
    464beb5e7bf0c311e68b45ae2f04e9cc2af88851abb4082231742a74d97b524c
fetch lame https://downloads.sourceforge.net/project/lame/lame/3.100/lame-3.100.tar.gz \
    ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e
fetch libcdio https://github.com/libcdio/libcdio/releases/download/2.4.0/libcdio-2.4.0.tar.gz \
    bf7cde63762bb12db7755c395c441e49406fde7e1d9f9a9be7e3b940b1f405d7
fetch paranoia "https://github.com/libcdio/libcdio-paranoia/releases/download/release-10.2%2B2.0.2/libcdio-paranoia-10.2+2.0.2.tar.gz" \
    99488b8b678f497cb2e2f4a1a9ab4a6329c7e2537a366d5e4fef47df52907ff6

FFMPEG_SRC="$WORK/ffmpeg/src/ffmpeg-8.1.2"
LAME_SRC="$WORK/lame/src/lame-3.100"
CDIO_SRC="$WORK/libcdio/src/libcdio-2.4.0"
PARANOIA_SRC="$WORK/paranoia/src/libcdio-paranoia-10.2+2.0.2"

# ---- 도구 빌드: 시스템 라이브러리만 쓰는 정적 실행 파일 ----
if [ ! -x "$PREFIX/bin/lame" ]; then
    (cd "$LAME_SRC"
     ./configure --prefix="$PREFIX" --disable-shared --enable-static --disable-dependency-tracking --disable-debug \
         CFLAGS="$CFLAGS" LDFLAGS="$CFLAGS"
     make -j"$JOBS"
     make install)
fi
if [ ! -x "$PREFIX/bin/ffprobe" ]; then          # LGPL 구성 (GPL 부분과 외부 라이브러리 없음)
    (cd "$FFMPEG_SRC"
     ./configure --arch=arm64 --cc=clang --disable-autodetect --enable-pthreads --enable-zlib \
         --disable-network --disable-doc --disable-ffplay --disable-devices --disable-shared --enable-static \
         --extra-cflags="$CFLAGS" --extra-ldflags="$CFLAGS"
     make -j"$JOBS" ffmpeg ffprobe
     mkdir -p "$PREFIX/bin"
     cp ffmpeg ffprobe "$PREFIX/bin/")
fi
# libcdio 두 개의 configure는 pkg-config가 없으면 멈춘다. 켠 기능에는 pkg-config로 찾을 것이 없고
# libcdio 위치는 LIBCDIO_*로 직접 알려 주므로, 항상 성공하는 명령으로 대신한다
if [ ! -f "$PREFIX/lib/libcdio.a" ]; then
    (cd "$CDIO_SRC"
     ./configure --prefix="$PREFIX" --disable-shared --enable-static --disable-dependency-tracking --disable-cxx \
         --disable-cddb --disable-vcd-info --disable-example-progs --without-cd-drive --without-cd-info \
         --without-cdda-player --without-cd-read --without-iso-info --without-iso-read \
         PKG_CONFIG=/usr/bin/true CFLAGS="$CFLAGS" LDFLAGS="$CFLAGS"
     make -j"$JOBS"
     make install)
fi
if [ ! -x "$PREFIX/bin/cd-paranoia" ]; then
    (cd "$PARANOIA_SRC"
     ./configure --prefix="$PREFIX" --disable-shared --enable-static --disable-dependency-tracking --disable-example-progs \
         PKG_CONFIG=/usr/bin/true LIBCDIO_CFLAGS="-I$PREFIX/include" \
         LIBCDIO_LIBS="-L$PREFIX/lib -lcdio -liconv -framework CoreFoundation -framework IOKit -framework DiskArbitration" \
         CFLAGS="$CFLAGS" LDFLAGS="$CFLAGS"
     make -j"$JOBS"
     make install)
fi
for b in ffmpeg ffprobe lame cd-paranoia; do
    outside="$(otool -L "$PREFIX/bin/$b" | tail -n +2 | grep -vE '^[[:space:]]*(/usr/lib/|/System/)' || true)"
    [ -z "$outside" ] || { echo "$b links outside the system: $outside" >&2; exit 1; }
done

# ---- 라이선스 모으기 ----
LIC="$(mktemp -d "$WORK/licenses.XXXXXX")"
cp "$ROOT/LICENSE" "$LIC/RipShelf-Converter-GPL-3.0.txt"
cp "$ROOT/packaging/THIRD_PARTY.md" "$LIC/"
cp "$FFMPEG_SRC/COPYING.LGPLv2.1" "$LIC/FFmpeg-COPYING.LGPLv2.1.txt"
cp "$FFMPEG_SRC/LICENSE.md" "$LIC/FFmpeg-LICENSE.md"
cp "$LAME_SRC/COPYING" "$LIC/LAME-COPYING.txt"
cp "$CDIO_SRC/COPYING" "$LIC/libcdio-COPYING.txt"
cp "$PARANOIA_SRC/COPYING" "$LIC/libcdio-paranoia-COPYING.txt"

"$PY" -m pip install -q pyinstaller==6.22.3
"$PY" - "$LIC" <<'PYTHON'
import importlib.metadata as md, pathlib, shutil, sys, sysconfig
out = pathlib.Path(sys.argv[1])
shutil.copy(pathlib.Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", out / "Python-LICENSE.txt")
for dist in md.distributions():
    name = dist.metadata["Name"]
    if name.lower() in ("pip", "setuptools"):
        continue
    for f in dist.files or []:
        src = pathlib.Path(dist.locate_file(f))
        if f.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")) and src.suffix != ".py" and src.is_file():
            shutil.copy(src, out / f"{name}-{f.name}")
PYTHON

# ---- 앱 묶기 (SIGN_ID가 있으면 PyInstaller가 hardened runtime으로 서명한다) ----
TOOLS_DIR="$PREFIX/bin" LICENSE_DIR="$LIC" VERSION="$VERSION" SIGN_ID="$SIGN_ID" \
    "$PY" -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath "$ROOT/dist" --workpath "$WORK/pyi" "$ROOT/packaging/ripshelf.spec"
codesign --verify --deep --strict "$APP"

# ---- 공증 + DMG ----
notarize() {
    local out
    out="$(xcrun notarytool submit "$1" --keychain-profile "$NOTARY_PROFILE" --wait)" || true    # 거절돼도 결과는 보여 준다
    echo "$out"
    grep -q "status: Accepted" <<<"$out" || { echo "Not accepted. See: xcrun notarytool log <id> --keychain-profile $NOTARY_PROFILE" >&2; exit 1; }
}
if [ -n "$SIGN_ID" ] && [ -n "$NOTARY_PROFILE" ]; then      # 앱에도 공증표를 붙여 두면 인터넷 없이도 열린다
    ditto -c -k --keepParent "$APP" "$WORK/app.zip"
    notarize "$WORK/app.zip"
    xcrun stapler staple "$APP"
fi
STAGE="$(mktemp -d "$WORK/dmg.XXXXXX")"
ditto "$APP" "$STAGE/$APP_NAME.app"
ditto "$LIC" "$STAGE/Licenses"
ln -s /Applications "$STAGE/Applications"
chmod 755 "$STAGE"
hdiutil create -quiet -ov -volname "$APP_NAME" -srcfolder "$STAGE" -format UDZO "$DMG"
if [ -n "$SIGN_ID" ]; then
    codesign --sign "$SIGN_ID" --timestamp "$DMG"
fi
if [ -n "$SIGN_ID" ] && [ -n "$NOTARY_PROFILE" ]; then
    notarize "$DMG"
    xcrun stapler staple "$DMG"
    spctl --assess --type execute -v "$APP"
fi
shasum -a 256 "$DMG"
