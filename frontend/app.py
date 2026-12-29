#!/usr/bin/env python3
"""
GeoMaster Desktop Frontend (PySide6 + QtWebEngine).
Renders the modern glassmorphic multi-theme UI (Nordic Dark / GeoPulse Pro / Editorial Atlas)
over the local C++17 SRS REST backend, with native dialogs for Cloud Sync, Storage, and Updates.
"""

from __future__ import annotations

import json
import os
import platform
import re
import ssl
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser

try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _SSL_CTX = ssl.create_default_context()

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEnginePage, QWebEngineScript, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow

try:
    from frontend.api_client import FirebaseCloudClient, GeoMasterApiClient
    from frontend.dialogs import StorageCloudDialog, UpdatesDialog
    from frontend.theme import build_qss
except ImportError:
    from api_client import FirebaseCloudClient, GeoMasterApiClient
    from dialogs import StorageCloudDialog, UpdatesDialog
    from theme import build_qss


def _get_resource_root() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.abspath(sys._MEIPASS)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _get_user_data_dir(resource_root: str) -> str:
    if not getattr(sys, "frozen", False):
        return os.path.join(resource_root, "data")
    sys_name = platform.system()
    if sys_name == "Darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "GeoMaster")
    elif sys_name == "Windows":
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "GeoMaster")
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share", "GeoMaster")
    os.makedirs(base, exist_ok=True)
    return base


ROOT_DIR = _get_resource_root()
USER_DATA_DIR = _get_user_data_dir(ROOT_DIR)
UI_INDEX_PATH = os.path.join(ROOT_DIR, "frontend", "ui", "index.html")
WORLD_TOPO_50M = os.path.join(ROOT_DIR, "data", "world-50m.json")
WORLD_TOPO_110M = os.path.join(ROOT_DIR, "data", "world-110m.json")
WORLD_TOPO_PATH = WORLD_TOPO_50M if os.path.isfile(WORLD_TOPO_50M) else WORLD_TOPO_110M
RIVERS_DATA_PATH = os.path.join(ROOT_DIR, "data", "rivers.json")
CITIES_DATA_PATH = os.path.join(ROOT_DIR, "data", "cities.json")
SEAS_DATA_PATH = os.path.join(ROOT_DIR, "data", "seas.json")
MOUNTAINS_DATA_PATH = os.path.join(ROOT_DIR, "data", "mountains.json")
APP_VERSION_PATH = os.path.join(ROOT_DIR, "data", "app_version.txt")
UI_PREFS_PATH = os.path.join(USER_DATA_DIR, "ui_prefs.json")


def _load_app_version() -> str:
    if os.path.isfile(APP_VERSION_PATH):
        try:
            ver = open(APP_VERSION_PATH, "r", encoding="utf-8").read().strip().lstrip("vV")
            if ver:
                return ver
        except Exception:
            pass
    return "2.1.0"


def _open_url_in_system_browser(url_str: str) -> bool:
    u = str(url_str or "").strip()
    if not (u.startswith("https://") or u.startswith("http://")):
        return False
    try:
        if QDesktopServices.openUrl(QUrl(u)):
            return True
    except Exception:
        pass
    try:
        return bool(webbrowser.open(u))
    except Exception:
        return False


class _PopupExternalInterceptor(QWebEnginePage):
    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.scheme() in ("http", "https"):
            _open_url_in_system_browser(url.toString())
        self.deleteLater()
        return False


class ExternalLinkPage(QWebEnginePage):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._interceptors: list = []

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.scheme() in ("http", "https") and url.host() not in ("127.0.0.1", "localhost"):
            _open_url_in_system_browser(url.toString())
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    def createWindow(self, _window_type):
        p = _PopupExternalInterceptor(self)
        self._interceptors.append(p)
        p.destroyed.connect(lambda _=None, ref=p: self._interceptors.remove(ref) if ref in self._interceptors else None)
        return p


def load_ui_prefs() -> dict:
    if os.path.isfile(UI_PREFS_PATH):
        try:
            with open(UI_PREFS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"theme": "lavender", "alpha": 84, "blur": 24, "winOpacity": 100}


def save_ui_prefs(prefs: dict) -> None:
    try:
        os.makedirs(os.path.dirname(UI_PREFS_PATH), exist_ok=True)
        with open(UI_PREFS_PATH, "w", encoding="utf-8") as f:
            json.dump(prefs, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class UiBridge(QObject):
    def __init__(self, window: "GeoMasterWindow") -> None:
        super().__init__(window)
        self._win = window

    @Slot(int)
    def openStorage(self, tab_idx: int) -> None:
        self._win.open_storage_modal(tab_idx)

    @Slot()
    def openUpdates(self) -> None:
        self._win.open_updates_modal()

    @Slot(float)
    def setWindowOpacity(self, val: float) -> None:
        self._win.setWindowOpacity(max(0.65, min(1.0, float(val))))

    @Slot(str)
    def syncTheme(self, key: str) -> None:
        self._win.current_theme = key
        self._win.setStyleSheet(build_qss(key))

    @Slot(str)
    def savePrefs(self, prefs_json: str) -> None:
        try:
            prefs = json.loads(prefs_json)
            if isinstance(prefs, dict):
                self._win.prefs.update(prefs)
                save_ui_prefs(self._win.prefs)
        except Exception:
            pass

    @Slot(str, result=bool)
    def openExternalUrl(self, url: str) -> bool:
        return _open_url_in_system_browser(url)

    @Slot()
    def checkLatestReleaseAsync(self) -> None:
        self._win.check_latest_release_async()

    @Slot(str, str, result=str)
    def saveTextFile(self, suggested_name: str, content: str) -> str:
        name = suggested_name or "progress.geomaster"
        ext = os.path.splitext(name)[1].lower()
        if ext == ".csv":
            flt = "CSV (*.csv);;Все файлы (*)"
        elif ext in (".geomaster", ".json"):
            flt = "GeoMaster (*.geomaster *.json);;Все файлы (*)"
        else:
            flt = "Все файлы (*)"
        path, _ = QFileDialog.getSaveFileName(self._win, "Сохранить файл", name, flt)
        if not path:
            return "cancelled"
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return path
        except Exception as ex:
            return f"error:{ex}"


class GeoMasterWindow(QMainWindow):
    def __init__(self, api_url: str) -> None:
        super().__init__()
        self.api_url = api_url
        self.api = GeoMasterApiClient(api_url)
        self.cloud = FirebaseCloudClient()
        self.exit_code = 0

        self.setWindowTitle("ГеоМастер — 195 стран · SM-2")
        self.setMinimumSize(980, 680)
        self.prefs = load_ui_prefs()
        w = int(self.prefs.get("winW", 1240))
        h = int(self.prefs.get("winH", 820))
        self.resize(max(980, w), max(680, h))
        if "winX" in self.prefs and "winY" in self.prefs:
            self.move(int(self.prefs["winX"]), int(self.prefs["winY"]))
        self.current_theme = str(self.prefs.get("theme", "lavender"))
        self.setStyleSheet(build_qss(self.current_theme))
        win_op = float(self.prefs.get("winOpacity", 100)) / 100.0
        self.setWindowOpacity(max(0.65, min(1.0, win_op)))

        self.web = QWebEngineView(self)
        self.web.setPage(ExternalLinkPage(self.web))
        self.web.setContextMenuPolicy(Qt.NoContextMenu)
        s = self.web.settings()
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        self.setCentralWidget(self.web)

        self.channel = QWebChannel(self.web.page())
        self.bridge = UiBridge(self)
        self.channel.registerObject("bridge", self.bridge)
        self.web.page().setWebChannel(self.channel)
        self.web.page().profile().downloadRequested.connect(self._handle_download)

        self._inject_bootstrap_data()
        self.web.setUrl(QUrl.fromLocalFile(UI_INDEX_PATH))

    def _handle_download(self, item: QWebEngineDownloadRequest) -> None:
        suggested = item.downloadFileName() or "GeoMaster_Export"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить файл", suggested)
        if not path:
            item.cancel()
            return
        item.setDownloadDirectory(os.path.dirname(path))
        item.setDownloadFileName(os.path.basename(path))
        item.accept()

    def _inject_bootstrap_data(self) -> None:
        topo_json = "null"
        if os.path.isfile(WORLD_TOPO_PATH):
            with open(WORLD_TOPO_PATH, "r", encoding="utf-8") as f:
                topo_json = f.read()
        topo110_json = "null"
        if os.path.isfile(WORLD_TOPO_110M):
            with open(WORLD_TOPO_110M, "r", encoding="utf-8") as f:
                topo110_json = f.read()
        rivers_json = "[]"
        if os.path.isfile(RIVERS_DATA_PATH):
            with open(RIVERS_DATA_PATH, "r", encoding="utf-8") as f:
                rivers_json = f.read()
        cities_json = "[]"
        if os.path.isfile(CITIES_DATA_PATH):
            with open(CITIES_DATA_PATH, "r", encoding="utf-8") as f:
                cities_json = f.read()
        seas_json = "[]"
        if os.path.isfile(SEAS_DATA_PATH):
            with open(SEAS_DATA_PATH, "r", encoding="utf-8") as f:
                seas_json = f.read()
        mountains_json = "[]"
        if os.path.isfile(MOUNTAINS_DATA_PATH):
            with open(MOUNTAINS_DATA_PATH, "r", encoding="utf-8") as f:
                mountains_json = f.read()

        app_version = _load_app_version()
        is_frozen = bool(getattr(sys, "frozen", False))
        js = (
            f"window.GEOMASTER_API_URL = {json.dumps(self.api_url)};\n"
            f"window.GEOMASTER_APP_VERSION = {json.dumps(app_version)};\n"
            f"window.GEOMASTER_FROZEN = {json.dumps(is_frozen)};\n"
            f"window.UI_PREFS = {json.dumps(self.prefs, ensure_ascii=False)};\n"
            f"window.WORLD_TOPO = {topo_json};\n"
            f"window.WORLD_TOPO_110M = {topo110_json};\n"
            f"window.RIVERS_DATA = {rivers_json};\n"
            f"window.CITIES_DATA = {cities_json};\n"
            f"window.SEAS_DATA = {seas_json};\n"
            f"window.MOUNTAINS_DATA = {mountains_json};\n"
        )
        script = QWebEngineScript()
        script.setName("geomaster_bootstrap")
        script.setSourceCode(js)
        script.setInjectionPoint(QWebEngineScript.DocumentCreation)
        script.setWorldId(QWebEngineScript.MainWorld)
        self.web.page().scripts().insert(script)

    def open_storage_modal(self, tab_idx: int) -> None:
        dlg = StorageCloudDialog(self.api, self.cloud, self._notify_mutated, initial_tab=tab_idx, parent=self)
        dlg.setStyleSheet(build_qss(self.current_theme))
        dlg.exec()

    def open_updates_modal(self) -> None:
        dlg = UpdatesDialog(self._request_exit, parent=self)
        dlg.setStyleSheet(build_qss(self.current_theme))
        dlg.exec()

    def check_latest_release_async(self) -> None:
        def _worker() -> None:
            result = {"ok": False, "tag": "", "version": "", "htmlUrl": "https://github.com/kspodr-source/geomaster-cpp/releases/latest", "downloadUrl": "", "assetName": "", "error": ""}
            try:
                is_win = platform.system() == "Windows"
                tag = ""
                html_url = result["htmlUrl"]
                dl_url = ""
                asset_name = ""

                # 1. Rate-limit-free redirect check via github.com/releases/latest
                try:
                    req = urllib.request.Request(html_url, headers={"User-Agent": "GeoMaster/2.1"}, method="HEAD")
                    with urllib.request.urlopen(req, timeout=8, context=_SSL_CTX) as resp:
                        final_url = resp.geturl()
                    m = re.search(r"/releases/tag/([^/?#]+)", final_url)
                    if m:
                        tag = urllib.parse.unquote(m.group(1)).strip()
                        html_url = final_url
                except Exception:
                    pass

                # 2. Fallback to GitHub API (also gives exact asset names if not rate-limited)
                if not tag:
                    try:
                        api_req = urllib.request.Request(
                            "https://api.github.com/repos/kspodr-source/geomaster-cpp/releases/latest",
                            headers={"Accept": "application/vnd.github+json", "User-Agent": "GeoMaster/2.1"},
                        )
                        with urllib.request.urlopen(api_req, timeout=8, context=_SSL_CTX) as resp:
                            rel = json.loads(resp.read().decode("utf-8"))
                        tag = str(rel.get("tag_name") or "").strip()
                        html_url = str(rel.get("html_url") or html_url)
                        for a in (rel.get("assets") or []):
                            n = str(a.get("name") or "")
                            if is_win and (n.lower().endswith(".zip") or n.lower().endswith(".exe")):
                                dl_url = str(a.get("browser_download_url") or "")
                                asset_name = n
                                break
                            if (not is_win) and n.lower().endswith(".dmg"):
                                dl_url = str(a.get("browser_download_url") or "")
                                asset_name = n
                                break
                    except Exception:
                        pass

                # 3. Fallback to raw.githubusercontent.com/data/version.json
                if not tag:
                    try:
                        vreq = urllib.request.Request(
                            "https://raw.githubusercontent.com/kspodr-source/geomaster-cpp/main/data/version.json",
                            headers={"User-Agent": "GeoMaster/2.1"},
                        )
                        with urllib.request.urlopen(vreq, timeout=8, context=_SSL_CTX) as resp:
                            vd = json.loads(resp.read().decode("utf-8"))
                        tag = str(vd.get("tag") or ("v" + str(vd.get("version") or ""))).strip()
                    except Exception:
                        pass

                if tag:
                    if not dl_url:
                        asset_name = "GeoMaster-Windows.zip" if is_win else "GeoMaster-macOS.dmg"
                        dl_url = f"https://github.com/kspodr-source/geomaster-cpp/releases/download/{urllib.parse.quote(tag)}/{asset_name}"
                    result.update({
                        "ok": True,
                        "tag": tag,
                        "version": tag.lstrip("vV"),
                        "htmlUrl": html_url,
                        "downloadUrl": dl_url,
                        "assetName": asset_name,
                    })
                else:
                    result["error"] = "Не удалось получить версию с GitHub."
            except Exception as ex:
                result["error"] = str(ex)

            payload_js = json.dumps(result, ensure_ascii=False)
            QTimer.singleShot(
                0,
                self,
                lambda: self.web.page().runJavaScript(
                    f"if (window.__onDesktopUpdateCheckResult) window.__onDesktopUpdateCheckResult({payload_js});"
                ),
            )

        threading.Thread(target=_worker, daemon=True).start()

    def _notify_mutated(self) -> None:
        self.web.page().runJavaScript("if (window.refreshTelemetry) refreshTelemetry();")

    def _request_exit(self, code: int) -> None:
        self.exit_code = code
        self.close()

    def closeEvent(self, event) -> None:
        g = self.geometry()
        self.prefs["winX"] = g.x()
        self.prefs["winY"] = g.y()
        self.prefs["winW"] = g.width()
        self.prefs["winH"] = g.height()
        save_ui_prefs(self.prefs)
        # 7.1 Auto-sync to Firebase on window close if logged in
        if self.cloud.is_logged_in:
            try:
                raw = self.api.export_geomaster()
                self.cloud.push_state(json.loads(raw.decode("utf-8")))
            except Exception:
                pass
        super().closeEvent(event)


def run_gui(api_url: str) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = GeoMasterWindow(api_url)
    win.show()
    win.raise_()
    win.activateWindow()
    rc = app.exec()
    return win.exit_code if win.exit_code else rc


def main() -> None:
    api_url = os.environ.get("GEOMASTER_API_URL", "http://127.0.0.1:8080")
    sys.exit(run_gui(api_url))


if __name__ == "__main__":
    main()
