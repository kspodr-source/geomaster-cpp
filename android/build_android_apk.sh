#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "[GeoMaster Android] Подготовка www/..."
rm -rf www
mkdir -p www/data
cp -R ../frontend/ui/* www/
cp ../data/countries.json ../data/world-110m.json ../data/world-50m.json ../data/world-10m.json www/data/

echo "[GeoMaster Android] Установка Capacitor..."
npm install

if [ ! -d "android" ]; then
  npx cap add android
fi

npx cap sync android

echo "[GeoMaster Android] Сборка APK..."
cd android
./gradlew assembleDebug

echo ""
echo "[GeoMaster Android] Готово!"
echo "APK: $(pwd)/app/build/outputs/apk/debug/app-debug.apk"
