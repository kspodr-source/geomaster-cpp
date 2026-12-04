"""
Модуль автообновления через Git и умной пересборки C++17 бэкенда для ГеоМастер.
Использует только стандартную библиотеку Python.
"""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

EXIT_UPDATE_AND_RESTART = 42
EXIT_REBUILD_AND_RESTART = 43

IS_WIN = platform.system() == "Windows"


def get_project_root() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def get_backend_paths(root_dir: Optional[str] = None) -> Dict[str, str]:
    root = os.path.abspath(root_dir or get_project_root())
    backend_dir = os.path.join(root, "backend")
    bin_name = "geomaster_server.exe" if IS_WIN else "geomaster_server"
    return {
        "root": root,
        "backend_dir": backend_dir,
        "binary": os.path.join(backend_dir, bin_name),
        "hash_file": os.path.join(backend_dir, ".build_hash"),
        "main_cpp": os.path.join(backend_dir, "main.cpp"),
    }


def _run_cmd(
    args: List[str], cwd: str, timeout: float = 20.0
) -> Tuple[int, str, str]:
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"Команда не найдена: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"Таймаут выполнения команды: {' '.join(args)}"
    except Exception as exc:
        return 1, "", str(exc)


def list_backend_sources(root_dir: Optional[str] = None) -> List[str]:
    paths = get_backend_paths(root_dir)
    backend_dir = paths["backend_dir"]
    if not os.path.isdir(backend_dir):
        return []
    result: List[str] = []
    for name in sorted(os.listdir(backend_dir)):
        if name.endswith((".cpp", ".hpp", ".h", ".cc", ".cxx")) or name in ("Makefile", "CMakeLists.txt"):
            full = os.path.join(backend_dir, name)
            if os.path.isfile(full):
                result.append(full)
    return result


def compute_backend_fingerprint(root_dir: Optional[str] = None) -> str:
    """SHA-256 от содержимого всех исходников C++ бэкенда."""
    h = hashlib.sha256()
    for path in list_backend_sources(root_dir):
        h.update(os.path.basename(path).encode("utf-8"))
        h.update(b"\0")
        with open(path, "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    return h.hexdigest()


def detect_cpp_compiler() -> Optional[str]:
    return shutil.which("g++") or shutil.which("clang++") or shutil.which("c++")


def needs_backend_rebuild(root_dir: Optional[str] = None) -> Tuple[bool, str]:
    """
    Возвращает (нужна_ли_пересборка, причина).
    Проверяет: наличие бинарника, SHA-256 исходников и время модификации (mtime).
    """
    paths = get_backend_paths(root_dir)
    binary = paths["binary"]
    hash_file = paths["hash_file"]

    if not os.path.exists(binary):
        return True, "Исполняемый файл C++ сервера ещё не собран"

    current_fp = compute_backend_fingerprint(root_dir)
    saved_fp = ""
    if os.path.exists(hash_file):
        try:
            with open(hash_file, "r", encoding="utf-8") as f:
                saved_fp = f.read().strip()
        except Exception:
            saved_fp = ""

    if saved_fp and saved_fp != current_fp:
        return True, "Исходный код C++ бэкенда изменился (обновлён хэш исходников)"

    try:
        bin_mtime = os.path.getmtime(binary)
        for src in list_backend_sources(root_dir):
            if os.path.getmtime(src) > bin_mtime + 0.5:
                return True, f"Файл {os.path.basename(src)} новее бинарника сервера"
    except OSError:
        return True, "Не удалось проверить дату модификации бинарника"

    if not saved_fp:
        # Бинарник существует, но .build_hash ещё не записан — запишем для будущих проверок
        try:
            with open(hash_file, "w", encoding="utf-8") as f:
                f.write(current_fp)
        except OSError:
            pass

    return False, "Бинарник C++ бэкенда актуален"


def get_backend_status(root_dir: Optional[str] = None) -> Dict[str, Any]:
    paths = get_backend_paths(root_dir)
    need, reason = needs_backend_rebuild(root_dir)
    fp = compute_backend_fingerprint(root_dir)
    return {
        "binaryPath": paths["binary"],
        "binaryExists": os.path.exists(paths["binary"]),
        "compiler": detect_cpp_compiler() or "не найден",
        "needsRebuild": need,
        "reason": reason,
        "sourceHash": fp[:12],
    }


def build_backend(root_dir: Optional[str] = None, force: bool = False) -> Tuple[bool, str]:
    """
    Умно пересобирает C++17 бэкенд.
    Компиляция идёт во временный файл, затем выполняется атомарная замена бинарника.
    """
    paths = get_backend_paths(root_dir)
    if not force:
        need, reason = needs_backend_rebuild(root_dir)
        if not need:
            return True, reason

    compiler = detect_cpp_compiler()
    if not compiler:
        return (
            False,
            "Не найден компилятор C++ (g++ / clang++). "
            "macOS: xcode-select --install | Linux: sudo apt install g++ | Windows: MinGW-w64.",
        )

    binary = paths["binary"]
    tmp_binary = binary + ".tmp"
    cmd = [
        compiler,
        "-std=c++17",
        "-O2",
        "-Wall",
        "-Wextra",
        "main.cpp",
        "-o",
        os.path.basename(tmp_binary),
    ]
    if IS_WIN:
        cmd.append("-lws2_32")
    else:
        cmd.append("-pthread")

    code, out, err = _run_cmd(cmd, cwd=paths["backend_dir"], timeout=120.0)
    if code != 0:
        if os.path.exists(tmp_binary):
            try:
                os.remove(tmp_binary)
            except OSError:
                pass
        details = err or out or f"Код возврата {code}"
        return False, f"Ошибка компиляции C++:\n{details}"

    try:
        os.replace(tmp_binary, binary)
    except OSError as exc:
        if os.path.exists(tmp_binary):
            try:
                os.remove(tmp_binary)
            except OSError:
                pass
        return False, f"Не удалось заменить бинарник (возможно, сервер ещё запущен): {exc}"

    fp = compute_backend_fingerprint(root_dir)
    try:
        with open(paths["hash_file"], "w", encoding="utf-8") as f:
            f.write(fp)
    except OSError:
        pass

    return True, f"C++ бэкенд успешно собран ({os.path.basename(compiler)}, хэш {fp[:8]})"


def _resolve_upstream(root: str, branch: str) -> Optional[str]:
    code, upstream, _ = _run_cmd(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], cwd=root
    )
    if code == 0 and upstream:
        return upstream
    if branch and branch != "HEAD":
        candidate = f"origin/{branch}"
        c2, _, _ = _run_cmd(["git", "rev-parse", "--verify", candidate], cwd=root)
        if c2 == 0:
            return candidate
    for fallback in ("origin/main", "origin/master"):
        c3, _, _ = _run_cmd(["git", "rev-parse", "--verify", fallback], cwd=root)
        if c3 == 0:
            return fallback
    return None


def check_for_updates(root_dir: Optional[str] = None, fetch: bool = True) -> Dict[str, Any]:
    """
    Проверяет наличие обновлений в Git-репозитории без изменения рабочих файлов.
    """
    root = os.path.abspath(root_dir or get_project_root())
    info: Dict[str, Any] = {
        "gitAvailable": bool(shutil.which("git")),
        "isGitRepo": False,
        "branch": "",
        "upstream": "",
        "localCommit": "",
        "remoteCommit": "",
        "behindCount": 0,
        "aheadCount": 0,
        "updateAvailable": False,
        "hasLocalChanges": False,
        "commits": [],
        "error": None,
        "message": "",
    }

    if not info["gitAvailable"]:
        info["error"] = "Git не установлен в системе."
        info["message"] = info["error"]
        return info

    code, inside, _ = _run_cmd(["git", "rev-parse", "--is-inside-work-tree"], cwd=root)
    if code != 0 or inside.lower() != "true":
        info["error"] = "Папка не подключена к Git-репозиторию (обновление с GitHub недоступно)."
        info["message"] = info["error"]
        return info
    info["isGitRepo"] = True

    _, branch, _ = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    _, local_short, _ = _run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=root)
    info["branch"] = branch or "main"
    info["localCommit"] = local_short

    # Проверяем только отслеживаемые файлы (progress.geomaster и кэш не мешают)
    _, porcelain, _ = _run_cmd(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root)
    info["hasLocalChanges"] = bool(porcelain.strip())

    if fetch:
        fcode, _, ferr = _run_cmd(["git", "fetch", "--quiet", "--prune"], cwd=root, timeout=15.0)
        if fcode != 0:
            info["error"] = f"Не удалось связаться с удалённым Git-репозиторием: {ferr or 'нет сети'}"
            info["message"] = info["error"]
            return info

    upstream = _resolve_upstream(root, info["branch"])
    if not upstream:
        info["error"] = "Не настроен удалённый репозиторий (origin / upstream)."
        info["message"] = info["error"]
        return info
    info["upstream"] = upstream

    _, remote_short, _ = _run_cmd(["git", "rev-parse", "--short", upstream], cwd=root)
    info["remoteCommit"] = remote_short

    c_cnt, counts_out, _ = _run_cmd(
        ["git", "rev-list", "--left-right", "--count", f"HEAD...{upstream}"], cwd=root
    )
    if c_cnt == 0 and counts_out:
        parts = counts_out.split()
        if len(parts) == 2:
            info["aheadCount"] = int(parts[0])
            info["behindCount"] = int(parts[1])

    info["updateAvailable"] = info["behindCount"] > 0
    if info["updateAvailable"]:
        _, log_out, _ = _run_cmd(
            ["git", "log", "--oneline", "-n", "10", f"HEAD..{upstream}"], cwd=root
        )
        info["commits"] = [line for line in log_out.splitlines() if line.strip()]
        info["message"] = f"Доступно обновление: новых коммитов — {info['behindCount']} ({local_short} → {remote_short})"
    else:
        info["message"] = f"Установлена актуальная версия ({info['branch']} · {local_short})"

    return info


def apply_git_update(root_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Скачивает обновления через `git pull --ff-only` и сообщает, изменился ли C++ бэкенд или лаунчер.
    """
    root = os.path.abspath(root_dir or get_project_root())
    status = check_for_updates(root, fetch=True)
    result: Dict[str, Any] = {
        "ok": False,
        "updated": False,
        "oldCommit": status.get("localCommit", ""),
        "newCommit": status.get("localCommit", ""),
        "changedFiles": [],
        "backendChanged": False,
        "launcherChanged": False,
        "message": "",
    }

    if status.get("error"):
        result["message"] = status["error"]
        return result

    if not status.get("updateAvailable"):
        result["ok"] = True
        result["updated"] = False
        result["message"] = status["message"]
        return result

    if status.get("hasLocalChanges"):
        result["message"] = (
            "Обнаружены локальные правки в отслеживаемых файлах Git. "
            "Сохраните или откатите их (`git stash`), чтобы безопасно обновиться."
        )
        return result

    _, old_full, _ = _run_cmd(["git", "rev-parse", "HEAD"], cwd=root)
    upstream = status["upstream"]

    # Пытаемся выполнить безопасный fast-forward merge
    pcode, pout, perr = _run_cmd(["git", "merge", "--ff-only", upstream], cwd=root, timeout=30.0)
    if pcode != 0:
        result["message"] = f"Не удалось применить обновление (fast-forward): {perr or pout}"
        return result

    _, new_full, _ = _run_cmd(["git", "rev-parse", "HEAD"], cwd=root)
    _, new_short, _ = _run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=root)

    _, diff_out, _ = _run_cmd(["git", "diff", "--name-only", old_full, new_full], cwd=root)
    changed = [line.strip() for line in diff_out.splitlines() if line.strip()]

    backend_changed = any(
        f.startswith("backend/") and (f.endswith((".cpp", ".hpp", ".h", ".cc", ".cxx")) or f.endswith(("Makefile", "CMakeLists.txt")))
        for f in changed
    )
    launcher_changed = any(f in ("run.py", "updater.py") for f in changed)

    result["ok"] = True
    result["updated"] = (old_full != new_full)
    result["newCommit"] = new_short
    result["changedFiles"] = changed
    result["backendChanged"] = backend_changed
    result["launcherChanged"] = launcher_changed
    result["message"] = f"Обновлено до {new_short} (изменено файлов: {len(changed)})"
    return result
