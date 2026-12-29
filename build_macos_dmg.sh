#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
ROOT_DIR="$(pwd)"

echo "[GeoMaster macOS] 1. Сборка C++17 бэкенда..."
clang++ -std=c++17 -O2 -Wall -Wextra -pthread backend/main.cpp -o backend/geomaster_server
chmod +x backend/geomaster_server

echo "[GeoMaster macOS] 2. Подготовка Python окружения (.venv)..."
if [ ! -x ".venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.11 .venv
  elif [ -x "$HOME/.local/bin/uv" ]; then
    "$HOME/.local/bin/uv" venv --python 3.11 .venv
  else
    python3 -m venv .venv
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python PySide6 certifi pyinstaller
elif [ -x "$HOME/.local/bin/uv" ]; then
  "$HOME/.local/bin/uv" pip install --python .venv/bin/python PySide6 certifi pyinstaller
else
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install PySide6 certifi pyinstaller
fi

echo "[GeoMaster macOS] 3. Генерация иконки GeoMaster.icns..."
mkdir -p build/GeoMaster.iconset
ICON_SRC="android/icons/icon-512.png"
ICON_ARG=""
if [ -f "$ICON_SRC" ] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
  sips -z 16 16     "$ICON_SRC" --out build/GeoMaster.iconset/icon_16x16.png >/dev/null
  sips -z 32 32     "$ICON_SRC" --out build/GeoMaster.iconset/icon_16x16@2x.png >/dev/null
  sips -z 32 32     "$ICON_SRC" --out build/GeoMaster.iconset/icon_32x32.png >/dev/null
  sips -z 64 64     "$ICON_SRC" --out build/GeoMaster.iconset/icon_32x32@2x.png >/dev/null
  sips -z 128 128   "$ICON_SRC" --out build/GeoMaster.iconset/icon_128x128.png >/dev/null
  sips -z 256 256   "$ICON_SRC" --out build/GeoMaster.iconset/icon_128x128@2x.png >/dev/null
  sips -z 256 256   "$ICON_SRC" --out build/GeoMaster.iconset/icon_256x256.png >/dev/null
  sips -z 512 512   "$ICON_SRC" --out build/GeoMaster.iconset/icon_256x256@2x.png >/dev/null
  sips -z 512 512   "$ICON_SRC" --out build/GeoMaster.iconset/icon_512x512.png >/dev/null
  cp "$ICON_SRC" build/GeoMaster.iconset/icon_512x512@2x.png
  iconutil -c icns build/GeoMaster.iconset -o build/GeoMaster.icns
  ICON_ARG="--icon build/GeoMaster.icns"
fi

echo "[GeoMaster macOS] 4. Сборка автономного GeoMaster.app через PyInstaller..."
mkdir -p build
APP_VER="$(python3 - << 'PYEOF'
import os, re, subprocess, json, urllib.request
run_num = os.environ.get("GITHUB_RUN_NUMBER", "").strip()
if run_num.isdigit() and int(run_num) > 0:
    print(f"2.1.{run_num}")
    raise SystemExit
best = 0
try:
    tags = subprocess.check_output(["git", "tag"], text=True).splitlines()
    for t in tags:
        m = re.match(r"^v?2\.1\.(\d+)$", t.strip())
        if m: best = max(best, int(m.group(1)))
except Exception:
    pass
try:
    req = urllib.request.Request(
        "https://github.com/kspodr-source/geomaster-cpp/releases/latest",
        headers={"User-Agent": "GeoMasterBuild"},
    )
    final_url = urllib.request.urlopen(req, timeout=5).geturl()
    m = re.search(r"/releases/tag/v?2\.1\.(\d+)", final_url)
    if m: best = max(best, int(m.group(1)))
except Exception:
    pass
try:
    req = urllib.request.Request(
        "https://api.github.com/repos/kspodr-source/geomaster-cpp/actions/runs?per_page=1",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "GeoMasterBuild"},
    )
    data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode())
    runs = data.get("workflow_runs") or []
    if runs and runs[0].get("run_number"):
        best = max(best, int(runs[0]["run_number"]))
except Exception:
    pass
print(f"2.1.{best}" if best > 0 else "2.1.0")
PYEOF
)"
echo "$APP_VER" > build/app_version.txt
echo "[GeoMaster macOS] Версия сборки: v${APP_VER}"

rm -rf dist/GeoMaster dist/GeoMaster.app build/GeoMaster
.venv/bin/pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "GeoMaster" \
  --osx-bundle-identifier "com.geomaster.app" \
  $ICON_ARG \
  --paths "$ROOT_DIR" \
  --paths "$ROOT_DIR/frontend" \
  --add-data "frontend/ui:frontend/ui" \
  --add-data "build/app_version.txt:data" \
  --add-data "data/countries.json:data" \
  --add-data "data/rivers.json:data" \
  --add-data "data/cities.json:data" \
  --add-data "data/seas.json:data" \
  --add-data "data/mountains.json:data" \
  --add-data "data/world-50m.json:data" \
  --add-data "data/world-110m.json:data" \
  --add-binary "backend/geomaster_server:backend" \
  --hidden-import "frontend.app" \
  --hidden-import "frontend.dialogs" \
  --hidden-import "frontend.api_client" \
  --hidden-import "frontend.theme" \
  --collect-all certifi \
  run.py

echo "[GeoMaster macOS] 5. Подпись (ad-hoc) автономного бандла..."
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${APP_VER}" "dist/GeoMaster.app/Contents/Info.plist" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string ${APP_VER}" "dist/GeoMaster.app/Contents/Info.plist" || true
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion ${APP_VER}" "dist/GeoMaster.app/Contents/Info.plist" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string ${APP_VER}" "dist/GeoMaster.app/Contents/Info.plist" || true
codesign --force --deep --sign - "dist/GeoMaster.app"

echo "[GeoMaster macOS] 6. Упаковка releases/GeoMaster-macOS.dmg..."
mkdir -p releases
rm -rf build/dmg_stage releases/GeoMaster-macOS.dmg
mkdir -p build/dmg_stage
cp -R "dist/GeoMaster.app" build/dmg_stage/
ln -s /Applications build/dmg_stage/Applications
hdiutil create -volname "GeoMaster" -srcfolder build/dmg_stage -ov -format UDZO releases/GeoMaster-macOS.dmg
rm -rf build/dmg_stage

# On local macOS machines, install into /Applications and remove dist/ duplicates so Spotlight shows only 1 app
if [ -z "${CI:-}" ] && [ -w "/Applications" ]; then
  echo "[GeoMaster macOS] 7. Установка в /Applications/GeoMaster.app и очистка дубликатов из dist/..."
  LSREG="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
  rm -rf /Applications/GeoMaster.app
  ditto "dist/GeoMaster.app" /Applications/GeoMaster.app
  "$LSREG" -u "$(pwd)/dist/GeoMaster.app" 2>/dev/null || true
  rm -rf dist/GeoMaster.app dist/GeoMaster
  "$LSREG" -f /Applications/GeoMaster.app 2>/dev/null || true
fi

echo ""
echo "[GeoMaster macOS] Готово!"
ls -lh /Applications/GeoMaster.app releases/GeoMaster-macOS.dmg 2>/dev/null || ls -lh dist/GeoMaster.app releases/GeoMaster-macOS.dmg
