#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
ROOT_ANDROID_DIR="$(pwd)"
KEYSTORE_PATH="$ROOT_ANDROID_DIR/debug.keystore"

RUN_NUM="${GITHUB_RUN_NUMBER:-0}"
if [ "$RUN_NUM" -gt 0 ] 2>/dev/null; then
  VER_CODE=$((1000 + RUN_NUM))
  VER_NAME="2.1.${RUN_NUM}"
else
  COMMIT_CNT="$(git rev-list --count HEAD 2>/dev/null || echo 100)"
  VER_CODE=$((500 + COMMIT_CNT))
  VER_NAME="2.1.0"
fi

echo "[GeoMaster Android] Версия сборки: versionName=${VER_NAME}, versionCode=${VER_CODE}"

echo "[GeoMaster Android] Подготовка www/..."
rm -rf www
mkdir -p www/data
cp -R ../frontend/ui/* www/
cp ../data/countries.json ../data/rivers.json ../data/cities.json ../data/seas.json ../data/mountains.json ../data/world-110m.json ../data/world-50m.json www/data/

# Stamp exact build version into www/index.html so in-app updater knows its installed version
python3 - "$VER_NAME" << 'PYEOF'
import sys, re
ver = sys.argv[1]
p = "www/index.html"
txt = open(p, encoding="utf-8").read()
txt, count = re.subn(
    r'const\s+APP_VERSION\s*=\s*[^;]+;',
    f'const APP_VERSION = window.GEOMASTER_APP_VERSION || "{ver}";',
    txt,
    count=1,
)
if count != 1:
    raise SystemExit("ERROR: Failed to stamp APP_VERSION into www/index.html")
open(p, "w", encoding="utf-8").write(txt)
PYEOF

echo "[GeoMaster Android] Установка Capacitor..."
npm install

if [ ! -d "android" ]; then
  npx cap add android
fi

echo "[GeoMaster Android] Установка иконки GeoMaster..."
RES_DIR="android/app/src/main/res"
rm -rf "$RES_DIR/mipmap-anydpi-v26"
for d in mdpi hdpi xhdpi xxhdpi xxxhdpi; do
  mkdir -p "$RES_DIR/mipmap-$d"
  cp "icons/ic_launcher_${d}.png" "$RES_DIR/mipmap-$d/ic_launcher.png"
  cp "icons/ic_launcher_${d}.png" "$RES_DIR/mipmap-$d/ic_launcher_round.png"
  cp "icons/ic_launcher_${d}.png" "$RES_DIR/mipmap-$d/ic_launcher_foreground.png"
done

npx cap sync android

echo "[GeoMaster Android] Привязка постоянного ключа подписи и versionCode в app/build.gradle..."
python3 - "$KEYSTORE_PATH" "$VER_CODE" "$VER_NAME" << 'PYEOF'
import sys, re

ks_path, ver_code, ver_name = sys.argv[1], sys.argv[2], sys.argv[3]
gradle_path = "android/app/build.gradle"
txt = open(gradle_path, encoding="utf-8").read()

txt = re.sub(r'versionCode\s+\d+', f'versionCode {ver_code}', txt)
txt = re.sub(r'versionName\s+"[^"]*"', f'versionName "{ver_name}"', txt)

if "gmFixed" not in txt:
    signing_cfg = f"""    signingConfigs {{
        gmFixed {{
            storeFile file("{ks_path}")
            storePassword "android"
            keyAlias "androiddebugkey"
            keyPassword "android"
            storeType "PKCS12"
        }}
    }}
"""
    if re.search(r'\bdebug\s*\{', txt):
        txt = re.sub(r'(\s*buildTypes\s*\{)', '\n' + signing_cfg + r'\1', txt, count=1)
        txt = re.sub(r'(\bdebug\s*\{)', r'\1\n            signingConfig signingConfigs.gmFixed', txt, count=1)
    else:
        txt = re.sub(
            r'(\s*buildTypes\s*\{)',
            '\n' + signing_cfg + r'\1\n        debug {\n            signingConfig signingConfigs.gmFixed\n        }',
            txt,
            count=1,
        )
    if re.search(r'\brelease\s*\{', txt):
        txt = re.sub(r'(\brelease\s*\{)', r'\1\n            signingConfig signingConfigs.gmFixed', txt, count=1)

open(gradle_path, "w", encoding="utf-8").write(txt)
PYEOF

echo "[GeoMaster Android] Сборка APK..."
cd android
./gradlew assembleDebug

APK_OUT="app/build/outputs/apk/debug/app-debug.apk"
echo "[GeoMaster Android] Проверка сертификата подписи APK..."
CERT_INFO="$(keytool -printcert -jarfile "$APK_OUT" || true)"
echo "$CERT_INFO" | head -n 6
if ! echo "$CERT_INFO" | grep -q "CN=GeoMaster"; then
  echo "[ОШИБКА] APK подписан не нашим постоянным ключом GeoMaster!"
  exit 1
fi

echo ""
echo "[GeoMaster Android] Готово! Подпись CN=GeoMaster подтверждена."
echo "APK: $(pwd)/$APK_OUT"
