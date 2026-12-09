@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title GeoMaster — Windows Launcher
cd /d "%~dp0"

set NO_PROXY=127.0.0.1,localhost
set no_proxy=127.0.0.1,localhost

echo ============================================
echo   GeoMaster — Запуск на Windows
echo ============================================
echo.

:: 1. Проверка Python
where python >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Python не найден. Установите Python 3.10+ с https://www.python.org/
    pause
    exit /b 1
)

:: 2. Создание виртуального окружения и установка зависимостей
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Создаём виртуальное окружение .venv...
    python -m venv .venv
)

".venv\Scripts\python.exe" -c "import PySide6, certifi" >nul 2>nul
if errorlevel 1 (
    echo [2/3] Устанавливаем PySide6 и certifi...
    ".venv\Scripts\pip.exe" install --upgrade pip
    ".venv\Scripts\pip.exe" install PySide6 certifi
)

:: 3. Сборка C++17 бэкенда если отсутствует
if not exist "backend\geomaster_server.exe" (
    echo [3/3] Собираем C++17 бэкенд...
    where cmake >nul 2>nul
    if not errorlevel 1 (
        cmake -S backend -B backend\build -DCMAKE_BUILD_TYPE=Release
        cmake --build backend\build --config Release
        if exist "backend\build\Release\geomaster_server.exe" (
            copy /Y "backend\build\Release\geomaster_server.exe" "backend\geomaster_server.exe" >nul
        ) else if exist "backend\build\geomaster_server.exe" (
            copy /Y "backend\build\geomaster_server.exe" "backend\geomaster_server.exe" >nul
        )
    ) else (
        where g++ >nul 2>nul
        if not errorlevel 1 (
            g++ -std=c++17 -O2 backend\main.cpp -o backend\geomaster_server.exe -lws2_32
        ) else (
            echo [ВНИМАНИЕ] Не найден cmake или g++. Попробуем собрать через встроенный updater.py...
        )
    )
)

echo.
echo Запускаем GeoMaster...
".venv\Scripts\python.exe" run.py --no-update
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Приложение завершилось с ошибкой.
    pause
)
