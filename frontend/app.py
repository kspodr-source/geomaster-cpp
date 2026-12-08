#!/usr/bin/env python3
"""
GeoMaster Desktop Frontend (PySide6 + QtWebEngine).
Renders the modern glassmorphic multi-theme UI (Nordic Dark / GeoPulse Pro / Editorial Atlas)
over the local C++17 SRS REST backend, with native dialogs for Cloud Sync, Storage, and Updates.
"""

from __future__ import annotations

import json
import os
import sys

from PySide6.QtCore import QObject, QUrl, Slot
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineScript, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

from api_client import FirebaseCloudClient, GeoMasterApiClient
from dialogs import StorageCloudDialog, UpdatesDialog
from theme import build_qss

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI_INDEX_PATH = os.path.join(ROOT_DIR, "frontend", "ui", "index.html")
WORLD_TOPO_50M = os.path.join(ROOT_DIR, "data", "world-50m.json")
WORLD_TOPO_PATH = WORLD_TOPO_50M if os.path.isfile(WORLD_TOPO_50M) else os.path.join(ROOT_DIR, "data", "world-110m.json")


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


class GeoMasterWindow(QMainWindow):
    def __init__(self, api_url: str) -> None:
        super().__init__()
        self.api_url = api_url
        self.api = GeoMasterApiClient(api_url)
        self.cloud = FirebaseCloudClient()
        self.exit_code = 0

        self.setWindowTitle("ГеоМастер — 195 стран · SM-2")
        self.resize(1240, 820)
        self.setMinimumSize(980, 680)
        self.current_theme = "lavender"
        self.setStyleSheet(build_qss(self.current_theme))

        self.web = QWebEngineView(self)
        s = self.web.settings()
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        self.setCentralWidget(self.web)

        self.channel = QWebChannel(self.web.page())
        self.bridge = UiBridge(self)
        self.channel.registerObject("bridge", self.bridge)
        self.web.page().setWebChannel(self.channel)

        self._inject_bootstrap_data()
        self.web.setUrl(QUrl.fromLocalFile(UI_INDEX_PATH))

    def _inject_bootstrap_data(self) -> None:
        topo_json = "null"
        if os.path.isfile(WORLD_TOPO_PATH):
            with open(WORLD_TOPO_PATH, "r", encoding="utf-8") as f:
                topo_json = f.read()

        js = (
            f"window.GEOMASTER_API_URL = {json.dumps(self.api_url)};\n"
            f"window.WORLD_TOPO = {topo_json};\n"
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

    def _notify_mutated(self) -> None:
        self.web.page().runJavaScript("if (window.refreshTelemetry) refreshTelemetry();")

    def _request_exit(self, code: int) -> None:
        self.exit_code = code
        self.close()


def main() -> None:
    api_url = os.environ.get("GEOMASTER_API_URL", "http://127.0.0.1:8080")
    app = QApplication(sys.argv)
    win = GeoMasterWindow(api_url)
    win.show()
    rc = app.exec()
    sys.exit(win.exit_code if win.exit_code else rc)


if __name__ == "__main__":
    main()
