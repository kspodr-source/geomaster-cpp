#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "[GeoMaster Android] Подготовка www/..."
rm -rf www
mkdir -p www/data
cp -R ../frontend/ui/* www/
cp ../data/countries.json ../data/rivers.json ../data/cities.json ../data/seas.json ../data/mountains.json ../data/world-110m.json ../data/world-50m.json ../data/world-10m.json www/data/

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

echo "[GeoMaster Android] Сборка APK..."
mkdir -p "$HOME/.android"
cp debug.keystore "$HOME/.android/debug.keystore"
cd android
./gradlew assembleDebug

echo ""
echo "[GeoMaster Android] Готово!"
echo "APK: $(pwd)/app/build/outputs/apk/debug/app-debug.apk"
