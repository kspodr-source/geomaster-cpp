"""
GeoMaster — Python (Tkinter) Front-end in GeoPulse Arena style.
Connects to the C++17 REST backend (http://127.0.0.1:8080) and optional Firebase Cloud Sync.
"""

from __future__ import annotations

import json
import math
import os
import platform
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageTk  # Optional: smooth PNG flag resizing
    HAS_PIL = True
except Exception:
    HAS_PIL = False

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from api_client import FirebaseCloudClient, GeoMasterApiClient
import updater


# GeoPulse Arena Palette
C = {
    "bg": "#0d0924",
    "bg_deep": "#100a2b",
    "topbar": "#120c2e",
    "panel": "#1b1342",
    "elev": "#251c54",
    "elev_hover": "#31266c",
    "input": "#110c2b",
    "border": "#443680",
    "text": "#f5f7ff",
    "muted": "#a5b0d6",
    "primary": "#7be82e",
    "primary_dark": "#4ea813",
    "primary_text": "#0a1b02",
    "gold": "#fbbf24",
    "gold_bg": "#36281c",
    "cyan": "#38bdf8",
    "cyan_bg": "#152b4a",
    "ok": "#7be82e",
    "ok_bg": "#17331d",
    "warn": "#fbbf24",
    "warn_bg": "#382a1a",
    "bad": "#fb7185",
    "bad_bg": "#3d1629",
    "map_land": "#291c5d",
    "map_land_border": "#4a388f",
    "map_dot": "#6d59bf",
    "map_dot_small": "#38bdf8",
}

REGIONS = [
    ("ALL", "Весь мир (195)"),
    ("Европа", "Европа"),
    ("Азия", "Азия"),
    ("Африка", "Африка"),
    ("Северная Америка", "Северная Америка"),
    ("Южная Америка", "Южная Америка"),
    ("Океания", "Океания"),
]
SESSION_MODES = [
    ("srs", "Anki (SRS — интервалы)"),
    ("free", "Свободная тренировка"),
    ("mistakes", "Только ошибки"),
]
INPUT_MODES = [
    ("choice", "4 варианта"),
    ("type", "Ввод с клавиатуры"),
]

# Simplified continent outlines (lon, lat) for crisp offline vector map backdrop
CONTINENT_POLYGONS: List[List[Tuple[float, float]]] = [
    # North America
    [(-168, 66), (-140, 70), (-95, 72), (-65, 62), (-55, 50), (-67, 45), (-76, 35), (-81, 25),
     (-88, 21), (-83, 10), (-78, 8), (-85, 11), (-93, 15), (-105, 20), (-115, 32), (-124, 42), (-135, 58), (-165, 60)],
    # Greenland
    [(-52, 60), (-42, 60), (-22, 70), (-20, 81), (-48, 82), (-62, 75)],
    # South America
    [(-78, 9), (-62, 10), (-50, 0), (-35, -6), (-38, -16), (-48, -26), (-58, -38), (-68, -54),
     (-74, -52), (-72, -35), (-71, -18), (-81, -5), (-79, 2)],
    # Europe
    [(-9, 37), (-9, 43), (-1, 44), (-5, 48), (2, 51), (8, 54), (10, 57), (5, 61), (15, 69), (30, 70),
     (45, 67), (58, 68), (58, 52), (44, 45), (38, 45), (30, 46), (28, 41), (22, 37), (16, 40), (12, 44), (5, 43), (-5, 36)],
    # UK + Ireland
    [(-6, 50), (1, 51), (0, 54), (-3, 58), (-6, 57)],
    # Iceland
    [(-24, 64), (-14, 64), (-14, 66), (-24, 66)],
    # Africa
    [(-17, 15), (-13, 28), (-6, 36), (10, 37), (25, 32), (33, 31), (42, 12), (51, 11), (41, -2),
     (39, -15), (33, -26), (20, -35), (15, -26), (12, -6), (9, 4), (-8, 5), (-16, 11)],
    # Madagascar
    [(44, -25), (47, -25), (50, -13), (46, -15)],
    # Asia
    [(27, 41), (42, 42), (55, 48), (60, 68), (105, 74), (140, 72), (175, 66), (162, 56), (140, 52),
     (132, 42), (122, 38), (121, 24), (108, 16), (104, 2), (98, 16), (90, 22), (78, 8), (68, 24),
     (56, 26), (50, 14), (43, 13), (35, 30), (35, 37)],
    # Japan
    [(130, 32), (136, 34), (141, 38), (145, 44), (140, 42), (135, 36)],
    # Indonesia / Maritime SE Asia
    [(96, 5), (105, -6), (118, -8), (130, -4), (126, 2), (114, 4), (102, 2)],
    # Australia
    [(114, -22), (129, -13), (142, -11), (153, -26), (148, -38), (136, -35), (115, -34)],
    # New Zealand
    [(167, -46), (173, -41), (178, -37), (174, -35), (171, -43)],
]


def speak_ru_async(text: str) -> None:
    """Non-blocking Russian TTS using OS native speech engine."""
    def _worker() -> None:
        sys_name = platform.system()
        try:
            if sys_name == "Darwin":
                subprocess.run(["say", "-v", "Milena", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif sys_name == "Windows":
                ps = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    f"$s.Speak('{text.replace(chr(39), '')}')"
                )
                subprocess.run(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                for cmd in (["spd-say", "-l", "ru", text], ["espeak", "-v", "ru", text]):
                    try:
                        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                        break
                    except FileNotFoundError:
                        continue
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


class GeoMasterApp(tk.Tk):
    def __init__(self, api_url: str = "http://127.0.0.1:8080") -> None:
        super().__init__()
        self.title("ГеоМастер — Все 195 стран мира (C++ / Python SRS)")
        self.geometry("1120x780")
        self.minsize(860, 640)
        self.configure(bg=C["bg"])

        self.api = GeoMasterApiClient(api_url)
        self.cloud = FirebaseCloudClient()

        self.active_tab = "capital"
        self.current_question: Optional[Dict[str, Any]] = None
        self.answered = False
        self.last_correct = False
        self.map_used_hint = False
        self.all_countries: List[Dict[str, Any]] = []
        self.flag_cache: Dict[str, Any] = {}
        self.flag_cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "flag_cache")
        os.makedirs(self.flag_cache_dir, exist_ok=True)

        # Map pan/zoom state
        self.map_zoom = 1.0
        self.map_pan_x = 0.0
        self.map_pan_y = 0.0
        self._drag_last: Optional[Tuple[int, int]] = None
        self._drag_moved = False
        self.map_highlights: Dict[str, str] = {}  # code -> "ok" | "wrong" | "hint"
        self.map_hover_code: Optional[str] = None
        self._sync_after_id: Optional[str] = None
        self._toast_after_id: Optional[str] = None

        self.settings: Dict[str, Any] = {
            "voice": False,
            "dailyNewLimit": 20,
            "inputMode": "choice",
            "sessionMode": "srs",
            "region": "ALL",
        }
        self.streak = 0
        self.exit_code = 0
        self.update_info: Optional[Dict[str, Any]] = None

        self._setup_ttk_styles()
        self._build_layout()
        self._bind_shortcuts()

        # Boot sequence
        self.after(50, self._boot)

    # ------------------------------------------------------------------
    # Styling & Layout
    # ------------------------------------------------------------------
    def _setup_ttk_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Geo.TCombobox",
            fieldbackground=C["input"],
            background=C["elev"],
            foreground=C["text"],
            arrowcolor=C["muted"],
            bordercolor=C["border"],
            lightcolor=C["border"],
            darkcolor=C["border"],
            padding=5,
        )
        style.map(
            "Geo.TCombobox",
            fieldbackground=[("readonly", C["input"])],
            foreground=[("readonly", C["text"])],
            selectbackground=[("readonly", C["input"])],
            selectforeground=[("readonly", C["text"])],
        )
        style.configure(
            "Geo.Treeview",
            background=C["input"],
            fieldbackground=C["input"],
            foreground=C["text"],
            rowheight=30,
            borderwidth=0,
            font=("Helvetica", 11),
        )
        style.configure(
            "Geo.Treeview.Heading",
            background=C["panel"],
            foreground=C["muted"],
            relief="flat",
            font=("Helvetica", 10, "bold"),
        )
        style.map("Geo.Treeview", background=[("selected", C["elev_hover"])])

    def _btn(
        self,
        parent: tk.Widget,
        text: str,
        command: Any,
        primary: bool = False,
        danger: bool = False,
        padx: int = 14,
        pady: int = 6,
        font_size: int = 11,
    ) -> tk.Button:
        if primary:
            bg, fg, active_bg = C["primary"], C["primary_text"], "#8ef242"
            weight = "bold"
        elif danger:
            bg, fg, active_bg = C["bad_bg"], "#fecdd3", "#5c1f3b"
            weight = "bold"
        else:
            bg, fg, active_bg = C["elev"], C["text"], C["elev_hover"]
            weight = "bold"
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=C["primary_dark"] if primary else C["border"],
            padx=padx,
            pady=pady,
            cursor="hand2",
            font=("Helvetica", font_size, weight),
        )

    def _build_layout(self) -> None:
        # ---- Top Header ----
        topbar = tk.Frame(self, bg=C["topbar"], height=60, highlightbackground=C["border"], highlightthickness=1)
        topbar.pack(fill="x", side="top")

        brand = tk.Frame(topbar, bg=C["topbar"])
        brand.pack(side="left", padx=16, pady=10)
        tk.Label(
            brand, text="ГеоМастер", bg=C["topbar"], fg=C["text"], font=("Helvetica", 17, "bold italic")
        ).pack(side="left")
        tk.Label(
            brand,
            text="195 стран · SRS",
            bg=C["elev"],
            fg=C["muted"],
            font=("Helvetica", 9, "bold"),
            padx=8,
            pady=2,
        ).pack(side="left", padx=(8, 0))

        # Nav capsule
        nav = tk.Frame(topbar, bg=C["input"], padx=4, pady=4, highlightbackground=C["border"], highlightthickness=1)
        nav.pack(side="left", padx=16, pady=8)
        self.nav_buttons: Dict[str, tk.Button] = {}
        for tab_id, label in [
            ("capital", "Столицы"),
            ("flag", "Флаги"),
            ("map", "Карта"),
            ("stats", "Прогресс и SRS"),
            ("ref", "Справочник"),
        ]:
            b = tk.Button(
                nav,
                text=label,
                command=lambda t=tab_id: self.switch_tab(t),
                relief="flat",
                bd=0,
                padx=12,
                pady=5,
                cursor="hand2",
                font=("Helvetica", 11, "bold"),
            )
            b.pack(side="left", padx=2)
            self.nav_buttons[tab_id] = b

        # Right actions
        actions = tk.Frame(topbar, bg=C["topbar"])
        actions.pack(side="right", padx=16, pady=8)

        self.sync_label = tk.Label(
            actions,
            text="● Локально",
            bg=C["elev"],
            fg=C["muted"],
            font=("Helvetica", 10, "bold"),
            padx=10,
            pady=4,
        )
        self.sync_label.pack(side="left", padx=(0, 8))

        self.update_btn = self._btn(actions, "Обновления", self.open_updates_modal, padx=10, pady=5, font_size=10)
        self.update_btn.pack(side="left", padx=(0, 8))

        self.account_btn = self._btn(actions, "Кабинет", self.open_account_modal, padx=12, pady=5, font_size=10)
        self.account_btn.pack(side="left", padx=(0, 8))

        self.storage_btn = self._btn(actions, "Память", self.open_storage_modal, primary=True, padx=12, pady=5, font_size=10)
        self.storage_btn.pack(side="left")

        # ---- Main Container ----
        self.main_wrap = tk.Frame(self, bg=C["bg"])
        self.main_wrap.pack(fill="both", expand=True, padx=20, pady=14)

        # ---- Controls Bar ----
        self.controls_bar = tk.Frame(
            self.main_wrap, bg=C["panel"], padx=14, pady=10, highlightbackground=C["border"], highlightthickness=1
        )
        self.controls_bar.pack(fill="x", pady=(0, 14))

        left_ctrl = tk.Frame(self.controls_bar, bg=C["panel"])
        left_ctrl.pack(side="left", fill="x")

        # Session mode
        self.session_mode_wrap = tk.Frame(left_ctrl, bg=C["panel"])
        self.session_mode_wrap.pack(side="left", padx=(0, 12))
        tk.Label(self.session_mode_wrap, text="Режим", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(side="left", padx=(0, 6))
        self.mode_var = tk.StringVar(value=SESSION_MODES[0][1])
        self.mode_combo = ttk.Combobox(
            self.session_mode_wrap,
            textvariable=self.mode_var,
            values=[v for _, v in SESSION_MODES],
            state="readonly",
            width=21,
            style="Geo.TCombobox",
        )
        self.mode_combo.pack(side="left")
        self.mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        # Region
        reg_wrap = tk.Frame(left_ctrl, bg=C["panel"])
        reg_wrap.pack(side="left", padx=(0, 12))
        tk.Label(reg_wrap, text="Регион", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(side="left", padx=(0, 6))
        self.region_var = tk.StringVar(value=REGIONS[0][1])
        self.region_combo = ttk.Combobox(
            reg_wrap,
            textvariable=self.region_var,
            values=[v for _, v in REGIONS],
            state="readonly",
            width=16,
            style="Geo.TCombobox",
        )
        self.region_combo.pack(side="left")
        self.region_combo.bind("<<ComboboxSelected>>", self._on_region_change)

        # Input mode
        self.input_mode_wrap = tk.Frame(left_ctrl, bg=C["panel"])
        self.input_mode_wrap.pack(side="left", padx=(0, 12))
        tk.Label(self.input_mode_wrap, text="Ответ", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(side="left", padx=(0, 6))
        self.input_var = tk.StringVar(value=INPUT_MODES[0][1])
        self.input_combo = ttk.Combobox(
            self.input_mode_wrap,
            textvariable=self.input_var,
            values=[v for _, v in INPUT_MODES],
            state="readonly",
            width=16,
            style="Geo.TCombobox",
        )
        self.input_combo.pack(side="left")
        self.input_combo.bind("<<ComboboxSelected>>", self._on_input_mode_change)

        # Daily new limit
        self.limit_wrap = tk.Frame(left_ctrl, bg=C["panel"])
        self.limit_wrap.pack(side="left", padx=(0, 10))
        tk.Label(self.limit_wrap, text="Новых/день", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(side="left", padx=(0, 6))
        self.limit_var = tk.StringVar(value="20")
        self.limit_entry = tk.Entry(
            self.limit_wrap,
            textvariable=self.limit_var,
            width=5,
            justify="center",
            bg=C["input"],
            fg=C["text"],
            insertbackground=C["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=C["border"],
            font=("Helvetica", 11, "bold"),
        )
        self.limit_entry.pack(side="left", ipady=4)
        self.limit_entry.bind("<Return>", self._on_limit_commit)
        self.limit_entry.bind("<FocusOut>", self._on_limit_commit)

        self.inf_btn = self._btn(self.limit_wrap, "∞", self._on_unlimited_click, padx=8, pady=3, font_size=11)
        self.inf_btn.pack(side="left", padx=(4, 0))

        # Right side of controls bar: voice + streak
        right_ctrl = tk.Frame(self.controls_bar, bg=C["panel"])
        right_ctrl.pack(side="right")

        self.voice_btn = self._btn(right_ctrl, "Озвучка: ВЫКЛ", self._on_toggle_voice, padx=11, pady=4, font_size=10)
        self.voice_btn.pack(side="left", padx=(0, 10))

        self.streak_lbl = tk.Label(
            right_ctrl,
            text="Серия: 0",
            bg=C["gold_bg"],
            fg=C["gold"],
            font=("Helvetica", 11, "bold"),
            padx=12,
            pady=4,
            highlightbackground=C["gold"],
            highlightthickness=1,
        )
        self.streak_lbl.pack(side="left")

        # ---- View Frames ----
        self.view_quiz = tk.Frame(self.main_wrap, bg=C["panel"], padx=24, pady=20, highlightbackground=C["border"], highlightthickness=1)
        self.view_map = tk.Frame(self.main_wrap, bg=C["panel"], padx=16, pady=14, highlightbackground=C["border"], highlightthickness=1)
        self.view_stats = tk.Frame(self.main_wrap, bg=C["panel"], padx=24, pady=20, highlightbackground=C["border"], highlightthickness=1)
        self.view_ref = tk.Frame(self.main_wrap, bg=C["panel"], padx=24, pady=20, highlightbackground=C["border"], highlightthickness=1)

        self._build_quiz_view()
        self._build_map_view()
        self._build_stats_view()
        self._build_ref_view()

        # Toast bar at bottom
        self.toast_label = tk.Label(
            self,
            text="",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 11, "bold"),
            padx=16,
            pady=8,
            highlightbackground=C["primary"],
            highlightthickness=1,
        )

    def _build_quiz_view(self) -> None:
        hdr = tk.Frame(self.view_quiz, bg=C["panel"])
        hdr.pack(fill="x", pady=(0, 12))
        self.quiz_badges_frame = tk.Frame(hdr, bg=C["panel"])
        self.quiz_badges_frame.pack(side="left")
        self.quiz_meta_lbl = tk.Label(
            hdr, text="", bg=C["input"], fg=C["muted"], font=("Helvetica", 10), padx=10, pady=4
        )
        self.quiz_meta_lbl.pack(side="right")

        self.quiz_prompt_frame = tk.Frame(self.view_quiz, bg=C["panel"])
        self.quiz_prompt_frame.pack(fill="x", pady=(10, 18))

        self.quiz_answer_frame = tk.Frame(self.view_quiz, bg=C["panel"])
        self.quiz_answer_frame.pack(fill="x", pady=(0, 12))

        self.quiz_feedback_frame = tk.Frame(self.view_quiz, bg=C["panel"])
        self.quiz_feedback_frame.pack(fill="x", pady=(6, 0))

    def _build_map_view(self) -> None:
        hdr = tk.Frame(self.view_map, bg=C["panel"])
        hdr.pack(fill="x", pady=(0, 10))
        self.map_badges_frame = tk.Frame(hdr, bg=C["panel"])
        self.map_badges_frame.pack(side="left")
        self.map_meta_lbl = tk.Label(
            hdr, text="", bg=C["input"], fg=C["muted"], font=("Helvetica", 10), padx=10, pady=4
        )
        self.map_meta_lbl.pack(side="right")

        banner = tk.Frame(self.view_map, bg=C["input"], padx=14, pady=10, highlightbackground=C["border"], highlightthickness=1)
        banner.pack(fill="x", pady=(0, 10))

        left_b = tk.Frame(banner, bg=C["input"])
        left_b.pack(side="left")
        tk.Label(left_b, text="Найдите на карте страну:", bg=C["input"], fg=C["muted"], font=("Helvetica", 10)).pack(anchor="w")
        self.map_target_lbl = tk.Label(
            left_b, text="—", bg=C["input"], fg=C["text"], font=("Helvetica", 20, "bold italic")
        )
        self.map_target_lbl.pack(anchor="w")

        right_b = tk.Frame(banner, bg=C["input"])
        right_b.pack(side="right")
        self._btn(right_b, "Озвучить", self._on_map_speak, padx=10, pady=5, font_size=10).pack(side="left", padx=3)
        self._btn(right_b, "Подсказка", self._on_map_hint, padx=10, pady=5, font_size=10).pack(side="left", padx=3)
        self._btn(right_b, "Показать ответ", self._on_map_give_up, padx=10, pady=5, font_size=10).pack(side="left", padx=3)
        self._btn(right_b, "+", lambda: self._zoom_map(1.4), padx=8, pady=5, font_size=10).pack(side="left", padx=(10, 2))
        self._btn(right_b, "-", lambda: self._zoom_map(0.72), padx=8, pady=5, font_size=10).pack(side="left", padx=2)
        self._btn(right_b, "Сброс", self._reset_map_view, padx=8, pady=5, font_size=10).pack(side="left", padx=2)

        self.map_canvas = tk.Canvas(
            self.view_map,
            bg=C["bg_deep"],
            highlightthickness=1,
            highlightbackground=C["border"],
            height=410,
            cursor="hand2",
        )
        self.map_canvas.pack(fill="both", expand=True)
        self.map_canvas.bind("<Configure>", lambda _e: self._draw_map())
        self.map_canvas.bind("<ButtonPress-1>", self._on_map_press)
        self.map_canvas.bind("<B1-Motion>", self._on_map_drag)
        self.map_canvas.bind("<ButtonRelease-1>", self._on_map_release)
        self.map_canvas.bind("<Motion>", self._on_map_hover)
        self.map_canvas.bind("<MouseWheel>", self._on_map_wheel)
        self.map_canvas.bind("<Button-4>", lambda _e: self._zoom_map(1.2))
        self.map_canvas.bind("<Button-5>", lambda _e: self._zoom_map(0.82))

        self.map_feedback_frame = tk.Frame(self.view_map, bg=C["panel"])
        self.map_feedback_frame.pack(fill="x", pady=(10, 0))

    def _build_stats_view(self) -> None:
        tk.Label(
            self.view_stats,
            text="Прогресс и интервальное повторение (SM-2)",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 18, "bold italic"),
        ).pack(anchor="w", pady=(0, 14))

        self.stats_tiles_frame = tk.Frame(self.view_stats, bg=C["panel"])
        self.stats_tiles_frame.pack(fill="x", pady=(0, 16))

        tk.Label(
            self.view_stats,
            text="Прогноз повторений на 7 дней",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 12, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self.forecast_canvas = tk.Canvas(
            self.view_stats,
            bg=C["input"],
            height=155,
            highlightthickness=1,
            highlightbackground=C["border"],
        )
        self.forecast_canvas.pack(fill="x", pady=(0, 16))

        tk.Label(
            self.view_stats,
            text="Разбивка по колодам",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 12, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        cols = ("deck", "new", "learning", "due", "mastered")
        self.deck_tree = ttk.Treeview(self.view_stats, columns=cols, show="headings", height=4, style="Geo.Treeview")
        for col, title, w in [
            ("deck", "Колода", 180),
            ("new", "Новые", 120),
            ("learning", "Изучаемые", 130),
            ("due", "К повтору сегодня", 170),
            ("mastered", "Освоено (≥ 21 дн.)", 170),
        ]:
            self.deck_tree.heading(col, text=title)
            self.deck_tree.column(col, width=w, anchor="w" if col == "deck" else "center")
        self.deck_tree.pack(fill="x")

    def _build_ref_view(self) -> None:
        top = tk.Frame(self.view_ref, bg=C["panel"])
        top.pack(fill="x", pady=(0, 12))
        tk.Label(
            top,
            text="Справочник (195 стран мира)",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 18, "bold italic"),
        ).pack(side="left")

        filters = tk.Frame(top, bg=C["panel"])
        filters.pack(side="right")
        self.ref_search_var = tk.StringVar()
        self.ref_search_var.trace_add("write", lambda *_: self._refresh_ref())
        tk.Entry(
            filters,
            textvariable=self.ref_search_var,
            width=26,
            bg=C["input"],
            fg=C["text"],
            insertbackground=C["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=C["border"],
            font=("Helvetica", 11),
        ).pack(side="left", padx=(0, 8), ipady=4)

        self.ref_region_var = tk.StringVar(value=REGIONS[0][1])
        ref_combo = ttk.Combobox(
            filters,
            textvariable=self.ref_region_var,
            values=[v for _, v in REGIONS],
            state="readonly",
            width=18,
            style="Geo.TCombobox",
        )
        ref_combo.pack(side="left")
        ref_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_ref())

        table_wrap = tk.Frame(self.view_ref, bg=C["panel"])
        table_wrap.pack(fill="both", expand=True)

        cols = ("code", "name", "capital", "region", "srs")
        self.ref_tree = ttk.Treeview(table_wrap, columns=cols, show="headings", style="Geo.Treeview")
        for col, title, w in [
            ("code", "Код", 65),
            ("name", "Страна", 240),
            ("capital", "Столица", 220),
            ("region", "Регион", 160),
            ("srs", "SRS (Стол / Флаг / Карта)", 240),
        ]:
            self.ref_tree.heading(col, text=title)
            self.ref_tree.column(col, width=w, anchor="center" if col == "code" else "w")
        sb = ttk.Scrollbar(table_wrap, orient="vertical", command=self.ref_tree.yview)
        self.ref_tree.configure(yscrollcommand=sb.set)
        self.ref_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    # ------------------------------------------------------------------
    # Boot & Sync
    # ------------------------------------------------------------------
    def _boot(self) -> None:
        try:
            self.api.health()
            st = self.api.get_state()
            self.settings = st.get("settings", self.settings)
            self.streak = st.get("streak", 0)
            self.all_countries = self.api.get_countries("ALL", "")
            self._apply_settings_to_ui()
            self.switch_tab("capital")
            if os.environ.get("GEOMASTER_SKIP_GUI_CHECK") != "1":
                self.after(1200, lambda: self._check_updates_bg(silent=True))
        except Exception as e:
            messagebox.showerror(
                "Нет связи с C++ сервером",
                f"Не удалось подключиться к бэкенду ({self.api.base_url}).\n"
                f"Сначала запустите C++ сервер (или python3 run.py).\n\nОшибка: {e}",
            )

    def _apply_settings_to_ui(self) -> None:
        mode_map = dict(SESSION_MODES)
        reg_map = dict(REGIONS)
        inp_map = dict(INPUT_MODES)
        self.mode_var.set(mode_map.get(self.settings.get("sessionMode", "srs"), SESSION_MODES[0][1]))
        self.region_var.set(reg_map.get(self.settings.get("region", "ALL"), REGIONS[0][1]))
        self.input_var.set(inp_map.get(self.settings.get("inputMode", "choice"), INPUT_MODES[0][1]))
        lim = int(self.settings.get("dailyNewLimit", 20))
        self.limit_var.set(str(lim))
        self._update_inf_btn(lim >= 195)
        self.voice_btn.configure(text="Озвучка: ВКЛ" if self.settings.get("voice") else "Озвучка: ВЫКЛ")
        self.streak_lbl.configure(text=f"Серия: {self.streak}")

    def _update_inf_btn(self, is_all: bool) -> None:
        if is_all:
            self.inf_btn.configure(bg=C["primary"], fg=C["primary_text"])
        else:
            self.inf_btn.configure(bg=C["elev"], fg=C["text"])

    def show_toast(self, text: str) -> None:
        self.toast_label.configure(text=text)
        self.toast_label.place(relx=0.98, rely=0.97, anchor="se")
        if self._toast_after_id:
            self.after_cancel(self._toast_after_id)
        self._toast_after_id = self.after(2500, self.toast_label.place_forget)

    def _schedule_cloud_push(self, immediate: bool = False) -> None:
        if not self.cloud.is_logged_in:
            return
        if self._sync_after_id:
            self.after_cancel(self._sync_after_id)
            self._sync_after_id = None
        if immediate:
            self._push_to_cloud_bg()
        else:
            self._sync_after_id = self.after(450, self._push_to_cloud_bg)

    def _push_to_cloud_bg(self) -> None:
        if not self.cloud.is_logged_in:
            return
        self._set_sync_badge("syncing", "● Синхронизация...")

        def _work() -> None:
            try:
                raw_state = json.loads(self.api.export_geomaster().decode("utf-8"))
                self.cloud.push_state(raw_state)
                self.after(0, lambda: self._set_sync_badge("online", "● Облако ✓"))
            except Exception:
                self.after(0, lambda: self._set_sync_badge("offline", "● Офлайн"))

        threading.Thread(target=_work, daemon=True).start()

    def _set_sync_badge(self, mode: str, text: str) -> None:
        if mode == "online":
            self.sync_label.configure(text=text, bg=C["ok_bg"], fg=C["ok"])
        elif mode == "syncing":
            self.sync_label.configure(text=text, bg=C["warn_bg"], fg=C["warn"])
        elif mode == "error":
            self.sync_label.configure(text=text, bg=C["bad_bg"], fg=C["bad"])
        else:
            self.sync_label.configure(text=text, bg=C["elev"], fg=C["muted"])

    # ------------------------------------------------------------------
    # Navigation & Settings Handlers
    # ------------------------------------------------------------------
    def switch_tab(self, tab: str) -> None:
        self.active_tab = tab
        for tid, btn in self.nav_buttons.items():
            if tid == tab:
                btn.configure(bg=C["primary"], fg=C["primary_text"])
            else:
                btn.configure(bg=C["input"], fg=C["muted"])

        is_quiz = tab in ("capital", "flag")
        is_train = is_quiz or tab == "map"

        if is_train:
            self.controls_bar.pack(fill="x", pady=(0, 14), before=self.view_quiz if self.view_quiz.winfo_ismapped() else None)
            if is_quiz:
                self.input_mode_wrap.pack(side="left", padx=(0, 12))
            else:
                self.input_mode_wrap.pack_forget()
        else:
            self.controls_bar.pack_forget()

        for frame in (self.view_quiz, self.view_map, self.view_stats, self.view_ref):
            frame.pack_forget()

        if is_quiz:
            self.view_quiz.pack(fill="both", expand=True)
            self._load_question()
        elif tab == "map":
            self.view_map.pack(fill="both", expand=True)
            self._load_question()
        elif tab == "stats":
            self.view_stats.pack(fill="both", expand=True)
            self._refresh_stats()
        elif tab == "ref":
            self.view_ref.pack(fill="both", expand=True)
            self._refresh_ref()

    def _save_settings_patch(self, **patch: Any) -> None:
        res = self.api.update_settings(**patch)
        self.settings = res.get("settings", self.settings)
        self._apply_settings_to_ui()
        self._schedule_cloud_push()
        if self.active_tab in ("capital", "flag", "map"):
            self._load_question()

    def _on_mode_change(self, _e: Any = None) -> None:
        rev = {v: k for k, v in SESSION_MODES}
        self._save_settings_patch(sessionMode=rev.get(self.mode_var.get(), "srs"))

    def _on_region_change(self, _e: Any = None) -> None:
        rev = {v: k for k, v in REGIONS}
        self._save_settings_patch(region=rev.get(self.region_var.get(), "ALL"))

    def _on_input_mode_change(self, _e: Any = None) -> None:
        rev = {v: k for k, v in INPUT_MODES}
        self._save_settings_patch(inputMode=rev.get(self.input_var.get(), "choice"))

    def _on_limit_commit(self, _e: Any = None) -> None:
        try:
            val = int(self.limit_var.get().strip())
        except ValueError:
            val = 20
        val = max(0, min(999, val))
        self.limit_var.set(str(val))
        self._save_settings_patch(dailyNewLimit=val)
        self.show_toast(f"Новых карточек в день: {'без лимита (195)' if val >= 195 else f'{val} шт.'}")

    def _on_unlimited_click(self) -> None:
        cur = int(self.settings.get("dailyNewLimit", 20))
        nxt = 20 if cur >= 195 else 195
        self.limit_var.set(str(nxt))
        self._save_settings_patch(dailyNewLimit=nxt)
        self.show_toast(f"Новых карточек в день: {'без лимита (195)' if nxt >= 195 else '20 шт.'}")

    def _on_toggle_voice(self) -> None:
        nxt = not bool(self.settings.get("voice", False))
        res = self.api.update_settings(voice=nxt)
        self.settings = res.get("settings", self.settings)
        self._apply_settings_to_ui()
        self._schedule_cloud_push()

    # ------------------------------------------------------------------
    # Badges helper
    # ------------------------------------------------------------------
    def _render_badges(self, frame: tk.Frame, counts: Dict[str, int]) -> None:
        for w in frame.winfo_children():
            w.destroy()
        for label, bg, fg in [
            (f"Новые: {counts.get('newAvail', 0)}", C["cyan_bg"], C["cyan"]),
            (f"Изучаемые: {counts.get('learn', 0)}", C["warn_bg"], C["warn"]),
            (f"Повтор: {counts.get('due', 0)}", C["ok_bg"], C["ok"]),
        ]:
            tk.Label(
                frame, text=label, bg=bg, fg=fg, font=("Helvetica", 10, "bold"), padx=10, pady=4
            ).pack(side="left", padx=(0, 6))

    # ------------------------------------------------------------------
    # Quiz Flow (Capitals & Flags)
    # ------------------------------------------------------------------
    def _load_question(self) -> None:
        self.answered = False
        self.last_correct = False
        self.map_used_hint = False

        q = self.api.get_question(self.active_tab)
        self.current_question = q
        self.streak = q.get("streak", self.streak)
        self.streak_lbl.configure(text=f"Серия: {self.streak}")

        if self.active_tab == "map":
            self._render_map_question(q)
            return

        self._render_badges(self.quiz_badges_frame, q.get("counts", {}))
        for frame in (self.quiz_prompt_frame, self.quiz_answer_frame, self.quiz_feedback_frame):
            for w in frame.winfo_children():
                w.destroy()

        if q.get("done") or not q.get("country"):
            self.quiz_meta_lbl.configure(text="")
            tk.Label(
                self.quiz_prompt_frame,
                text="На сегодня колода пройдена!",
                bg=C["panel"],
                fg=C["primary"],
                font=("Helvetica", 24, "bold italic"),
            ).pack(pady=(20, 8))
            tk.Label(
                self.quiz_prompt_frame,
                text="Все запланированные карточки повторены. Можно увеличить лимит новых карточек или переключиться на свободную тренировку.",
                bg=C["panel"],
                fg=C["muted"],
                font=("Helvetica", 11),
                wraplength=540,
            ).pack(pady=(0, 16))
            self._btn(
                self.quiz_prompt_frame,
                "Перейти в свободную тренировку",
                lambda: self._save_settings_patch(sessionMode="free"),
                primary=True,
            ).pack()
            return

        country = q["country"]
        card = q["card"]
        other = q.get("otherDecks", [])
        other_txt = f" · Уже пройдено: {', '.join(other)}" if other else ""
        self.quiz_meta_lbl.configure(
            text=f"{country['region']} · Интервал: {card['interval']} дн · Ease: {card['ease']}{other_txt}"
        )

        if self.active_tab == "capital":
            tk.Label(
                self.quiz_prompt_frame,
                text="Назовите столицу страны",
                bg=C["panel"],
                fg=C["muted"],
                font=("Helvetica", 12),
            ).pack()
            tk.Label(
                self.quiz_prompt_frame,
                text=country["name"],
                bg=C["panel"],
                fg=C["text"],
                font=("Helvetica", 30, "bold italic"),
            ).pack(pady=(6, 10))
            self._btn(
                self.quiz_prompt_frame,
                "Произнести",
                lambda n=country["name"]: speak_ru_async(n),
                padx=12,
                pady=4,
                font_size=10,
            ).pack()
            if self.settings.get("voice"):
                speak_ru_async(country["name"])
        else:
            tk.Label(
                self.quiz_prompt_frame,
                text="Какой стране принадлежит этот флаг?",
                bg=C["panel"],
                fg=C["muted"],
                font=("Helvetica", 12),
            ).pack(pady=(0, 10))
            flag_box = tk.Frame(
                self.quiz_prompt_frame,
                bg=C["input"],
                padx=20,
                pady=16,
                highlightbackground=C["border"],
                highlightthickness=1,
            )
            flag_box.pack()
            self.flag_img_label = tk.Label(
                flag_box,
                text=f"Загрузка флага ({country['code'].upper()})...",
                bg=C["input"],
                fg=C["muted"],
                font=("Helvetica", 13, "bold"),
                width=26,
                height=7,
            )
            self.flag_img_label.pack()
            self._load_flag_image_async(country["code"])

        # Answer area
        if self.settings.get("inputMode") == "choice":
            grid = tk.Frame(self.quiz_answer_frame, bg=C["panel"])
            grid.pack()
            self.choice_buttons: List[Tuple[str, tk.Button]] = []
            for idx, ch in enumerate(q.get("choices", [])):
                r, c = divmod(idx, 2)
                btn = tk.Button(
                    grid,
                    text=f"  {idx + 1}   {ch['label']}",
                    command=lambda code=ch["code"]: self._submit_choice(code),
                    bg=C["elev"],
                    fg=C["text"],
                    activebackground=C["elev_hover"],
                    activeforeground=C["text"],
                    relief="flat",
                    bd=0,
                    anchor="w",
                    width=28,
                    padx=14,
                    pady=12,
                    cursor="hand2",
                    highlightthickness=1,
                    highlightbackground=C["border"],
                    font=("Helvetica", 12, "bold"),
                )
                btn.grid(row=r, column=c, padx=7, pady=6, sticky="ew")
                self.choice_buttons.append((ch["code"], btn))
        else:
            form = tk.Frame(self.quiz_answer_frame, bg=C["panel"])
            form.pack(pady=6)
            self.type_var = tk.StringVar()
            self.type_entry = tk.Entry(
                form,
                textvariable=self.type_var,
                width=32,
                bg=C["input"],
                fg=C["text"],
                insertbackground=C["text"],
                relief="flat",
                highlightthickness=1,
                highlightbackground=C["border"],
                font=("Helvetica", 13),
            )
            self.type_entry.pack(side="left", padx=(0, 8), ipady=8)
            self.type_entry.bind("<Return>", lambda _e: self._submit_typed())
            self._btn(form, "Проверить", self._submit_typed, primary=True, padx=18, pady=8, font_size=12).pack(side="left")
            self.type_entry.focus_set()

    def _load_flag_image_async(self, code: str) -> None:
        if code in self.flag_cache:
            self._apply_flag_photo(code, self.flag_cache[code])
            return

        def _worker() -> None:
            cache_path = os.path.join(self.flag_cache_dir, f"{code.lower()}.png")
            data: Optional[bytes] = None
            if os.path.exists(cache_path):
                try:
                    with open(cache_path, "rb") as f:
                        data = f.read()
                except Exception:
                    data = None
            if data is None:
                try:
                    url = f"https://flagcdn.com/w320/{code.lower()}.png"
                    req = urllib.request.Request(url, headers={"User-Agent": "GeoMaster/2.0"})
                    with urllib.request.urlopen(req, timeout=6.0) as resp:
                        data = resp.read()
                    with open(cache_path, "wb") as f:
                        f.write(data)
                except Exception:
                    data = None

            def _ui_update() -> None:
                if not data:
                    if hasattr(self, "flag_img_label") and self.flag_img_label.winfo_exists():
                        self.flag_img_label.configure(text=f"ФЛАГ [{code.upper()}]\n(нет сети)")
                    return
                try:
                    if HAS_PIL:
                        from io import BytesIO
                        im = Image.open(BytesIO(data))
                        im.thumbnail((260, 165))
                        photo = ImageTk.PhotoImage(im)
                    else:
                        photo = tk.PhotoImage(data=data)
                        if photo.width() > 280:
                            photo = photo.subsample(max(1, photo.width() // 260))
                    self.flag_cache[code] = photo
                    self._apply_flag_photo(code, photo)
                except Exception:
                    if hasattr(self, "flag_img_label") and self.flag_img_label.winfo_exists():
                        self.flag_img_label.configure(text=f"ФЛАГ [{code.upper()}]")

            self.after(0, _ui_update)

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_flag_photo(self, code: str, photo: Any) -> None:
        if (
            self.current_question
            and self.current_question.get("country", {}).get("code") == code
            and hasattr(self, "flag_img_label")
            and self.flag_img_label.winfo_exists()
        ):
            self.flag_img_label.configure(image=photo, text="", width=0, height=0)
            self.flag_img_label.image = photo

    def _submit_choice(self, clicked_code: str) -> None:
        if self.answered or not self.current_question or not self.current_question.get("country"):
            return
        target = self.current_question["country"]
        res = self.api.submit_answer(self.active_tab, target["code"], clicked_code=clicked_code)
        is_ok = bool(res.get("isOk"))
        for code, btn in self.choice_buttons:
            btn.configure(state="disabled")
            if code == target["code"]:
                btn.configure(bg=C["ok_bg"], disabledforeground="#ffffff", highlightbackground=C["ok"])
            elif code == clicked_code and not is_ok:
                btn.configure(bg=C["bad_bg"], disabledforeground="#ffe4e6", highlightbackground=C["bad"])
        self._show_quiz_feedback(res)

    def _submit_typed(self) -> None:
        if self.answered or not self.current_question or not self.current_question.get("country"):
            return
        target = self.current_question["country"]
        txt = self.type_var.get()
        self.type_entry.configure(state="disabled")
        res = self.api.submit_answer(self.active_tab, target["code"], typed_text=txt)
        self._show_quiz_feedback(res)

    def _show_quiz_feedback(self, res: Dict[str, Any]) -> None:
        self.answered = True
        self.last_correct = bool(res.get("isOk"))
        self.streak = res.get("streak", self.streak)
        self.streak_lbl.configure(text=f"Серия: {self.streak}")

        c = res["country"]
        is_ok = self.last_correct
        bg = C["ok_bg"] if is_ok else C["bad_bg"]
        fg = C["ok"] if is_ok else C["bad"]

        banner = tk.Frame(self.quiz_feedback_frame, bg=bg, padx=16, pady=12, highlightbackground=fg, highlightthickness=1)
        banner.pack(fill="x", padx=40)
        tk.Label(banner, text="Верно!" if is_ok else "Неверно", bg=bg, fg=fg, font=("Helvetica", 14, "bold")).pack()
        tk.Label(
            banner,
            text=f"{c['name']} — столица: {c['capital']} ({c['region']})",
            bg=bg,
            fg=C["text"],
            font=("Helvetica", 11),
        ).pack(pady=(3, 0))

        previews = res.get("previews", {})
        rec = res.get("recommendedQuality", 3 if is_ok else 1)
        srs_row = tk.Frame(self.quiz_feedback_frame, bg=C["panel"])
        srs_row.pack(pady=(10, 0))
        for q_num, label, color in [
            (1, "1 · Снова", C["bad"]),
            (2, "2 · Трудно", C["warn"]),
            (3, "3 · Хорошо", C["ok"]),
            (4, "4 · Легко", C["cyan"]),
        ]:
            interval_txt = previews.get(str(q_num), "")
            b = tk.Button(
                srs_row,
                text=f"{label}\n{interval_txt}",
                command=lambda qn=q_num: self._rate_current(qn),
                bg=C["elev"],
                fg=C["text"],
                activebackground=C["elev_hover"],
                activeforeground=C["text"],
                relief="flat",
                width=14,
                pady=8,
                cursor="hand2",
                highlightthickness=2 if q_num == rec else 1,
                highlightbackground=C["primary"] if q_num == rec else color,
                font=("Helvetica", 11, "bold"),
            )
            b.pack(side="left", padx=5)

    def _rate_current(self, quality: int) -> None:
        if not self.current_question or not self.current_question.get("country"):
            return
        code = self.current_question["country"]["code"]
        self.api.rate_card(self.active_tab, code, quality)
        self._schedule_cloud_push()
        self._load_question()

    # ------------------------------------------------------------------
    # Interactive World Map (Auto-SRS without 4 manual rating buttons)
    # ------------------------------------------------------------------
    def _lonlat_to_xy(self, lon: float, lat: float, w: float, h: float) -> Tuple[float, float]:
        base_x = (lon + 180.0) / 360.0 * w
        base_y = (90.0 - lat) / 180.0 * h
        x = (base_x - w / 2.0) * self.map_zoom + w / 2.0 + self.map_pan_x
        y = (base_y - h / 2.0) * self.map_zoom + h / 2.0 + self.map_pan_y
        return x, y

    def _draw_map(self) -> None:
        cv = self.map_canvas
        cv.delete("all")
        w = max(400, cv.winfo_width())
        h = max(300, cv.winfo_height())

        # Subtle graticule grid
        for lon in range(-150, 180, 30):
            x1, y1 = self._lonlat_to_xy(lon, 85, w, h)
            x2, y2 = self._lonlat_to_xy(lon, -85, w, h)
            cv.create_line(x1, y1, x2, y2, fill="#1a1240", width=1)
        for lat in range(-60, 90, 30):
            x1, y1 = self._lonlat_to_xy(-180, lat, w, h)
            x2, y2 = self._lonlat_to_xy(180, lat, w, h)
            cv.create_line(x1, y1, x2, y2, fill="#1a1240", width=1, dash=(3, 4) if lat == 0 else ())

        # Continent silhouettes
        for poly in CONTINENT_POLYGONS:
            pts: List[float] = []
            for lon, lat in poly:
                px, py = self._lonlat_to_xy(lon, lat, w, h)
                pts.extend([px, py])
            cv.create_polygon(pts, fill=C["map_land"], outline=C["map_land_border"], width=1.2, smooth=False)

        # Plot all 195 country markers
        reg_filter = self.settings.get("region", "ALL")
        r_base = max(4.2, min(9.5, 4.8 * math.sqrt(self.map_zoom)))
        for c in self.all_countries:
            code = c["code"]
            px, py = self._lonlat_to_xy(c["lon"], c["lat"], w, h)
            if px < -20 or px > w + 20 or py < -20 or py > h + 20:
                continue
            hl = self.map_highlights.get(code)
            in_region = (reg_filter == "ALL" or c["region"] == reg_filter)
            if hl == "ok":
                fill, outline, r = C["ok"], "#ffffff", r_base + 3.0
            elif hl == "wrong":
                fill, outline, r = C["bad"], "#ffffff", r_base + 2.5
            elif hl == "hint":
                fill, outline, r = C["gold"], "#ffffff", r_base + 3.0
            elif code == self.map_hover_code:
                fill, outline, r = "#c084fc", "#ffffff", r_base + 2.0
            else:
                fill = (C["map_dot_small"] if c.get("small") else C["map_dot"]) if in_region else "#32285c"
                outline = C["bg_deep"]
                r = r_base * (0.85 if c.get("small") else 1.0)
            cv.create_oval(px - r, py - r, px + r, py + r, fill=fill, outline=outline, width=1.2)
            if hl in ("ok", "wrong", "hint"):
                cv.create_text(px, py - r - 10, text=c["name"], fill="#ffffff", font=("Helvetica", 10, "bold"))

    def _nearest_country(self, x: float, y: float) -> Optional[Dict[str, Any]]:
        w = max(400, self.map_canvas.winfo_width())
        h = max(300, self.map_canvas.winfo_height())
        best = None
        best_dist = 18.0
        for c in self.all_countries:
            px, py = self._lonlat_to_xy(c["lon"], c["lat"], w, h)
            d = math.hypot(px - x, py - y)
            if d < best_dist:
                best_dist = d
                best = c
        return best

    def _zoom_map(self, factor: float) -> None:
        self.map_zoom = max(1.0, min(10.0, self.map_zoom * factor))
        if self.map_zoom <= 1.01:
            self.map_pan_x = 0.0
            self.map_pan_y = 0.0
        self._draw_map()

    def _reset_map_view(self) -> None:
        self.map_zoom = 1.0
        self.map_pan_x = 0.0
        self.map_pan_y = 0.0
        self._draw_map()

    def _focus_map_country(self, country: Dict[str, Any]) -> None:
        w = max(400, self.map_canvas.winfo_width())
        h = max(300, self.map_canvas.winfo_height())
        self.map_zoom = 4.2 if country.get("small") else 2.8
        bx = (country["lon"] + 180.0) / 360.0 * w
        by = (90.0 - country["lat"]) / 180.0 * h
        self.map_pan_x = -(bx - w / 2.0) * self.map_zoom
        self.map_pan_y = -(by - h / 2.0) * self.map_zoom
        self._draw_map()

    def _on_map_wheel(self, event: Any) -> None:
        self._zoom_map(1.18 if event.delta > 0 else 0.85)

    def _on_map_press(self, event: Any) -> None:
        self._drag_last = (event.x, event.y)
        self._drag_moved = False

    def _on_map_drag(self, event: Any) -> None:
        if not self._drag_last:
            return
        dx = event.x - self._drag_last[0]
        dy = event.y - self._drag_last[1]
        if abs(dx) > 3 or abs(dy) > 3:
            self._drag_moved = True
        self._drag_last = (event.x, event.y)
        self.map_pan_x += dx
        self.map_pan_y += dy
        self._draw_map()

    def _on_map_hover(self, event: Any) -> None:
        hit = self._nearest_country(event.x, event.y)
        new_code = hit["code"] if hit else None
        if new_code != self.map_hover_code:
            self.map_hover_code = new_code
            self._draw_map()

    def _on_map_release(self, event: Any) -> None:
        self._drag_last = None
        if self._drag_moved or self.answered:
            return
        if not self.current_question or not self.current_question.get("country"):
            return
        hit = self._nearest_country(event.x, event.y)
        if not hit:
            return
        target = self.current_question["country"]
        res = self.api.submit_answer(
            "map",
            target["code"],
            clicked_code=hit["code"],
            used_hint=self.map_used_hint,
        )
        is_ok = bool(res.get("isOk"))
        if is_ok:
            self.map_highlights[target["code"]] = "ok"
        else:
            self.map_highlights[hit["code"]] = "wrong"
            self.map_highlights[target["code"]] = "ok"
            self._focus_map_country(target)
            self.show_toast(f"Вы нажали: {hit['name']}")
        self._draw_map()
        self._show_map_feedback(res)

    def _render_map_question(self, q: Dict[str, Any]) -> None:
        self.map_highlights.clear()
        self._reset_map_view()
        self._render_badges(self.map_badges_frame, q.get("counts", {}))
        for w in self.map_feedback_frame.winfo_children():
            w.destroy()

        if q.get("done") or not q.get("country"):
            self.map_target_lbl.configure(text="На сегодня пройдено!")
            self.map_meta_lbl.configure(text="")
            self._btn(
                self.map_feedback_frame,
                "Перейти в свободную тренировку",
                lambda: self._save_settings_patch(sessionMode="free"),
                primary=True,
            ).pack()
            return

        c = q["country"]
        card = q["card"]
        other = q.get("otherDecks", [])
        other_txt = f" · Уже пройдено: {', '.join(other)}" if other else ""
        self.map_target_lbl.configure(text=c["name"])
        self.map_meta_lbl.configure(text=f"{c['region']} · Интервал: {card['interval']} дн · Ease: {card['ease']}{other_txt}")
        if self.settings.get("voice"):
            speak_ru_async(c["name"])
        self._draw_map()

    def _show_map_feedback(self, res: Dict[str, Any]) -> None:
        self.answered = True
        self.last_correct = bool(res.get("isOk"))
        self.streak = res.get("streak", self.streak)
        self.streak_lbl.configure(text=f"Серия: {self.streak}")
        self._render_badges(self.map_badges_frame, res.get("counts", {}))
        self._schedule_cloud_push()

        for w in self.map_feedback_frame.winfo_children():
            w.destroy()

        c = res["country"]
        is_ok = self.last_correct
        bg = C["ok_bg"] if is_ok else C["bad_bg"]
        fg = C["ok"] if is_ok else C["bad"]
        headline = ("Верно (с подсказкой)" if res.get("usedHint") else "Верно!") if is_ok else "Неверно"
        nxt = res.get("nextLabel", "")

        bar = tk.Frame(self.map_feedback_frame, bg=bg, padx=14, pady=10, highlightbackground=fg, highlightthickness=1)
        bar.pack(fill="x")
        left = tk.Frame(bar, bg=bg)
        left.pack(side="left")
        tk.Label(left, text=f"{headline} · Повтор через: {nxt}", bg=bg, fg=fg, font=("Helvetica", 12, "bold")).pack(anchor="w")
        tk.Label(
            left,
            text=f"{c['name']} — столица: {c['capital']} ({c['region']})",
            bg=bg,
            fg=C["text"],
            font=("Helvetica", 10),
        ).pack(anchor="w")

        self._btn(bar, "Следующая страна →", self._load_question, primary=True, padx=16, pady=7, font_size=11).pack(side="right")

    def _on_map_speak(self) -> None:
        if self.current_question and self.current_question.get("country"):
            speak_ru_async(self.current_question["country"]["name"])

    def _on_map_hint(self) -> None:
        if self.answered or not self.current_question or not self.current_question.get("country"):
            return
        self.map_used_hint = True
        c = self.current_question["country"]
        self.map_highlights[c["code"]] = "hint"
        self._focus_map_country(c)
        self.show_toast(f"Подсказка: регион — {c['region']}")

    def _on_map_give_up(self) -> None:
        if self.answered or not self.current_question or not self.current_question.get("country"):
            return
        c = self.current_question["country"]
        res = self.api.submit_answer("map", c["code"], give_up=True)
        self.map_highlights[c["code"]] = "ok"
        self._focus_map_country(c)
        self._show_map_feedback(res)

    # ------------------------------------------------------------------
    # Stats & Reference
    # ------------------------------------------------------------------
    def _refresh_stats(self) -> None:
        st = self.api.get_stats()
        for w in self.stats_tiles_frame.winfo_children():
            w.destroy()

        tiles = [
            ("Всего карточек (SRS)", str(st["totalCards"]), C["text"]),
            ("Освоено (≥ 21 дн.)", str(st["mastered"]), C["ok"]),
            ("К повтору сегодня", str(st["dueToday"]), C["warn"]),
            ("Новые", str(st["newCards"]), C["cyan"]),
            ("Точность", f"{st['accuracy']}%", C["primary"]),
            ("Текущая серия", str(st["streak"]), C["gold"]),
        ]
        for idx, (lbl, val, col) in enumerate(tiles):
            r, c = divmod(idx, 3)
            card = tk.Frame(
                self.stats_tiles_frame, bg=C["elev"], padx=14, pady=12, highlightbackground=C["border"], highlightthickness=1
            )
            card.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            self.stats_tiles_frame.grid_columnconfigure(c, weight=1)
            tk.Label(card, text=lbl, bg=C["elev"], fg=C["muted"], font=("Helvetica", 10)).pack(anchor="w")
            tk.Label(card, text=val, bg=C["elev"], fg=col, font=("Helvetica", 22, "bold")).pack(anchor="w", pady=(4, 0))

        # 7-day bar chart
        self.update_idletasks()
        cv = self.forecast_canvas
        cv.delete("all")
        w = max(500, cv.winfo_width())
        h = max(145, cv.winfo_height())
        forecast = st.get("forecast", [])
        max_c = max([1] + [d["count"] for d in forecast])
        slot_w = w / max(1, len(forecast))
        for i, d in enumerate(forecast):
            cx = slot_w * i + slot_w / 2.0
            bar_h = max(6, int((d["count"] / max_c) * (h - 56)))
            bw = min(44, slot_w * 0.45)
            y1 = h - 28
            y0 = y1 - bar_h
            cv.create_rectangle(cx - bw / 2, y0, cx + bw / 2, y1, fill=C["primary"], outline=C["primary_dark"], width=1)
            cv.create_text(cx, y0 - 10, text=str(d["count"]), fill=C["text"], font=("Helvetica", 10, "bold"))
            cv.create_text(cx, h - 12, text=d["label"], fill=C["muted"], font=("Helvetica", 10))

        # Breakdown table
        for item in self.deck_tree.get_children():
            self.deck_tree.delete(item)
        for row in st.get("breakdown", []):
            self.deck_tree.insert("", "end", values=(row["name"], row["new"], row["learning"], row["due"], row["mastered"]))

    def _refresh_ref(self) -> None:
        rev = {v: k for k, v in REGIONS}
        reg = rev.get(self.ref_region_var.get(), "ALL")
        q = self.ref_search_var.get().strip()
        rows = self.api.get_countries(region=reg, q=q)
        for item in self.ref_tree.get_children():
            self.ref_tree.delete(item)
        for c in rows:
            srs = c.get("srs", {})
            s_cap = srs.get("capital", {}).get("interval", 0)
            s_flg = srs.get("flag", {}).get("interval", 0)
            s_map = srs.get("map", {}).get("interval", 0)
            self.ref_tree.insert(
                "",
                "end",
                values=(c["code"].upper(), c["name"], c["capital"], c["region"], f"{s_cap}д / {s_flg}д / {s_map}д"),
            )

    # ------------------------------------------------------------------
    # Keyboard Shortcuts
    # ------------------------------------------------------------------
    def _bind_shortcuts(self) -> None:
        self.bind("<Key>", self._on_key)

    def _on_key(self, event: Any) -> None:
        if isinstance(self.focus_get(), (tk.Entry, ttk.Combobox)):
            return
        if self.active_tab in ("capital", "flag"):
            if not self.answered and self.settings.get("inputMode") == "choice":
                if event.char in ("1", "2", "3", "4"):
                    idx = int(event.char) - 1
                    if 0 <= idx < len(self.choice_buttons):
                        self._submit_choice(self.choice_buttons[idx][0])
            elif self.answered:
                if event.char in ("1", "2", "3", "4"):
                    self._rate_current(int(event.char))
                elif event.keysym == "Return":
                    self._rate_current(3 if self.last_correct else 1)
        elif self.active_tab == "map" and self.answered:
            if event.keysym in ("Return", "space"):
                self._load_question()

    # ------------------------------------------------------------------
    # Modals: Storage & Firebase Account
    # ------------------------------------------------------------------
    def open_storage_modal(self) -> None:
        win = tk.Toplevel(self)
        win.title("Память (.geomaster) и Приложение")
        win.configure(bg=C["panel"])
        win.geometry("540x360")
        win.transient(self)

        st = self.api.get_state()
        tk.Label(win, text="Память (.geomaster) и экспорт", bg=C["panel"], fg=C["text"], font=("Helvetica", 15, "bold")).pack(anchor="w", padx=18, pady=(16, 6))
        tk.Label(
            win,
            text=f"Файл памяти C++ сервера: {st.get('savePath', 'progress.geomaster')}\nПрогресс сохраняется автоматически после каждого ответа.",
            bg=C["panel"],
            fg=C["muted"],
            justify="left",
            wraplength=500,
            font=("Helvetica", 10),
        ).pack(anchor="w", padx=18, pady=(0, 14))

        def do_export_gm() -> None:
            path = filedialog.asksaveasfilename(defaultextension=".geomaster", initialfile="progress.geomaster")
            if not path:
                return
            with open(path, "wb") as f:
                f.write(self.api.export_geomaster())
            self.show_toast("Файл progress.geomaster сохранён")

        def do_import_gm() -> None:
            path = filedialog.askopenfilename(filetypes=[("GeoMaster", "*.geomaster *.json")])
            if not path:
                return
            try:
                with open(path, "r", encoding="utf-8") as f:
                    obj = json.load(f)
                self.api.import_geomaster(obj, uid=self.cloud.uid or "")
                self._schedule_cloud_push(immediate=True)
                self._boot()
                self.show_toast("Прогресс загружен!")
                win.destroy()
            except Exception as ex:
                messagebox.showerror("Ошибка импорта", str(ex))

        def do_export_anki() -> None:
            path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="GeoMaster_Anki_AllCountries.csv")
            if not path:
                return
            with open(path, "wb") as f:
                f.write(self.api.export_anki_csv())
            self.show_toast("Anki CSV сохранён (2 поля: Front, Back)")

        def do_reset() -> None:
            if not messagebox.askyesno("Сброс прогресса", "Точно сбросить весь прогресс и интервалы повторения?"):
                return
            self.api.reset_progress(uid=self.cloud.uid or "")
            self._schedule_cloud_push(immediate=True)
            self._boot()
            self.show_toast("Прогресс сброшен")
            win.destroy()

        row1 = tk.Frame(win, bg=C["panel"])
        row1.pack(fill="x", padx=18, pady=6)
        self._btn(row1, "Скачать progress.geomaster", do_export_gm, primary=True).pack(side="left", padx=(0, 8))
        self._btn(row1, "Загрузить progress.geomaster", do_import_gm).pack(side="left")

        row2 = tk.Frame(win, bg=C["panel"])
        row2.pack(fill="x", padx=18, pady=6)
        self._btn(row2, "Экспорт в Anki (.csv)", do_export_anki).pack(side="left", padx=(0, 8))
        self._btn(row2, "Сбросить весь прогресс", do_reset, danger=True).pack(side="left")

    def open_account_modal(self) -> None:
        win = tk.Toplevel(self)
        win.title("Личный кабинет и синхронизация (Firebase)")
        win.configure(bg=C["panel"])
        win.geometry("480x360")
        win.transient(self)

        tk.Label(win, text="Личный кабинет (geomaster-f790d)", bg=C["panel"], fg=C["text"], font=("Helvetica", 15, "bold")).pack(anchor="w", padx=18, pady=(16, 8))

        msg_lbl = tk.Label(win, text="", bg=C["panel"], fg=C["cyan"], font=("Helvetica", 10), wraplength=440, justify="left")

        if self.cloud.is_logged_in:
            tk.Label(
                win,
                text=f"Вы вошли как: {self.cloud.email}\nСинхронизация с Cloud Firestore активна и совместима с веб- и Android-версией.",
                bg=C["panel"],
                fg=C["muted"],
                justify="left",
                wraplength=440,
                font=("Helvetica", 10),
            ).pack(anchor="w", padx=18, pady=(0, 14))

            def do_sync_now() -> None:
                msg_lbl.configure(text="Синхронизация...", fg=C["cyan"])

                def _w() -> None:
                    try:
                        remote = self.cloud.pull_remote_state()
                        merged = self.api.sync_merge(remote, self.cloud.uid or "")
                        self.cloud.push_state(merged)
                        self.after(0, lambda: (
                            self._set_sync_badge("online", "● Облако ✓"),
                            self._boot(),
                            msg_lbl.configure(text="Готово! Прогресс объединён и синхронизирован.", fg=C["ok"]),
                        ))
                    except Exception as ex:
                        self.after(0, lambda: msg_lbl.configure(text=f"Ошибка: {ex}", fg=C["bad"]))

                threading.Thread(target=_w, daemon=True).start()

            def do_sign_out() -> None:
                self.cloud.sign_out()
                self.account_btn.configure(text="Кабинет")
                self._set_sync_badge("offline", "● Локально")
                self.show_toast("Вы вышли из аккаунта")
                win.destroy()

            btns = tk.Frame(win, bg=C["panel"])
            btns.pack(fill="x", padx=18, pady=6)
            self._btn(btns, "Синхронизировать сейчас", do_sync_now, primary=True).pack(side="left", padx=(0, 8))
            self._btn(btns, "Выйти", do_sign_out, danger=True).pack(side="left")
            msg_lbl.pack(anchor="w", padx=18, pady=(10, 0))
            return

        tk.Label(win, text="Email", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(anchor="w", padx=18)
        email_var = tk.StringVar()
        tk.Entry(win, textvariable=email_var, bg=C["input"], fg=C["text"], insertbackground=C["text"], relief="flat", highlightthickness=1, highlightbackground=C["border"], font=("Helvetica", 11)).pack(fill="x", padx=18, pady=(2, 10), ipady=5)

        tk.Label(win, text="Пароль (от 6 символов)", bg=C["panel"], fg=C["muted"], font=("Helvetica", 10)).pack(anchor="w", padx=18)
        pass_var = tk.StringVar()
        tk.Entry(win, textvariable=pass_var, show="•", bg=C["input"], fg=C["text"], insertbackground=C["text"], relief="flat", highlightthickness=1, highlightbackground=C["border"], font=("Helvetica", 11)).pack(fill="x", padx=18, pady=(2, 14), ipady=5)

        def run_auth(action: str) -> None:
            em = email_var.get().strip()
            pw = pass_var.get()
            if not em or (action != "reset" and len(pw) < 6):
                msg_lbl.configure(text="Введите email и пароль (от 6 символов).", fg=C["bad"])
                return
            msg_lbl.configure(text="Подключение к Firebase...", fg=C["cyan"])

            def _w() -> None:
                try:
                    if action == "signin":
                        self.cloud.sign_in(em, pw)
                    elif action == "signup":
                        self.cloud.sign_up(em, pw)
                    else:
                        self.cloud.reset_password(em)
                        self.after(0, lambda: msg_lbl.configure(text=f"Письмо для сброса отправлено на {em}", fg=C["ok"]))
                        return

                    remote = self.cloud.pull_remote_state()
                    merged = self.api.sync_merge(remote, self.cloud.uid or "")
                    self.cloud.push_state(merged)

                    short_name = em.split("@")[0][:12]
                    self.after(0, lambda: (
                        self.account_btn.configure(text=short_name),
                        self._set_sync_badge("online", "● Облако ✓"),
                        self._boot(),
                        self.show_toast("Вход выполнен и данные синхронизированы"),
                        win.destroy(),
                    ))
                except Exception as ex:
                    self.after(0, lambda err=str(ex): msg_lbl.configure(text=err, fg=C["bad"]))

            threading.Thread(target=_w, daemon=True).start()

        btns = tk.Frame(win, bg=C["panel"])
        btns.pack(fill="x", padx=18, pady=4)
        self._btn(btns, "Войти", lambda: run_auth("signin"), primary=True).pack(side="left", padx=(0, 6))
        self._btn(btns, "Создать аккаунт", lambda: run_auth("signup")).pack(side="left", padx=(0, 6))
        self._btn(btns, "Сброс пароля", lambda: run_auth("reset")).pack(side="left")
        msg_lbl.pack(anchor="w", padx=18, pady=(10, 0))


    # ------------------------------------------------------------------
    # Updates & C++ Rebuild Modal
    # ------------------------------------------------------------------
    def _refresh_update_btn(self, info: Dict[str, Any]) -> None:
        self.update_info = info
        if info.get("updateAvailable"):
            cnt = info.get("behindCount", 1)
            self.update_btn.configure(
                text=f"Обновление (+{cnt})",
                bg=C["gold_bg"],
                fg=C["gold"],
                highlightbackground=C["gold"],
            )
        else:
            self.update_btn.configure(
                text="Обновления",
                bg=C["elev"],
                fg=C["text"],
                highlightbackground=C["border"],
            )

    def _check_updates_bg(self, silent: bool = True, callback: Any = None) -> None:
        def _worker() -> None:
            info = updater.check_for_updates(ROOT_DIR, fetch=True)

            def _done() -> None:
                self._refresh_update_btn(info)
                if info.get("updateAvailable"):
                    self.show_toast(f"Доступно обновление (+{info.get('behindCount', 1)} комм.)")
                elif not silent:
                    self.show_toast(info.get("message") or "Проверка обновлений завершена")
                if callback:
                    callback(info)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _trigger_managed_restart(self, code: int) -> None:
        self.exit_code = code
        self.destroy()

    def open_updates_modal(self) -> None:
        win = tk.Toplevel(self)
        win.title("Обновления и сборка (Git + C++)")
        win.configure(bg=C["panel"])
        win.geometry("580x470")
        win.transient(self)

        managed = os.environ.get("GEOMASTER_MANAGED") == "1"

        tk.Label(
            win,
            text="Обновления с GitHub и пересборка C++",
            bg=C["panel"],
            fg=C["text"],
            font=("Helvetica", 15, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 10))

        # Git box
        git_box = tk.Frame(win, bg=C["input"], padx=14, pady=12, highlightbackground=C["border"], highlightthickness=1)
        git_box.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(git_box, text="Репозиторий Git", bg=C["input"], fg=C["text"], font=("Helvetica", 11, "bold")).pack(anchor="w")
        git_status_lbl = tk.Label(
            git_box,
            text="Нажмите «Проверить обновления» или дождитесь автопроверки...",
            bg=C["input"],
            fg=C["muted"],
            justify="left",
            wraplength=510,
            font=("Helvetica", 10),
        )
        git_status_lbl.pack(anchor="w", pady=(4, 6))

        commits_lbl = tk.Label(
            git_box,
            text="",
            bg=C["input"],
            fg=C["gold"],
            justify="left",
            wraplength=510,
            font=("Helvetica", 10),
        )
        commits_lbl.pack(anchor="w")

        # C++ backend box
        cpp_box = tk.Frame(win, bg=C["input"], padx=14, pady=12, highlightbackground=C["border"], highlightthickness=1)
        cpp_box.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(cpp_box, text="C++17 Back-end", bg=C["input"], fg=C["text"], font=("Helvetica", 11, "bold")).pack(anchor="w")
        cpp_status_lbl = tk.Label(
            cpp_box,
            text="",
            bg=C["input"],
            fg=C["muted"],
            justify="left",
            wraplength=510,
            font=("Helvetica", 10),
        )
        cpp_status_lbl.pack(anchor="w", pady=(4, 0))

        action_msg = tk.Label(
            win,
            text="",
            bg=C["panel"],
            fg=C["cyan"],
            justify="left",
            wraplength=540,
            font=("Helvetica", 10, "bold"),
        )
        action_msg.pack(anchor="w", padx=18, pady=(4, 8))

        def render_statuses(info: Optional[Dict[str, Any]] = None) -> None:
            if not win.winfo_exists():
                return
            bstat = updater.get_backend_status(ROOT_DIR)
            cpp_text = (
                f"Компилятор: {bstat['compiler']}  ·  Хэш исходников: {bstat['sourceHash']}\n"
                f"Состояние: {'Требуется пересборка (' + bstat['reason'] + ')' if bstat['needsRebuild'] else bstat['reason']}"
            )
            cpp_status_lbl.configure(text=cpp_text, fg=C["warn"] if bstat["needsRebuild"] else C["ok"])

            if info is None:
                info = self.update_info
            if info is None:
                git_status_lbl.configure(text="Проверяем обновления...", fg=C["cyan"])
                commits_lbl.configure(text="")
                return

            if info.get("error"):
                git_status_lbl.configure(text=info["error"], fg=C["warn"])
                commits_lbl.configure(text="")
                return

            branch = info.get("branch", "main")
            loc = info.get("localCommit", "—")
            rem = info.get("remoteCommit", "—")
            if info.get("updateAvailable"):
                git_status_lbl.configure(
                    text=f"Ветка: {branch}  ·  Локально: {loc} → Удалённо: {rem}\n{info['message']}",
                    fg=C["ok"],
                )
                commits = info.get("commits", [])
                commits_lbl.configure(text="Новые коммиты:\n" + "\n".join(f"• {c}" for c in commits[:6]))
            else:
                git_status_lbl.configure(
                    text=f"Ветка: {branch}  ·  Коммит: {loc}\n{info['message']}",
                    fg=C["text"],
                )
                commits_lbl.configure(text="")

        def on_check_click() -> None:
            action_msg.configure(text="Связываемся с GitHub (git fetch)...", fg=C["cyan"])
            self._check_updates_bg(
                silent=False,
                callback=lambda inf: (
                    render_statuses(inf),
                    action_msg.configure(
                        text=inf.get("message", ""),
                        fg=C["ok"] if inf.get("updateAvailable") else (C["warn"] if inf.get("error") else C["muted"]),
                    ) if win.winfo_exists() else None,
                ),
            )

        def on_update_click() -> None:
            if managed:
                if self.update_info and self.update_info.get("hasLocalChanges"):
                    messagebox.showwarning(
                        "Локальные изменения",
                        "В отслеживаемых файлах Git есть незакоммиченные правки.\n"
                        "Выполните `git stash` или откатите их перед автообновлением.",
                        parent=win,
                    )
                    return
                win.destroy()
                self._trigger_managed_restart(updater.EXIT_UPDATE_AND_RESTART)
                return

            action_msg.configure(text="Скачиваем обновления (git pull)...", fg=C["cyan"])

            def _w() -> None:
                res = updater.apply_git_update(ROOT_DIR)
                if res["ok"] and res["updated"] and res["backendChanged"]:
                    ok_b, b_msg = updater.build_backend(ROOT_DIR, force=True)
                    final_msg = f"{res['message']}\n{b_msg}\nПерезапустите приложение."
                    color = C["ok"] if ok_b else C["bad"]
                else:
                    final_msg = res["message"] + ("\nПерезапустите приложение." if res.get("updated") else "")
                    color = C["ok"] if res["ok"] else C["bad"]

                def _ui() -> None:
                    if win.winfo_exists():
                        action_msg.configure(text=final_msg, fg=color)
                        render_statuses(updater.check_for_updates(ROOT_DIR, fetch=False))

                self.after(0, _ui)

            threading.Thread(target=_w, daemon=True).start()

        def on_rebuild_click() -> None:
            if managed:
                win.destroy()
                self._trigger_managed_restart(updater.EXIT_REBUILD_AND_RESTART)
                return

            action_msg.configure(text="Пересобираем C++17 бэкенд...", fg=C["cyan"])

            def _w() -> None:
                ok_b, b_msg = updater.build_backend(ROOT_DIR, force=True)
                self.after(
                    0,
                    lambda: (
                        action_msg.configure(text=b_msg, fg=C["ok"] if ok_b else C["bad"]),
                        render_statuses(),
                    ) if win.winfo_exists() else None,
                )

            threading.Thread(target=_w, daemon=True).start()

        btn_row = tk.Frame(win, bg=C["panel"])
        btn_row.pack(fill="x", padx=18, pady=(6, 12))
        self._btn(btn_row, "Проверить обновления", on_check_click, padx=12, pady=6, font_size=10).pack(side="left", padx=(0, 6))
        self._btn(
            btn_row,
            "Обновить и перезапустить" if managed else "Скачать обновление",
            on_update_click,
            primary=True,
            padx=12,
            pady=6,
            font_size=10,
        ).pack(side="left", padx=(0, 6))
        self._btn(btn_row, "Пересобрать C++", on_rebuild_click, padx=12, pady=6, font_size=10).pack(side="left")

        render_statuses()
        if self.update_info is None:
            on_check_click()


def main() -> None:
    api_url = os.environ.get("GEOMASTER_API_URL", "http://127.0.0.1:8080")
    app = GeoMasterApp(api_url=api_url)
    app.mainloop()
    sys.exit(app.exit_code)


if __name__ == "__main__":
    main()
