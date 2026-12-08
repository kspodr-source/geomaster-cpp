#!/usr/bin/env python3
"""
GeoMaster Desktop Frontend (PySide6 / Qt 6).
Full feature-parity port of the GeoMaster HTML/Electron interface,
powered by the local C++17 SRS REST backend and Firebase Cloud Sync.
"""

from __future__ import annotations

import os
import ssl
import sys
import threading
import urllib.request
from typing import Any, Dict, List, Optional

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl._create_unverified_context()

from PySide6.QtCore import Qt, QRectF, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from api_client import FirebaseCloudClient, GeoMasterApiClient
from dialogs import StorageCloudDialog, UpdatesDialog
from map_widget import WorldMapWidget
from theme import THEME_ORDER, THEMES, build_qss

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLAG_CACHE_DIR = os.path.join(ROOT_DIR, "data", "flag_cache")
WORLD_TOPO_PATH = os.path.join(ROOT_DIR, "data", "world-110m.json")
os.makedirs(FLAG_CACHE_DIR, exist_ok=True)

REGIONS = [
    ("ALL", "Весь мир"),
    ("Европа", "Европа"),
    ("Азия", "Азия"),
    ("Африка", "Африка"),
    ("Северная Америка", "С. Америка"),
    ("Южная Америка", "Ю. Америка"),
    ("Океания", "Океания"),
]


class ProgressRingWidget(QWidget):
    """Smooth antialiased circular mastery progress ring (Nordic Cartographer style)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._percent = 0
        self._accent = "#38bdf8"
        self._track = "#1f2937"
        self._text = "#f9fafb"
        self.setFixedSize(136, 136)

    def set_progress(self, percent: int) -> None:
        self._percent = max(0, min(100, int(percent)))
        self.update()

    def set_colors(self, accent: str, track: str, text: str) -> None:
        self._accent = accent
        self._track = track
        self._text = text
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(12, 12, self.width() - 24, self.height() - 24)
        pen_bg = QPen(QColor(self._track), 10, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen_bg)
        p.drawArc(rect, 0, 360 * 16)

        pen_fg = QPen(QColor(self._accent), 10, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen_fg)
        span = int(-360 * 16 * (self._percent / 100.0))
        p.drawArc(rect, 90 * 16, span)

        p.setPen(QColor(self._text))
        f = QFont()
        f.setPointSize(22)
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, f"{self._percent}%")


class GeoMasterWindow(QMainWindow):
    flagReady = Signal(str, str)  # code, file_path

    def __init__(self, api_url: str) -> None:
        super().__init__()
        self.api = GeoMasterApiClient(api_url)
        self.cloud = FirebaseCloudClient()
        self.exit_code = 0

        self.theme_key = "nordic"
        self.current_tab = "capital"  # capital | flag | map | srs | atlas
        self.session_mode = "srs"  # srs | free
        self.input_mode = "choice"  # choice | typing
        self.region = "ALL"

        self.all_countries: List[Dict[str, Any]] = []
        self.current_question: Optional[Dict[str, Any]] = None
        self.answered = False
        self.map_question: Optional[Dict[str, Any]] = None
        self.map_answered = False
        self.map_used_hint = False

        self.setWindowTitle("ГеоМастер — 195 стран · SM-2")
        self.resize(1220, 820)
        self.setMinimumSize(960, 680)

        self.flagReady.connect(self._on_flag_downloaded)

        self._load_initial_data()
        self._build_ui()
        self._setup_shortcuts()
        self.apply_theme(self.theme_key)
        self._switch_tab("capital")
        self._refresh_stats_strip()

    def _load_initial_data(self) -> None:
        try:
            st = self.api.get_state()
            settings = st.get("settings", {})
            self.region = settings.get("region", "ALL")
            self.session_mode = settings.get("sessionMode", "srs")
            self.input_mode = settings.get("inputMode", "choice")
            self.all_countries = self.api.get_countries("ALL", "")
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка подключения", f"Не удалось связаться с C++ бэкендом:\n{ex}")

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QVBoxLayout(central)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        # ── 1. HEADER BAR ────────────────────────────────────────────────────
        header = QFrame()
        header.setObjectName("HeaderBar")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(18, 10, 18, 10)
        h_lay.setSpacing(14)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(0)
        lbl_logo = QLabel("ГЕОМАСТЕР")
        lbl_logo.setStyleSheet("font-size: 18px; font-weight: 800; letter-spacing: 1px; color: #7be82e;")
        lbl_sub = QLabel("195 стран · SM-2 · C++17")
        lbl_sub.setStyleSheet("font-size: 11px; color: #a5b4fc;")
        brand_box.addWidget(lbl_logo)
        brand_box.addWidget(lbl_sub)
        h_lay.addLayout(brand_box)

        h_lay.addStretch(1)

        nav_frame = QFrame()
        nav_frame.setObjectName("NavPillContainer")
        nav_lay = QHBoxLayout(nav_frame)
        nav_lay.setContentsMargins(4, 4, 4, 4)
        nav_lay.setSpacing(4)
        self.nav_buttons: Dict[str, QPushButton] = {}
        for key, label in [
            ("capital", "Столицы"),
            ("flag", "Флаги"),
            ("map", "Карта"),
            ("srs", "Прогресс"),
            ("atlas", "Справочник"),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("NavTab")
            btn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            btn.setMinimumWidth(btn.sizeHint().width() + 18)
            btn.clicked.connect(lambda checked=False, k=key: self._switch_tab(k))
            nav_lay.addWidget(btn)
            self.nav_buttons[key] = btn
        h_lay.addWidget(nav_frame)

        h_lay.addStretch(1)

        self.btn_save_pill = QPushButton("Память")
        self.btn_save_pill.setObjectName("SavePill")
        self.btn_save_pill.clicked.connect(lambda: self._open_storage_modal(0))
        h_lay.addWidget(self.btn_save_pill)

        self.btn_theme = QPushButton("Светлая")
        self.btn_theme.setToolTip("Светлая / тёмная тема")
        self.btn_theme.clicked.connect(self._toggle_theme)
        h_lay.addWidget(self.btn_theme)

        self.btn_updates = QPushButton("Обновления")
        self.btn_updates.setObjectName("UpdatePill")
        self.btn_updates.clicked.connect(self._open_updates_modal)
        h_lay.addWidget(self.btn_updates)

        btn_cloud = QPushButton("Кабинет")
        btn_cloud.clicked.connect(lambda: self._open_storage_modal(1))
        h_lay.addWidget(btn_cloud)

        main_lay.addWidget(header)

        # ── 2. FILTER & STATS STRIP ──────────────────────────────────────────
        fbar = QFrame()
        fbar.setObjectName("FilterBar")
        f_lay = QHBoxLayout(fbar)
        f_lay.setContentsMargins(18, 8, 18, 8)
        f_lay.setSpacing(8)

        self.region_buttons: Dict[str, QPushButton] = {}
        for rkey, rlabel in REGIONS:
            btn = QPushButton(rlabel)
            btn.setObjectName("FilterPill")
            btn.clicked.connect(lambda checked=False, rk=rkey: self._set_region(rk))
            f_lay.addWidget(btn)
            self.region_buttons[rkey] = btn

        f_lay.addStretch(1)

        sess_frame = QFrame()
        sess_frame.setObjectName("ToggleContainer")
        sess_lay = QHBoxLayout(sess_frame)
        sess_lay.setContentsMargins(3, 3, 3, 3)
        sess_lay.setSpacing(3)
        self.btn_sess_srs = QPushButton("SRS")
        self.btn_sess_srs.setObjectName("NavTab")
        self.btn_sess_srs.setMinimumWidth(54)
        self.btn_sess_srs.clicked.connect(lambda: self._set_session_mode("srs"))
        self.btn_sess_free = QPushButton("Свободный")
        self.btn_sess_free.setObjectName("NavTab")
        self.btn_sess_free.setMinimumWidth(96)
        self.btn_sess_free.clicked.connect(lambda: self._set_session_mode("free"))
        sess_lay.addWidget(self.btn_sess_srs)
        sess_lay.addWidget(self.btn_sess_free)
        f_lay.addWidget(sess_frame)

        self.lbl_stats_strip = QLabel("Освоено: 0 · На повторении: 0 · Серия: 0")
        self.lbl_stats_strip.setStyleSheet("font-size: 12px; font-weight: 600; color: #64748b;")
        f_lay.addWidget(self.lbl_stats_strip)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(120)
        self.progress_bar.setTextVisible(False)
        f_lay.addWidget(self.progress_bar)

        main_lay.addWidget(fbar)

        # ── 3. MAIN STACKED VIEWS ────────────────────────────────────────────
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_quiz_view())   # 0: capital / flag
        self.stack.addWidget(self._build_map_view())    # 1: map
        self.stack.addWidget(self._build_srs_view())    # 2: srs dashboard
        self.stack.addWidget(self._build_atlas_view())  # 3: atlas
        main_lay.addWidget(self.stack, 1)

        self._sync_filter_buttons()

    # ── QUIZ VIEW (CAPITALS & FLAGS) ─────────────────────────────────────────
    def _build_quiz_view(self) -> QWidget:
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(24, 22, 24, 22)
        outer.setSpacing(20)

        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        top_row = QHBoxLayout()
        self.lbl_quiz_title = QLabel("Столицы мира")
        self.lbl_quiz_title.setStyleSheet("font-size: 22px; font-weight: 800;")
        top_row.addWidget(self.lbl_quiz_title)
        top_row.addStretch()

        mode_frame = QFrame()
        mode_frame.setObjectName("ToggleContainer")
        m_lay = QHBoxLayout(mode_frame)
        m_lay.setContentsMargins(3, 3, 3, 3)
        m_lay.setSpacing(3)
        self.btn_mode_choice = QPushButton("4 варианта")
        self.btn_mode_choice.setObjectName("NavTab")
        self.btn_mode_choice.clicked.connect(lambda: self._set_input_mode("choice"))
        self.btn_mode_typing = QPushButton("Ввод текста")
        self.btn_mode_typing.setObjectName("NavTab")
        self.btn_mode_typing.clicked.connect(lambda: self._set_input_mode("typing"))
        m_lay.addWidget(self.btn_mode_choice)
        m_lay.addWidget(self.btn_mode_typing)
        top_row.addWidget(mode_frame)
        lay.addLayout(top_row)

        # Question card
        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(24, 22, 24, 22)
        c_lay.setSpacing(14)

        meta_row = QHBoxLayout()
        self.lbl_q_region = QLabel("Европа")
        self.lbl_q_region.setStyleSheet("font-size: 12px; font-weight: 700; color: #38bdf8;")
        self.lbl_q_srs_badge = QLabel("Новая карточка")
        self.lbl_q_srs_badge.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
        meta_row.addWidget(self.lbl_q_region)
        meta_row.addStretch()
        meta_row.addWidget(self.lbl_q_srs_badge)
        c_lay.addLayout(meta_row)

        self.lbl_flag_img = QLabel()
        self.lbl_flag_img.setAlignment(Qt.AlignCenter)
        self.lbl_flag_img.setMinimumHeight(120)
        c_lay.addWidget(self.lbl_flag_img)

        prompt_row = QHBoxLayout()
        prompt_row.setAlignment(Qt.AlignCenter)
        self.lbl_q_prompt = QLabel("—")
        self.lbl_q_prompt.setStyleSheet("font-size: 28px; font-weight: 800;")
        self.lbl_q_prompt.setAlignment(Qt.AlignCenter)
        prompt_row.addWidget(self.lbl_q_prompt)
        c_lay.addLayout(prompt_row)

        # 4 choices grid
        self.choices_widget = QWidget()
        grid = QGridLayout(self.choices_widget)
        grid.setSpacing(10)
        self.choice_buttons: List[QPushButton] = []
        for i in range(4):
            btn = QPushButton(f"{i+1}. —")
            btn.setObjectName("ChoiceBtn")
            btn.clicked.connect(lambda checked=False, idx=i: self._submit_choice(idx))
            grid.addWidget(btn, i // 2, i % 2)
            self.choice_buttons.append(btn)
        c_lay.addWidget(self.choices_widget)

        # Typing input row
        self.typing_widget = QWidget()
        t_lay = QHBoxLayout(self.typing_widget)
        t_lay.setContentsMargins(0, 0, 0, 0)
        self.inp_typing = QLineEdit()
        self.inp_typing.setPlaceholderText("Введите ответ и нажмите Enter...")
        self.inp_typing.returnPressed.connect(self._submit_typing)
        self.btn_typing_check = QPushButton("Проверить")
        self.btn_typing_check.setObjectName("PrimaryBtn")
        self.btn_typing_check.clicked.connect(self._submit_typing)
        t_lay.addWidget(self.inp_typing, 1)
        t_lay.addWidget(self.btn_typing_check)
        c_lay.addWidget(self.typing_widget)

        # Feedback + SM-2 panel
        self.quiz_feedback_box = QFrame()
        self.quiz_feedback_box.setObjectName("Card")
        fb_lay = QVBoxLayout(self.quiz_feedback_box)
        fb_lay.setContentsMargins(16, 14, 16, 14)
        fb_lay.setSpacing(10)

        fb_top = QHBoxLayout()
        fb_text_col = QVBoxLayout()
        self.lbl_fb_title = QLabel("")
        self.lbl_fb_title.setStyleSheet("font-size: 16px; font-weight: 800;")
        self.lbl_fb_detail = QLabel("")
        self.lbl_fb_detail.setStyleSheet("font-size: 13px; color: #94a3b8;")
        fb_text_col.addWidget(self.lbl_fb_title)
        fb_text_col.addWidget(self.lbl_fb_detail)
        fb_top.addLayout(fb_text_col, 1)

        self.btn_quiz_next = QPushButton("Дальше →")
        self.btn_quiz_next.setObjectName("PrimaryBtn")
        self.btn_quiz_next.clicked.connect(self._load_next_quiz_question)
        fb_top.addWidget(self.btn_quiz_next)
        fb_lay.addLayout(fb_top)

        self.quiz_srs_row = QWidget()
        srs_lay = QHBoxLayout(self.quiz_srs_row)
        srs_lay.setContentsMargins(0, 4, 0, 0)
        srs_lay.setSpacing(8)
        self.quiz_srs_btns: List[QPushButton] = []
        for q_idx, (q_val, label) in enumerate([(1, "1 · Снова"), (2, "2 · Трудно"), (3, "3 · Хорошо"), (4, "4 · Легко")]):
            b = QPushButton(label)
            b.setObjectName(f"SrsBtn{q_idx+1}")
            b.clicked.connect(lambda checked=False, qv=q_val: self._rate_quiz(qv))
            srs_lay.addWidget(b)
            self.quiz_srs_btns.append(b)
        fb_lay.addWidget(self.quiz_srs_row)

        self.quiz_feedback_box.hide()
        c_lay.addWidget(self.quiz_feedback_box)

        lay.addWidget(card)
        lay.addStretch(1)
        outer.addWidget(container, 3)

        # Right sidebar (Nordic Cartographer telemetry: Progress Ring + stats)
        side = QFrame()
        side.setObjectName("Card")
        side.setFixedWidth(250)
        s_lay = QVBoxLayout(side)
        s_lay.setContentsMargins(18, 20, 18, 20)
        s_lay.setSpacing(14)
        s_lay.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        lbl_side_title = QLabel("Прогресс освоения")
        lbl_side_title.setStyleSheet("font-size: 14px; font-weight: 700;")
        lbl_side_title.setAlignment(Qt.AlignCenter)
        s_lay.addWidget(lbl_side_title)

        self.progress_ring = ProgressRingWidget()
        s_lay.addWidget(self.progress_ring, 0, Qt.AlignCenter)

        self.lbl_side_mastered = QLabel("Освоено: 0 / 585")
        self.lbl_side_mastered.setStyleSheet("font-size: 13px; font-weight: 600;")
        self.lbl_side_mastered.setAlignment(Qt.AlignCenter)
        self.lbl_side_due = QLabel("На повторении: 0")
        self.lbl_side_due.setStyleSheet("font-size: 12px; color: #9ca3af;")
        self.lbl_side_due.setAlignment(Qt.AlignCenter)
        self.lbl_side_streak = QLabel("Текущая серия: 0")
        self.lbl_side_streak.setStyleSheet("font-size: 12px; color: #9ca3af;")
        self.lbl_side_streak.setAlignment(Qt.AlignCenter)

        s_lay.addWidget(self.lbl_side_mastered)
        s_lay.addWidget(self.lbl_side_due)
        s_lay.addWidget(self.lbl_side_streak)
        s_lay.addStretch(1)

        outer.addWidget(side, 0, Qt.AlignTop)
        return page

    # ── MAP VIEW ─────────────────────────────────────────────────────────────
    def _build_map_view(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        top_card = QFrame()
        top_card.setObjectName("Card")
        t_lay = QHBoxLayout(top_card)
        t_lay.setContentsMargins(16, 12, 16, 12)
        t_lay.setSpacing(10)

        lbl_find = QLabel("Найдите на карте:")
        lbl_find.setStyleSheet("font-size: 14px; color: #94a3b8; font-weight: 600;")
        self.lbl_map_target = QLabel("—")
        self.lbl_map_target.setStyleSheet("font-size: 22px; font-weight: 800; color: #38bdf8;")

        t_lay.addWidget(lbl_find)
        t_lay.addWidget(self.lbl_map_target)
        t_lay.addStretch()

        self.btn_map_hint = QPushButton("Подсказка")
        self.btn_map_hint.setObjectName("HintBtn")
        self.btn_map_hint.clicked.connect(self._map_hint)
        self.btn_map_skip = QPushButton("Показать ответ")
        self.btn_map_skip.clicked.connect(self._map_reveal)
        self.btn_map_next = QPushButton("Дальше")
        self.btn_map_next.setObjectName("PrimaryBtn")
        self.btn_map_next.clicked.connect(self._load_next_map_question)
        self.btn_map_next.hide()

        t_lay.addWidget(self.btn_map_hint)
        t_lay.addWidget(self.btn_map_skip)
        t_lay.addWidget(self.btn_map_next)
        lay.addWidget(top_card)

        # Map feedback bar (Auto-SRS on Map: no 4 manual rating buttons)
        self.map_fb_box = QFrame()
        self.map_fb_box.setObjectName("Card")
        mfb_lay = QHBoxLayout(self.map_fb_box)
        mfb_lay.setContentsMargins(14, 10, 14, 10)
        mfb_lay.setSpacing(8)
        self.lbl_map_fb = QLabel("")
        self.lbl_map_fb.setStyleSheet("font-size: 14px; font-weight: 700;")
        mfb_lay.addWidget(self.lbl_map_fb, 1)
        self.map_fb_box.hide()
        lay.addWidget(self.map_fb_box)

        # Interactive World Map
        self.map_widget = WorldMapWidget(WORLD_TOPO_PATH, self.all_countries)
        self.map_widget.countryClicked.connect(self._on_map_country_clicked)
        lay.addWidget(self.map_widget, 1)
        return page

    # ── SRS PROGRESS DASHBOARD ───────────────────────────────────────────────
    def _build_srs_view(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        title = QLabel("Прогресс и интервальное повторение (SM-2)")
        title.setStyleSheet("font-size: 22px; font-weight: 800;")
        hdr.addWidget(title)
        hdr.addStretch()
        btn_anki = QPushButton("Экспорт в Anki (CSV)")
        btn_anki.setObjectName("PrimaryBtn")
        btn_anki.clicked.connect(lambda: self._open_storage_modal(2))
        hdr.addWidget(btn_anki)
        lay.addLayout(hdr)

        # 4 KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_labels: Dict[str, QLabel] = {}
        for key, label, color in [
            ("new", "Новые карточки", "#38bdf8"),
            ("learning", "Изучаются", "#fbbf24"),
            ("due", "На повторении", "#34d399"),
            ("mastered", "Освоены", "#a78bfa"),
        ]:
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            lbl_t = QLabel(label)
            lbl_t.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
            lbl_v = QLabel("0")
            lbl_v.setStyleSheet(f"font-size: 30px; font-weight: 800; color: {color};")
            cl.addWidget(lbl_t)
            cl.addWidget(lbl_v)
            kpi_row.addWidget(card)
            self.kpi_labels[key] = lbl_v
        lay.addLayout(kpi_row)

        # Region breakdown card
        reg_card = QFrame()
        reg_card.setObjectName("Card")
        self.reg_breakdown_lay = QVBoxLayout(reg_card)
        self.reg_breakdown_lay.setContentsMargins(18, 16, 18, 16)
        self.reg_breakdown_lay.setSpacing(10)
        reg_hdr = QLabel("Прогресс по регионам")
        reg_hdr.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.reg_breakdown_lay.addWidget(reg_hdr)
        self.region_bars: Dict[str, tuple] = {}
        for rkey, rlabel in REGIONS[1:]:
            row = QHBoxLayout()
            l1 = QLabel(rlabel)
            l1.setFixedWidth(120)
            pb = QProgressBar()
            pb.setTextVisible(False)
            l2 = QLabel("0%")
            l2.setFixedWidth(60)
            l2.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(l1)
            row.addWidget(pb, 1)
            row.addWidget(l2)
            self.reg_breakdown_lay.addLayout(row)
            self.region_bars[rkey] = (pb, l2)
        lay.addWidget(reg_card)

        lay.addStretch()
        scroll.setWidget(inner)
        return scroll

    # ── ATLAS / REFERENCE VIEW ───────────────────────────────────────────────
    def _build_atlas_view(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        lbl = QLabel("Справочник стран мира (195)")
        lbl.setStyleSheet("font-size: 20px; font-weight: 800;")
        top.addWidget(lbl)
        top.addStretch()
        self.inp_atlas_search = QLineEdit()
        self.inp_atlas_search.setPlaceholderText("Поиск по стране или столице...")
        self.inp_atlas_search.setFixedWidth(280)
        self.inp_atlas_search.textChanged.connect(self._refresh_atlas)
        top.addWidget(self.inp_atlas_search)
        lay.addLayout(top)

        self.atlas_table = QTableWidget(0, 4)
        self.atlas_table.setHorizontalHeaderLabels(["Страна", "Столица", "Регион", "Код"])
        self.atlas_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.atlas_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.atlas_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.atlas_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.atlas_table.setAlternatingRowColors(True)
        self.atlas_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.atlas_table.verticalHeader().setVisible(False)
        lay.addWidget(self.atlas_table, 1)
        return page

    # ── NAVIGATION & SETTINGS ────────────────────────────────────────────────
    def _setup_shortcuts(self) -> None:
        for i in range(4):
            sc = QShortcut(QKeySequence(str(i + 1)), self)
            sc.activated.connect(lambda idx=i: self._on_number_key(idx))
        sc_space = QShortcut(QKeySequence(Qt.Key_Space), self)
        sc_space.activated.connect(self._on_space_key)

    def _on_number_key(self, idx: int) -> None:
        if self.current_tab in ("capital", "flag"):
            if not self.answered and self.input_mode == "choice":
                self._submit_choice(idx)
            elif self.answered and self.session_mode == "srs":
                self._rate_quiz(idx + 1)
        elif self.current_tab == "map" and self.map_answered and self.session_mode == "srs":
            self._rate_map(idx + 1)

    def _on_space_key(self) -> None:
        if self.current_tab in ("capital", "flag") and self.answered:
            self._load_next_quiz_question()
        elif self.current_tab == "map" and self.map_answered:
            self._load_next_map_question()

    def _switch_tab(self, tab: str) -> None:
        self.current_tab = tab
        for k, btn in self.nav_buttons.items():
            btn.setProperty("active", "true" if k == tab else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if tab in ("capital", "flag"):
            self.stack.setCurrentIndex(0)
            self.lbl_quiz_title.setText("Столицы мира" if tab == "capital" else "Флаги мира")
            self._load_next_quiz_question()
        elif tab == "map":
            self.stack.setCurrentIndex(1)
            self._load_next_map_question()
        elif tab == "srs":
            self.stack.setCurrentIndex(2)
            self._refresh_srs_dashboard()
        elif tab == "atlas":
            self.stack.setCurrentIndex(3)
            self._refresh_atlas()

    def _sync_filter_buttons(self) -> None:
        for rk, btn in self.region_buttons.items():
            btn.setProperty("active", "true" if rk == self.region else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        for btn, active in [
            (self.btn_sess_srs, self.session_mode == "srs"),
            (self.btn_sess_free, self.session_mode == "free"),
            (self.btn_mode_choice, self.input_mode == "choice"),
            (self.btn_mode_typing, self.input_mode == "typing"),
        ]:
            btn.setProperty("active", "true" if active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.choices_widget.setVisible(self.input_mode == "choice")
        self.typing_widget.setVisible(self.input_mode == "typing")

    def _set_region(self, region: str) -> None:
        self.region = region
        try:
            self.api.update_settings(region=region)
        except Exception:
            pass
        self._sync_filter_buttons()
        self._refresh_stats_strip()
        if self.current_tab in ("capital", "flag"):
            self._load_next_quiz_question()
        elif self.current_tab == "map":
            self._load_next_map_question()
        elif self.current_tab == "atlas":
            self._refresh_atlas()

    def _set_session_mode(self, mode: str) -> None:
        self.session_mode = mode
        try:
            self.api.update_settings(sessionMode=mode)
        except Exception:
            pass
        self._sync_filter_buttons()
        if self.current_tab in ("capital", "flag"):
            self._load_next_quiz_question()
        elif self.current_tab == "map":
            self._load_next_map_question()

    def _set_input_mode(self, mode: str) -> None:
        self.input_mode = mode
        try:
            self.api.update_settings(inputMode=mode)
        except Exception:
            pass
        self._sync_filter_buttons()

    def _toggle_theme(self) -> None:
        idx = THEME_ORDER.index(self.theme_key) if self.theme_key in THEME_ORDER else 0
        self.theme_key = THEME_ORDER[(idx + 1) % len(THEME_ORDER)]
        self.apply_theme(self.theme_key)

    def apply_theme(self, theme_key: str) -> None:
        self.setStyleSheet(build_qss(theme_key))
        p = THEMES.get(theme_key, THEMES["nordic"])
        self.btn_theme.setText(f"Тема: {p['label']}")
        if hasattr(self, "map_widget"):
            self.map_widget.apply_theme(theme_key)
        if hasattr(self, "progress_ring"):
            self.progress_ring.set_colors(p["primary"], p["surface_alt"], p["text"])

    # ── QUIZ LOGIC ───────────────────────────────────────────────────────────
    def _load_next_quiz_question(self) -> None:
        self.answered = False
        self.quiz_feedback_box.hide()
        self.inp_typing.clear()
        self.inp_typing.setEnabled(True)
        self.btn_typing_check.setEnabled(True)

        try:
            q = self.api.get_question(self.current_tab)
        except Exception as ex:
            QMessageBox.warning(self, "Ошибка", str(ex))
            return

        self.current_question = q
        country = q.get("country", {})
        code = country.get("code", "")
        self.lbl_q_region.setText(country.get("region", ""))
        card_info = q.get("card", {})
        reps = int(card_info.get("reps", 0))
        self.lbl_q_srs_badge.setText("Новая карточка" if reps == 0 else f"Повторений: {reps}")

        if self.current_tab == "capital":
            self.lbl_q_prompt.setText(country.get("name", "—"))
            self._set_flag_image(code)
        else:
            self.lbl_q_prompt.setText("Чей это флаг?")
            self._set_flag_image(code)

        options = q.get("choices", q.get("options", []))
        for i, btn in enumerate(self.choice_buttons):
            btn.setProperty("state", "")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.setEnabled(True)
            if i < len(options):
                opt = options[i]
                text = opt.get("label") or (opt.get("capital", "") if self.current_tab == "capital" else opt.get("name", ""))
                btn.setText(f"{i+1}.  {text}")
                btn.show()
            else:
                btn.hide()

        self._sync_filter_buttons()
        if self.input_mode == "typing":
            self.inp_typing.setFocus()

    def _set_flag_image(self, code: str) -> None:
        if not code:
            self.lbl_flag_img.clear()
            return
        local_path = os.path.join(FLAG_CACHE_DIR, f"{code.lower()}.png")
        if os.path.isfile(local_path):
            pix = QPixmap(local_path)
            if not pix.isNull():
                self.lbl_flag_img.setPixmap(pix.scaledToHeight(115, Qt.SmoothTransformation))
                return
        self.lbl_flag_img.setText(f"[{code.upper()}]")

        def _fetch() -> None:
            try:
                url = f"https://flagcdn.com/w320/{code.lower()}.png"
                req = urllib.request.Request(url, headers={"User-Agent": "GeoMaster/1.0"})
                with urllib.request.urlopen(req, timeout=8, context=SSL_CTX) as resp:
                    data = resp.read()
                with open(local_path, "wb") as f:
                    f.write(data)
                self.flagReady.emit(code, local_path)
            except Exception:
                pass

        threading.Thread(target=_fetch, daemon=True).start()

    def _on_flag_downloaded(self, code: str, path: str) -> None:
        if self.current_question and self.current_question.get("country", {}).get("code") == code:
            pix = QPixmap(path)
            if not pix.isNull():
                self.lbl_flag_img.setPixmap(pix.scaledToHeight(115, Qt.SmoothTransformation))

    def _submit_choice(self, idx: int) -> None:
        if self.answered or not self.current_question:
            return
        options = self.current_question.get("choices", self.current_question.get("options", []))
        if idx >= len(options):
            return
        clicked_code = options[idx].get("code", "")
        target_code = self.current_question.get("country", {}).get("code", "")
        self._process_quiz_answer(clicked_code=clicked_code, clicked_idx=idx, target_code=target_code)

    def _submit_typing(self) -> None:
        if self.answered or not self.current_question:
            return
        txt = self.inp_typing.text().strip()
        if not txt:
            return
        target_code = self.current_question.get("country", {}).get("code", "")
        self._process_quiz_answer(typed_text=txt, target_code=target_code)

    def _process_quiz_answer(
        self,
        target_code: str,
        clicked_code: str = "",
        typed_text: str = "",
        clicked_idx: int = -1,
    ) -> None:
        self.answered = True
        try:
            res = self.api.submit_answer(
                deck=self.current_tab,
                country_code=target_code,
                clicked_code=clicked_code,
                typed_text=typed_text,
            )
        except Exception as ex:
            QMessageBox.warning(self, "Ошибка", str(ex))
            return

        correct = bool(res.get("correct", False))
        country = self.current_question.get("country", {})
        options = self.current_question.get("choices", self.current_question.get("options", []))

        for i, btn in enumerate(self.choice_buttons):
            btn.setEnabled(False)
            if i < len(options):
                oc = options[i].get("code", "")
                if oc == target_code:
                    btn.setProperty("state", "correct")
                elif i == clicked_idx and not correct:
                    btn.setProperty("state", "wrong")
                btn.style().unpolish(btn)
                btn.style().polish(btn)

        self.inp_typing.setEnabled(False)
        self.btn_typing_check.setEnabled(False)

        self.lbl_fb_title.setText("Верно" if correct else "Ошибка")
        self.lbl_fb_detail.setText(f"{country.get('name', '')} — столица {country.get('capital', '')} ({country.get('region', '')})")
        self.quiz_srs_row.setVisible(self.session_mode == "srs")
        self.quiz_feedback_box.show()
        self._refresh_stats_strip()

    def _rate_quiz(self, quality: int) -> None:
        if not self.current_question:
            return
        code = self.current_question.get("country", {}).get("code", "")
        try:
            self.api.rate_card(self.current_tab, code, quality)
        except Exception:
            pass
        self._refresh_stats_strip()
        self._load_next_quiz_question()

    # ── MAP LOGIC ────────────────────────────────────────────────────────────
    def _load_next_map_question(self) -> None:
        self.map_answered = False
        self.map_used_hint = False
        self.map_fb_box.hide()
        self.btn_map_next.hide()
        self.btn_map_hint.setEnabled(True)
        self.btn_map_skip.setEnabled(True)
        self.map_widget.clear_states()

        try:
            q = self.api.get_question("map")
        except Exception as ex:
            QMessageBox.warning(self, "Ошибка", str(ex))
            return
        self.map_question = q
        c = q.get("country", {})
        self.lbl_map_target.setText(c.get("name", "—"))

    def _map_hint(self) -> None:
        if not self.map_question or self.map_answered:
            return
        self.map_used_hint = True
        code = self.map_question.get("country", {}).get("code", "")
        self.map_widget.set_country_state(code, "hint")
        self.map_widget.fly_to_country(code)

    def _map_reveal(self) -> None:
        if not self.map_question or self.map_answered:
            return
        self._finish_map_answer(give_up=True)

    def _on_map_country_clicked(self, clicked_code: str) -> None:
        if not self.map_question or self.map_answered:
            return
        self._finish_map_answer(clicked_code=clicked_code)

    def _finish_map_answer(self, clicked_code: str = "", give_up: bool = False) -> None:
        self.map_answered = True
        target_code = self.map_question.get("country", {}).get("code", "")
        c = self.map_question.get("country", {})
        try:
            res = self.api.submit_answer(
                deck="map",
                country_code=target_code,
                clicked_code=clicked_code,
                give_up=give_up,
                used_hint=self.map_used_hint,
            )
        except Exception:
            res = {"correct": clicked_code == target_code and not give_up}

        correct = bool(res.get("correct", False))
        self.map_widget.set_country_state(target_code, "correct")
        if not correct and clicked_code and clicked_code != target_code:
            self.map_widget.set_country_state(clicked_code, "wrong")
        if give_up:
            self.map_widget.fly_to_country(target_code)

        self.btn_map_hint.setEnabled(False)
        self.btn_map_skip.setEnabled(False)
        self.btn_map_next.show()
        self.lbl_map_fb.setText(
            f"Верно: {c.get('name', '')} — столица {c.get('capital', '')}"
            if correct
            else f"Ответ: {c.get('name', '')} (столица: {c.get('capital', '')}, {c.get('region', '')})"
        )
        self.map_fb_box.show()
        self._refresh_stats_strip()

    def _rate_map(self, quality: int) -> None:
        if not self.map_question:
            return
        code = self.map_question.get("country", {}).get("code", "")
        try:
            self.api.rate_card("map", code, quality)
        except Exception:
            pass
        self._refresh_stats_strip()
        self._load_next_map_question()

    # ── STATS & ATLAS ────────────────────────────────────────────────────────
    def _refresh_stats_strip(self) -> None:
        try:
            st = self.api.get_stats()
            mastered = int(st.get("mastered", 0))
            due = int(st.get("due", 0))
            streak = int(st.get("streak", 0))
            total = max(1, int(st.get("totalCards", 585)))
            pct = int(round(mastered * 100 / total))
            self.lbl_stats_strip.setText(f"Освоено: {mastered} · Повтор: {due} · Серия: {streak}")
            self.progress_bar.setValue(pct)
            if hasattr(self, "progress_ring"):
                self.progress_ring.set_progress(pct)
                self.lbl_side_mastered.setText(f"Освоено: {mastered} / {total}")
                self.lbl_side_due.setText(f"На повторении: {due}")
                self.lbl_side_streak.setText(f"Текущая серия: {streak}")
        except Exception:
            pass

    def _refresh_srs_dashboard(self) -> None:
        try:
            st = self.api.get_stats()
            self.kpi_labels["new"].setText(str(st.get("newCards", 0)))
            self.kpi_labels["learning"].setText(str(st.get("learning", 0)))
            self.kpi_labels["due"].setText(str(st.get("due", 0)))
            self.kpi_labels["mastered"].setText(str(st.get("mastered", 0)))

            reg_stats = st.get("regions", {})
            for rkey, (pb, lbl) in self.region_bars.items():
                info = reg_stats.get(rkey, {})
                total = max(1, int(info.get("total", 1)))
                mastered = int(info.get("mastered", 0))
                pct = int(round(mastered * 100 / total))
                pb.setValue(pct)
                lbl.setText(f"{pct}%")
        except Exception:
            pass

    def _refresh_atlas(self) -> None:
        q = self.inp_atlas_search.text().strip()
        try:
            rows = self.api.get_countries(self.region, q)
        except Exception:
            rows = []
        self.atlas_table.setRowCount(len(rows))
        for i, c in enumerate(rows):
            self.atlas_table.setItem(i, 0, QTableWidgetItem(c.get("name", "")))
            self.atlas_table.setItem(i, 1, QTableWidgetItem(c.get("capital", "")))
            self.atlas_table.setItem(i, 2, QTableWidgetItem(c.get("region", "")))
            self.atlas_table.setItem(i, 3, QTableWidgetItem(c.get("code", "").upper()))

    # ── MODALS ───────────────────────────────────────────────────────────────
    def _open_storage_modal(self, tab_idx: int) -> None:
        dlg = StorageCloudDialog(self.api, self.cloud, self._on_data_mutated, initial_tab=tab_idx, parent=self)
        dlg.exec()

    def _open_updates_modal(self) -> None:
        dlg = UpdatesDialog(self._request_exit, parent=self)
        dlg.exec()

    def _on_data_mutated(self) -> None:
        self._refresh_stats_strip()
        if self.current_tab == "srs":
            self._refresh_srs_dashboard()
        elif self.current_tab == "atlas":
            self._refresh_atlas()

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
