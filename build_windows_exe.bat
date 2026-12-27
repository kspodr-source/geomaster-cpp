@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title GeoMaster — Сборка Windows EXE
cd /d "%~dp0"

echo ============================================
echo   GeoMaster — Сборка портативного .EXE
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
)

".venv\Scripts\pip.exe" install --upgrade pip
".venv\Scripts\pip.exe" install PySide6 certifi pyinstaller

if not exist "backend\geomaster_server.exe" (
    echo Собираем C++17 бэкенд...
    cmake -S backend -B backend\build -DCMAKE_BUILD_TYPE=Release
    cmake --build backend\build --config Release
    if exist "backend\build\Release\geomaster_server.exe" (
        copy /Y "backend\build\Release\geomaster_server.exe" "backend\geomaster_server.exe" >nul
    ) else if exist "backend\build\geomaster_server.exe" (
        copy /Y "backend\build\geomaster_server.exe" "backend\geomaster_server.exe" >nul
    )
)

echo Собираем GeoMaster.exe через PyInstaller...
".venv\Scripts\pyinstaller.exe" --noconfirm --windowed --name "GeoMaster" ^
    --paths "." --paths "frontend" ^
    --add-data "frontend\ui;frontend\ui" ^
    --add-data "data;data" ^
    --add-binary "backend\geomaster_server.exe;backend" ^
    --hidden-import "frontend.app" ^
    --hidden-import "frontend.dialogs" ^
    --hidden-import "frontend.api_client" ^
    --hidden-import "frontend.theme" ^
    --collect-all certifi ^
    run.py

echo.
echo Готово! Исполняемый файл: dist\GeoMaster\GeoMaster.exe
pause
