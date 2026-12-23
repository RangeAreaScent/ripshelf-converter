#!/bin/bash
# RipShelf Converter 설치: 가상환경을 만들고 "RipShelf Converter.app"을 만든다. 여러 번 실행해도 된다.
cd "$(dirname "$0")" || exit 1

[ "$(uname)" = "Darwin" ] || { echo "RipShelf Converter runs on macOS only."; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || { echo "Python 3.9 or newer is required: https://www.python.org/downloads/macos/"; exit 1; }
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
.venv/bin/pip install -q -r requirements.txt || exit 1

APP="RipShelf Converter.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp icon.icns "$APP/Contents/Resources/icon.icns"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>RipShelf Converter</string>
  <key>CFBundleDisplayName</key><string>RipShelf Converter</string>
  <key>CFBundleIdentifier</key><string>app.ripshelf.converter</string>
  <key>CFBundleExecutable</key><string>RipShelfConverter</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.music</string>
</dict>
</plist>
PLIST
cat > "$APP/Contents/MacOS/RipShelfConverter" <<'LAUNCH'
#!/bin/bash
# 앱 실행 파일. 이 .app은 프로젝트 폴더 안에 있어야 한다 (setup.command가 만든다).
PROJECT="$(cd "$(dirname "$0")/../../.." && pwd)"
if [ ! -x "$PROJECT/.venv/bin/python" ] || [ ! -f "$PROJECT/app.py" ]; then
  osascript -e 'display alert "RipShelf Converter" message "Keep this app inside the RipShelf Converter folder, and run setup.command once."'
  exit 1
fi
mkdir -p "$HOME/Library/Logs"
cd "$PROJECT" && exec .venv/bin/python app.py >> "$HOME/Library/Logs/RipShelfConverter.log" 2>&1
LAUNCH
chmod +x "$APP/Contents/MacOS/RipShelfConverter"
touch "$APP"

missing=""
for t in ffmpeg ffprobe lame; do PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" command -v "$t" >/dev/null || missing="$missing $t"; done
[ -z "$missing" ] || echo "Missing:$missing. Install with: brew install ffmpeg lame"
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" command -v cd-paranoia >/dev/null || echo "Optional, for CD ripping with error correction: brew install libcdio-paranoia"
echo "Done. Double-click \"$APP\" to start."
