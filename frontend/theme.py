"""
Multi-theme design system for GeoMaster PySide6 UI (zero emojis):
1. geopulse  — GeoPulse Arena Pro (#09061a, #1b1342, #7be82e, #fbbf24)
2. nordic    — Nordic Cartographer (macOS / Linear minimalist dark: #0b0f19, #111827, #38bdf8)
3. editorial — Editorial Atlas (warm alabaster & maritime navy: #f7f5f0, #ffffff, #14213d, #d97706)
"""

from __future__ import annotations

from typing import Dict

THEMES: Dict[str, Dict[str, str]] = {
    "lavender": {
        "label": "Lavender Air",
        "bg": "#eef0fb",
        "surface": "#ffffff",
        "surface_alt": "#f4f5fc",
        "surface_hover": "#e9ecfa",
        "border": "#dcdff5",
        "border_strong": "#c4c9f0",
        "text": "#1e1b4b",
        "text_muted": "#7c82a1",
        "primary": "#7c4dff",
        "primary_hover": "#6a3de8",
        "primary_text": "#ffffff",
        "primary_soft": "#ede9fe",
        "emerald": "#10b981",
        "emerald_soft": "#ecfdf5",
        "emerald_border": "#a7f3d0",
        "amber": "#f59e0b",
        "amber_soft": "#fffbeb",
        "amber_border": "#fde68a",
        "rose": "#f43f5e",
        "rose_soft": "#fff1f2",
        "rose_border": "#fecdd3",
        "violet": "#7c4dff",
        "ocean_top": "#e4e8fb",
        "ocean_bottom": "#d8dff8",
        "land": "#ffffff",
        "land_border": "#c7cef2",
        "land_hover": "#c4b5fd",
        "land_correct": "#10b981",
        "land_wrong": "#f43f5e",
        "land_hint": "#f59e0b",
    },
    "geopulse": {
        "label": "GeoPulse Pro",
        "bg": "#09061a",
        "surface": "#161036",
        "surface_alt": "#221952",
        "surface_hover": "#2f236e",
        "border": "#2d2266",
        "border_strong": "#4c3b9e",
        "text": "#f8fafc",
        "text_muted": "#a5b4fc",
        "primary": "#7be82e",
        "primary_hover": "#65cc20",
        "primary_text": "#09061a",
        "primary_soft": "#19331a",
        "emerald": "#7be82e",
        "emerald_soft": "#19331a",
        "emerald_border": "#3f7a24",
        "amber": "#fbbf24",
        "amber_soft": "#3b2a0a",
        "amber_border": "#78530e",
        "rose": "#fb7185",
        "rose_soft": "#451226",
        "rose_border": "#881337",
        "violet": "#c084fc",
        "ocean_top": "#070414",
        "ocean_bottom": "#120c2e",
        "land": "#241a54",
        "land_border": "#4c3b9e",
        "land_hover": "#3e2e8a",
        "land_correct": "#7be82e",
        "land_wrong": "#fb7185",
        "land_hint": "#fbbf24",
    },
    "nordic": {
        "label": "Nordic Dark",
        "bg": "#0b0f19",
        "surface": "#111827",
        "surface_alt": "#1f2937",
        "surface_hover": "#374151",
        "border": "#1f2937",
        "border_strong": "#374151",
        "text": "#f9fafb",
        "text_muted": "#9ca3af",
        "primary": "#38bdf8",
        "primary_hover": "#0ea5e9",
        "primary_text": "#0b0f19",
        "primary_soft": "#0c4a6e",
        "emerald": "#34d399",
        "emerald_soft": "#064e3b",
        "emerald_border": "#065f46",
        "amber": "#fbbf24",
        "amber_soft": "#451a03",
        "amber_border": "#78350f",
        "rose": "#fb7185",
        "rose_soft": "#4c0519",
        "rose_border": "#881337",
        "violet": "#a78bfa",
        "ocean_top": "#070b14",
        "ocean_bottom": "#0f172a",
        "land": "#1e293b",
        "land_border": "#475569",
        "land_hover": "#0369a1",
        "land_correct": "#10b981",
        "land_wrong": "#f43f5e",
        "land_hint": "#f59e0b",
    },
    "editorial": {
        "label": "Editorial Atlas",
        "bg": "#f7f5f0",
        "surface": "#ffffff",
        "surface_alt": "#efeae0",
        "surface_hover": "#e5dec9",
        "border": "#e2dac8",
        "border_strong": "#c9bda3",
        "text": "#14213d",
        "text_muted": "#64748b",
        "primary": "#14213d",
        "primary_hover": "#1e3a5f",
        "primary_text": "#ffffff",
        "primary_soft": "#e8eef7",
        "emerald": "#059669",
        "emerald_soft": "#ecfdf5",
        "emerald_border": "#a7f3d0",
        "amber": "#b45309",
        "amber_soft": "#fffbeb",
        "amber_border": "#fde68a",
        "rose": "#be123c",
        "rose_soft": "#fff1f2",
        "rose_border": "#fecdd3",
        "violet": "#6d28d9",
        "ocean_top": "#e0ecf8",
        "ocean_bottom": "#cde0f5",
        "land": "#f3efe6",
        "land_border": "#94a3b8",
        "land_hover": "#fde68a",
        "land_correct": "#059669",
        "land_wrong": "#e11d48",
        "land_hint": "#d97706",
    },
}

THEME_ORDER = ["geopulse", "nordic", "editorial"]

# Backward-compat aliases
DARK_PALETTE = THEMES["geopulse"]
LIGHT_PALETTE = THEMES["editorial"]


def get_palette(theme_key: str) -> Dict[str, str]:
    return THEMES.get(theme_key, THEMES["geopulse"])


def build_qss(theme_key: str) -> str:
    p = get_palette(theme_key)
    return f"""
    QMainWindow, QDialog {{
        background-color: {p['bg']};
        color: {p['text']};
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
    }}
    QWidget {{
        color: {p['text']};
        font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
    }}
    QFrame#HeaderBar {{
        background-color: {p['surface']};
        border-bottom: 1px solid {p['border']};
    }}
    QFrame#FilterBar {{
        background-color: {p['bg']};
        border-bottom: 1px solid {p['border']};
    }}
    QFrame#Card {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 16px;
    }}
    QFrame#NavPillContainer, QFrame#ToggleContainer {{
        background-color: {p['bg']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}
    QPushButton {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 1px solid {p['border']};
        border-radius: 10px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {p['surface_hover']};
        border-color: {p['border_strong']};
    }}
    QPushButton#NavTab {{
        background-color: transparent;
        border: none;
        border-radius: 9px;
        padding: 7px 15px;
        color: {p['text_muted']};
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#NavTab:hover {{
        color: {p['text']};
        background-color: {p['surface_alt']};
    }}
    QPushButton#NavTab[active="true"] {{
        background-color: {p['primary']};
        color: {p['primary_text']};
    }}
    QPushButton#FilterPill {{
        background-color: {p['surface']};
        color: {p['text_muted']};
        border: 1px solid {p['border']};
        border-radius: 9px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#FilterPill:hover {{
        color: {p['text']};
        border-color: {p['border_strong']};
    }}
    QPushButton#FilterPill[active="true"] {{
        background-color: {p['primary']};
        color: {p['primary_text']};
        border-color: {p['primary']};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {p['primary']};
        color: {p['primary_text']};
        border: none;
        border-radius: 10px;
        padding: 10px 18px;
        font-size: 14px;
        font-weight: 800;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {p['primary_hover']};
    }}
    QPushButton#ChoiceBtn {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 2px solid {p['border']};
        border-radius: 12px;
        padding: 15px 18px;
        font-size: 15px;
        font-weight: 600;
        text-align: left;
    }}
    QPushButton#ChoiceBtn:hover {{
        border-color: {p['primary']};
        background-color: {p['surface_hover']};
    }}
    QPushButton#ChoiceBtn[state="correct"] {{
        background-color: {p['emerald_soft']};
        border-color: {p['emerald']};
        color: {p['emerald']};
    }}
    QPushButton#ChoiceBtn[state="wrong"] {{
        background-color: {p['rose_soft']};
        border-color: {p['rose']};
        color: {p['rose']};
    }}
    QPushButton#SavePill {{
        background-color: {p['emerald_soft']};
        color: {p['emerald']};
        border: 1px solid {p['emerald_border']};
        border-radius: 10px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#UpdatePill[hasUpdate="true"] {{
        background-color: {p['amber_soft']};
        color: {p['amber']};
        border: 1px solid {p['amber_border']};
    }}
    QPushButton#HintBtn {{
        background-color: {p['amber_soft']};
        color: {p['amber']};
        border: 1px solid {p['amber_border']};
        border-radius: 10px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn1 {{
        background-color: {p['rose_soft']};
        color: {p['rose']};
        border: 1px solid {p['rose_border']};
        border-radius: 10px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn2 {{
        background-color: {p['amber_soft']};
        color: {p['amber']};
        border: 1px solid {p['amber_border']};
        border-radius: 10px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn3 {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 10px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn4 {{
        background-color: {p['emerald_soft']};
        color: {p['emerald']};
        border: 1px solid {p['emerald_border']};
        border-radius: 10px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QLineEdit {{
        background-color: {p['bg']};
        color: {p['text']};
        border: 2px solid {p['border']};
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 14px;
    }}
    QLineEdit:focus {{
        border-color: {p['primary']};
    }}
    QProgressBar {{
        background-color: {p['surface_alt']};
        border: none;
        border-radius: 4px;
        height: 8px;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {p['primary']}, stop:1 {p['amber']});
        border-radius: 4px;
    }}
    QTableWidget {{
        background-color: {p['surface']};
        alternate-background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 12px;
        gridline-color: {p['border']};
        font-size: 13px;
    }}
    QHeaderView::section {{
        background-color: {p['bg']};
        color: {p['text_muted']};
        border: none;
        border-bottom: 1px solid {p['border']};
        padding: 8px 10px;
        font-weight: 700;
        font-size: 12px;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 12px;
        background-color: {p['surface']};
        padding: 8px;
    }}
    QTabBar::tab {{
        background-color: {p['bg']};
        color: {p['text_muted']};
        padding: 8px 16px;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        margin-right: 4px;
        font-weight: 700;
    }}
    QTabBar::tab:selected {{
        background-color: {p['primary']};
        color: {p['primary_text']};
    }}
    """
