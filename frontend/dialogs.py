"""
Modal dialogs for GeoMaster PySide6 UI:
- StorageCloudDialog: Local progress file, JSON export/import, Anki CSV export,
  Firebase Cloud Sync (Sign In / Sign Up / Reset Password / Merge / Push), Reset progress.
- UpdatesDialog: Git update check, commit log, Update & Restart, Rebuild C++ backend.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import urllib.request
import webbrowser
from typing import Callable, Optional

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from frontend.api_client import FirebaseCloudClient, GeoMasterApiClient
except ImportError:
    from api_client import FirebaseCloudClient, GeoMasterApiClient

ROOT_DIR = (
    os.path.abspath(sys._MEIPASS)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
    else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

try:
    from updater import (
        EXIT_REBUILD_AND_RESTART,
        EXIT_UPDATE_AND_RESTART,
        check_for_updates,
        get_backend_status,
    )
except Exception:
    EXIT_UPDATE_AND_RESTART = 42
    EXIT_REBUILD_AND_RESTART = 43
    check_for_updates = None
    get_backend_status = None


class StorageCloudDialog(QDialog):
    def __init__(
        self,
        api: GeoMasterApiClient,
        cloud: FirebaseCloudClient,
        on_changed: Callable[[], None],
        initial_tab: int = 0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.api = api
        self.cloud = cloud
        self.on_changed = on_changed
        self.setWindowTitle("Хранение прогресса и облако")
        self.resize(520, 420)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        tabs = QTabWidget()
        tabs.addTab(self._build_local_tab(), "Файл и резервная копия")
        tabs.addTab(self._build_cloud_tab(), "Облако (Firebase)")
        tabs.addTab(self._build_anki_tab(), "Экспорт Anki")
        tabs.setCurrentIndex(initial_tab)
        root.addWidget(tabs)

        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn_close)
        root.addLayout(row)

    def _build_local_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        info = QLabel(
            "Прогресс автоматически сохраняется C++ сервером в файл\n"
            "progress.geomaster в корне проекта (формат v2, совместим с веб/Android версией)."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        btn_export = QPushButton("Экспортировать .geomaster файл...")
        btn_export.setObjectName("PrimaryBtn")
        btn_export.clicked.connect(self._export_geomaster)
        lay.addWidget(btn_export)

        btn_import = QPushButton("Импортировать .geomaster файл...")
        btn_import.clicked.connect(self._import_geomaster)
        lay.addWidget(btn_import)

        lay.addStretch()

        btn_reset = QPushButton("Сбросить весь прогресс")
        btn_reset.setObjectName("SrsBtn1")
        btn_reset.clicked.connect(self._reset_progress)
        lay.addWidget(btn_reset)
        return w

    def _build_cloud_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        self.lbl_cloud_status = QLabel()
        self.lbl_cloud_status.setWordWrap(True)
        lay.addWidget(self.lbl_cloud_status)

        form = QFormLayout()
        self.inp_email = QLineEdit()
        self.inp_email.setPlaceholderText("email@example.com")
        self.inp_pass = QLineEdit()
        self.inp_pass.setEchoMode(QLineEdit.Password)
        self.inp_pass.setPlaceholderText("Пароль (мин. 6 символов)")
        form.addRow("Email:", self.inp_email)
        form.addRow("Пароль:", self.inp_pass)
        lay.addLayout(form)

        row1 = QHBoxLayout()
        btn_in = QPushButton("Войти и синхронизировать")
        btn_in.setObjectName("PrimaryBtn")
        btn_in.clicked.connect(self._cloud_sign_in)
        btn_up = QPushButton("Регистрация")
        btn_up.clicked.connect(self._cloud_sign_up)
        row1.addWidget(btn_in)
        row1.addWidget(btn_up)
        lay.addLayout(row1)

        row2 = QHBoxLayout()
        btn_sync = QPushButton("Синхронизировать сейчас")
        btn_sync.clicked.connect(self._cloud_sync_now)
        btn_out = QPushButton("Выйти")
        btn_out.clicked.connect(self._cloud_sign_out)
        row2.addWidget(btn_sync)
        row2.addWidget(btn_out)
        lay.addLayout(row2)

        lay.addStretch()
        self._refresh_cloud_status()
        return w

    def _build_anki_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)
        lbl = QLabel(
            "Выгружает все 195 стран в CSV-файл, готовый для импорта в Anki "
            "(с тегами регионов, столицами и ссылками на флаги)."
        )
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        btn = QPushButton("Скачать GeoMaster_Anki_AllCountries.csv...")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self._export_anki)
        lay.addWidget(btn)
        lay.addStretch()
        return w

    def _refresh_cloud_status(self) -> None:
        if self.cloud.is_logged_in:
            self.lbl_cloud_status.setText(f"Подключено к Firebase: {self.cloud.email}")
        else:
            self.lbl_cloud_status.setText("Не авторизован. Войдите в аккаунт GeoMaster для синхронизации.")

    def _export_geomaster(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить прогресс", "progress.geomaster", "GeoMaster (*.geomaster *.json)")
        if not path:
            return
        try:
            data = self.api.export_geomaster()
            with open(path, "wb") as f:
                f.write(data)
            QMessageBox.information(self, "Готово", f"Прогресс сохранён в:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))

    def _import_geomaster(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Импорт прогресса", "", "GeoMaster (*.geomaster *.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                obj = json.load(f)
            self.api.import_geomaster(obj, uid=self.cloud.uid or "")
            self.on_changed()
            QMessageBox.information(self, "Готово", "Прогресс успешно импортирован!")
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))

    def _export_anki(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить Anki CSV", "GeoMaster_Anki_AllCountries.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            data = self.api.export_anki_csv()
            with open(path, "wb") as f:
                f.write(data)
            QMessageBox.information(self, "Готово", f"Файл для Anki сохранён:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))

    def _reset_progress(self) -> None:
        ans = QMessageBox.question(
            self,
            "Подтверждение",
            "Точно сбросить весь прогресс по всем 195 странам?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            try:
                self.api.reset_progress(uid=self.cloud.uid or "")
                self.on_changed()
                QMessageBox.information(self, "Сброшено", "Прогресс очищен.")
            except Exception as ex:
                QMessageBox.critical(self, "Ошибка", str(ex))

    def _cloud_sign_in(self) -> None:
        try:
            self.cloud.sign_in(self.inp_email.text().strip(), self.inp_pass.text())
            self._cloud_sync_now()
            self._refresh_cloud_status()
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка входа", str(ex))

    def _cloud_sign_up(self) -> None:
        try:
            self.cloud.sign_up(self.inp_email.text().strip(), self.inp_pass.text())
            self._cloud_sync_now()
            self._refresh_cloud_status()
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка регистрации", str(ex))

    def _cloud_sync_now(self) -> None:
        if not self.cloud.is_logged_in:
            QMessageBox.warning(self, "Облако", "Сначала войдите в аккаунт.")
            return
        try:
            remote = self.cloud.pull_remote_state()
            merged = self.api.sync_merge(remote, uid=self.cloud.uid or "")
            raw = self.api.export_geomaster()
            self.cloud.push_state(json.loads(raw.decode("utf-8")))
            self.on_changed()
            QMessageBox.information(self, "Синхронизация", "Данные успешно синхронизированы с облаком!")
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка синхронизации", str(ex))

    def _cloud_sign_out(self) -> None:
        self.cloud.sign_out()
        self._refresh_cloud_status()


class UpdatesDialog(QDialog):
    def __init__(self, on_exit_code: Callable[[int], None], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.on_exit_code = on_exit_code
        self.setWindowTitle("Обновления и сборка C++")
        self.resize(520, 380)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(10)

        self.txt_report = QTextEdit()
        self.txt_report.setReadOnly(True)
        lay.addWidget(self.txt_report)

        row = QHBoxLayout()
        btn_check = QPushButton("Проверить сейчас")
        btn_check.clicked.connect(self.refresh_info)
        row.addWidget(btn_check)
        self._download_url = "https://github.com/kspodr-source/geomaster-cpp/releases/latest"
        if getattr(sys, "frozen", False):
            btn_dl = QPushButton("Скачать обновление")
            btn_dl.setObjectName("PrimaryBtn")
            btn_dl.clicked.connect(self._open_download)
            btn_rel = QPushButton("Открыть GitHub Releases")
            btn_rel.clicked.connect(lambda: self._open_url("https://github.com/kspodr-source/geomaster-cpp/releases/latest"))
            row.addWidget(btn_rel)
            row.addWidget(btn_dl)
        else:
            btn_update = QPushButton("Обновить и перезапустить")
            btn_update.setObjectName("PrimaryBtn")
            btn_update.clicked.connect(lambda: self._trigger(EXIT_UPDATE_AND_RESTART))
            btn_rebuild = QPushButton("Пересобрать C++")
            btn_rebuild.clicked.connect(lambda: self._trigger(EXIT_REBUILD_AND_RESTART))
            row.addWidget(btn_rebuild)
            row.addWidget(btn_update)
        lay.addLayout(row)

        self.refresh_info()

    def _open_url(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            webbrowser.open(url)

    def _open_download(self) -> None:
        self._open_url(self._download_url)

    def refresh_info(self) -> None:
        if getattr(sys, "frozen", False):
            ver_path = os.path.join(ROOT_DIR, "data", "app_version.txt")
            cur_ver = "2.1.0"
            if os.path.isfile(ver_path):
                try:
                    cur_ver = open(ver_path, "r", encoding="utf-8").read().strip().lstrip("vV") or cur_ver
                except Exception:
                    pass
            lines = [f"Установлена автономная сборка GeoMaster v{cur_ver}."]
            try:
                req = urllib.request.Request(
                    "https://api.github.com/repos/kspodr-source/geomaster-cpp/releases/latest",
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "GeoMaster"},
                )
                with urllib.request.urlopen(req, timeout=8) as r:
                    rel = json.loads(r.read().decode("utf-8"))
                tag = str(rel.get("tag_name") or "").strip()
                self._download_url = str(rel.get("html_url") or self._download_url)
                assets = rel.get("assets") or []
                is_win = platform.system() == "Windows"
                for a in assets:
                    name = str(a.get("name") or "")
                    if is_win and (name.lower().endswith(".zip") or name.lower().endswith(".exe")):
                        self._download_url = a.get("browser_download_url") or self._download_url
                        break
                    if (not is_win) and name.lower().endswith(".dmg"):
                        self._download_url = a.get("browser_download_url") or self._download_url
                        break
                lines.append(f"Последний релиз на GitHub: {tag or '—'}")
                lines.append("Нажмите «Скачать обновление» для загрузки в браузере.")
            except Exception:
                lines.append("Проверьте наличие обновлений на GitHub Releases:")
                lines.append("https://github.com/kspodr-source/geomaster-cpp/releases/latest")
            self.txt_report.setPlainText("\n".join(lines))
            return
        lines = []
        if check_for_updates:
            info = check_for_updates(ROOT_DIR, fetch=True)
            lines.append(f"Git: {info.get('message', '—')}")
            if info.get("commits"):
                lines.append("\nНовые коммиты:")
                for c in info["commits"]:
                    lines.append(f"  • {c}")
        if get_backend_status:
            bs = get_backend_status(ROOT_DIR)
            lines.append(f"\nC++ бэкенд: {bs.get('reason', '—')}")
            lines.append(f"Компилятор: {bs.get('compiler', '—')} | Хэш: {bs.get('sourceHash', '—')}")
        self.txt_report.setPlainText("\n".join(lines))

    def _trigger(self, code: int) -> None:
        self.accept()
        self.on_exit_code(code)
