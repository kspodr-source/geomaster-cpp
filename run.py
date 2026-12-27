#!/usr/bin/env python3
"""
Единый лаунчер GeoMaster (C++17 Back-end + Python Front-end).

Возможности:
  1. Проверка обновлений и автообновление с GitHub (`git fetch` + `git merge --ff-only`).
  2. Умная автопересборка C++17 бэкенда при изменении любых файлов в `backend/`.
  3. Бесшовное обновление и перезапуск прямо из окна приложения (без блокировки бинарника).

Флаги запуска:
  python3 run.py                # Обычный запуск (автообновление + автопересборка + GUI)
  python3 run.py --check-only   # Только проверить обновления и статус C++ сборки
  python3 run.py --no-update    # Запустить без проверки обновлений при старте
  python3 run.py --rebuild      # Принудительно пересобрать C++ бэкенд перед запуском
  python3 run.py --port 8080    # Указать порт для C++ сервера
"""

from __future__ import annotations

import argparse
import os
import platform
import socket
import stat
import subprocess
import sys
import time
import urllib.request

from updater import (
    EXIT_REBUILD_AND_RESTART,
    EXIT_UPDATE_AND_RESTART,
    apply_git_update,
    build_backend,
    check_for_updates,
    get_backend_paths,
    get_backend_status,
)

IS_FROZEN = getattr(sys, "frozen", False)
IS_WIN = platform.system() == "Windows"
ROOT = (
    os.path.abspath(sys._MEIPASS)
    if IS_FROZEN and hasattr(sys, "_MEIPASS")
    else os.path.dirname(os.path.abspath(__file__))
)
BACKEND_DIR = os.path.join(ROOT, "backend")
FRONTEND_DIR = os.path.join(ROOT, "frontend")
DATA_FILE = os.path.join(ROOT, "data", "countries.json")


def _get_save_file() -> str:
    if not IS_FROZEN:
        return os.path.join(ROOT, "progress.geomaster")
    sys_name = platform.system()
    if sys_name == "Darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "GeoMaster")
    elif sys_name == "Windows":
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "GeoMaster")
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share", "GeoMaster")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "progress.geomaster")


SAVE_FILE = _get_save_file()
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def pick_free_port(preferred: int) -> int:
    for port in (preferred, 0):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("127.0.0.1", port))
                return int(s.getsockname()[1])
        except OSError:
            continue
    return preferred


def wait_for_server(url: str, timeout: float = 8.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with _LOCAL_OPENER.open(f"{url}/api/health", timeout=0.6) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


def stop_server(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except Exception:
        proc.kill()
        try:
            proc.wait(timeout=2)
        except Exception:
            pass


def print_check_report() -> int:
    print("[GeoMaster] Проверка обновлений Git...")
    info = check_for_updates(ROOT, fetch=True)
    if info["isGitRepo"]:
        print(f"  Ветка:     {info['branch']} (локально: {info['localCommit']}, удалённо: {info['remoteCommit'] or '—'})")
    print(f"  Статус:    {info['message']}")
    if info["commits"]:
        print("  Новые коммиты:")
        for line in info["commits"]:
            print(f"    • {line}")
    if info["hasLocalChanges"]:
        print("  Внимание:  есть незакоммиченные локальные изменения в отслеживаемых файлах.")

    bstat = get_backend_status(ROOT)
    print("\n[GeoMaster] Статус C++17 бэкенда:")
    print(f"  Бинарник:  {bstat['binaryPath']} ({'найден' if bstat['binaryExists'] else 'не собран'})")
    print(f"  Компилятор:{' '}{bstat['compiler']}")
    print(f"  Хэш кода:  {bstat['sourceHash']}")
    print(f"  Сборка:    {'требуется пересборка — ' + bstat['reason'] if bstat['needsRebuild'] else bstat['reason']}")
    return 0


def run_startup_update(port: str) -> None:
    print("[GeoMaster] Проверяем наличие обновлений...")
    info = check_for_updates(ROOT, fetch=True)
    if info.get("error"):
        print(f"[GeoMaster] Проверка обновлений пропущена: {info['error']}")
        return

    if not info.get("updateAvailable"):
        print(f"[GeoMaster] {info['message']}")
        return

    print(f"[GeoMaster] {info['message']}")
    for line in info.get("commits", []):
        print(f"  • {line}")

    res = apply_git_update(ROOT)
    if not res["ok"]:
        print(f"[GeoMaster] Не удалось обновиться: {res['message']}")
        return

    print(f"[GeoMaster] {res['message']}")
    if res["launcherChanged"]:
        print("[GeoMaster] Обновлён сам лаунчер — перезапускаем run.py...")
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--no-update", "--port", port])


def ensure_backend_ready(force: bool = False) -> None:
    ok, msg = build_backend(ROOT, force=force)
    print(f"[GeoMaster] {msg}")
    if not ok:
        sys.exit(1)


def _run_frozen_app(preferred_port: int) -> None:
    # Direct import ensures PyInstaller automatically bundles frontend + PySide6 + QtWebEngine
    from frontend.app import run_gui

    port = pick_free_port(preferred_port)
    api_url = f"http://127.0.0.1:{port}"
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    os.environ["no_proxy"] = "127.0.0.1,localhost"
    os.environ["GEOMASTER_API_URL"] = api_url
    os.environ["GEOMASTER_MANAGED"] = "1"

    server_bin = get_backend_paths(ROOT)["binary"]
    if os.path.isfile(server_bin) and not IS_WIN:
        try:
            st = os.stat(server_bin)
            os.chmod(server_bin, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass

    popen_kwargs = {"cwd": BACKEND_DIR if os.path.isdir(BACKEND_DIR) else ROOT}
    if IS_WIN:
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    proc = subprocess.Popen(
        [server_bin, "--port", str(port), "--data", DATA_FILE, "--save", SAVE_FILE],
        **popen_kwargs,
    )
    try:
        if not wait_for_server(api_url):
            print("[GeoMaster] Ошибка: встроенный C++ сервер не ответил вовремя.")
            sys.exit(1)
        rc = run_gui(api_url)
        sys.exit(rc)
    finally:
        stop_server(proc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Лаунчер ГеоМастер (C++17 + Python)")
    parser.add_argument("--check-only", action="store_true", help="Только проверить обновления и выйти")
    parser.add_argument("--no-update", action="store_true", help="Пропустить автообновление при запуске")
    parser.add_argument("--rebuild", action="store_true", help="Принудительно пересобрать C++ сервер")
    parser.add_argument("--port", default=os.environ.get("GEOMASTER_PORT", "8080"), help="Порт C++ бэкенда")
    # parse_known_args ignores macOS LaunchServices -psn_0_... arguments cleanly
    args, _ = parser.parse_known_args()

    try:
        preferred_port = int(args.port)
    except ValueError:
        preferred_port = 8080

    if IS_FROZEN:
        _run_frozen_app(preferred_port)
        return

    if args.check_only:
        sys.exit(print_check_report())

    if not args.no_update:
        run_startup_update(str(preferred_port))

    force_rebuild = args.rebuild
    os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
    os.environ.setdefault("no_proxy", "127.0.0.1,localhost")

    venv_python = os.path.join(ROOT, ".venv", "bin", "python")
    gui_python = venv_python if os.path.isfile(venv_python) and os.access(venv_python, os.X_OK) else sys.executable

    while True:
        ensure_backend_ready(force=force_rebuild)
        force_rebuild = False

        port = pick_free_port(preferred_port)
        api_url = f"http://127.0.0.1:{port}"
        server_bin = get_backend_paths(ROOT)["binary"]
        proc = subprocess.Popen(
            [server_bin, "--port", str(port), "--data", DATA_FILE, "--save", SAVE_FILE],
            cwd=BACKEND_DIR,
        )
        exit_code = 0
        try:
            if not wait_for_server(api_url):
                print("[GeoMaster] Ошибка: C++ сервер не ответил вовремя.")
                sys.exit(1)

            env = os.environ.copy()
            env["GEOMASTER_API_URL"] = api_url
            env["GEOMASTER_MANAGED"] = "1"
            gui = subprocess.run([gui_python, os.path.join(FRONTEND_DIR, "app.py")], env=env)
            exit_code = gui.returncode
        finally:
            stop_server(proc)

        if exit_code == EXIT_UPDATE_AND_RESTART:
            print("[GeoMaster] Запрошено обновление из приложения — скачиваем с Git...")
            res = apply_git_update(ROOT)
            print(f"[GeoMaster] {res['message']}")
            if res.get("ok") and res.get("launcherChanged"):
                print("[GeoMaster] Лаунчер обновился — перезапуск процесса...")
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--no-update", "--port", str(preferred_port)])
            force_rebuild = bool(res.get("backendChanged"))
            continue

        if exit_code == EXIT_REBUILD_AND_RESTART:
            print("[GeoMaster] Запрошена принудительная пересборка C++ бэкенда...")
            force_rebuild = True
            continue

        break


if __name__ == "__main__":
    main()
