"""
Light & Dark themes for GeoMaster PySide6 UI, faithfully matching the Tailwind
Slate / Sky / Emerald / Amber / Violet palette of the Electron HTML interface.
"""

from __future__ import annotations

LIGHT_PALETTE = {
    "bg": "#f8fafc",
    "surface": "#ffffff",
    "surface_alt": "#f1f5f9",
    "surface_hover": "#e2e8f0",
    "border": "#e2e8f0",
    "border_strong": "#cbd5e1",
    "text": "#0f172a",
    "text_muted": "#64748b",
    "primary": "#0284c7",
    "primary_hover": "#0369a1",
    "primary_soft": "#e0f2fe",
    "emerald": "#059669",
    "emerald_soft": "#ecfdf5",
    "emerald_border": "#a7f3d0",
    "amber": "#d97706",
    "amber_soft": "#fffbeb",
    "amber_border": "#fde68a",
    "rose": "#e11d48",
    "rose_soft": "#fff1f2",
    "rose_border": "#fecdd3",
    "violet": "#7c3aed",
    "violet_soft": "#f5f3ff",
    "ocean_top": "#dbeafe",
    "ocean_bottom": "#bfdbfe",
    "land": "#e2e8f0",
    "land_border": "#94a3b8",
    "land_hover": "#bae6fd",
    "land_correct": "#10b981",
    "land_wrong": "#f43f5e",
    "land_hint": "#f59e0b",
}

DARK_PALETTE = {
    "bg": "#020617",
    "surface": "#0f172a",
    "surface_alt": "#1e293b",
    "surface_hover": "#334155",
    "border": "#1e293b",
    "border_strong": "#334155",
    "text": "#f1f5f9",
    "text_muted": "#94a3b8",
    "primary": "#38bdf8",
    "primary_hover": "#0ea5e9",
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
    "violet_soft": "#2e1065",
    "ocean_top": "#0b1c33",
    "ocean_bottom": "#0f2947",
    "land": "#1e293b",
    "land_border": "#475569",
    "land_hover": "#0369a1",
    "land_correct": "#10b981",
    "land_wrong": "#f43f5e",
    "land_hint": "#f59e0b",
}


def build_qss(dark: bool) -> str:
    p = DARK_PALETTE if dark else LIGHT_PALETTE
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
        background-color: {p['surface']};
        border-bottom: 1px solid {p['border']};
    }}
    QFrame#Card {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: 18px;
    }}
    QFrame#NavPillContainer, QFrame#ToggleContainer {{
        background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 14px;
    }}
    QPushButton {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 1px solid {p['border']};
        border-radius: 11px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {p['surface_hover']};
    }}
    QPushButton#NavTab {{
        background-color: transparent;
        border: none;
        border-radius: 10px;
        padding: 7px 14px;
        color: {p['text_muted']};
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#NavTab:hover {{
        color: {p['text']};
        background-color: {p['surface_hover']};
    }}
    QPushButton#NavTab[active="true"] {{
        background-color: {p['surface']};
        color: {p['primary']};
        border: 1px solid {p['border']};
    }}
    QPushButton#FilterPill {{
        background-color: {p['surface_alt']};
        color: {p['text_muted']};
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#FilterPill:hover {{
        color: {p['text']};
        background-color: {p['surface_hover']};
    }}
    QPushButton#FilterPill[active="true"] {{
        background-color: {p['primary']};
        color: #ffffff;
    }}
    QPushButton#PrimaryBtn {{
        background-color: #0284c7;
        color: #ffffff;
        border: none;
        border-radius: 12px;
        padding: 10px 18px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: #0369a1;
    }}
    QPushButton#ChoiceBtn {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 2px solid {p['border']};
        border-radius: 14px;
        padding: 14px 16px;
        font-size: 15px;
        font-weight: 600;
        text-align: left;
    }}
    QPushButton#ChoiceBtn:hover {{
        border-color: {p['primary']};
        background-color: {p['primary_soft']};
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
        border-radius: 11px;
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
        border-radius: 11px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#SrsBtn1 {{
        background-color: {p['rose_soft']};
        color: {p['rose']};
        border: 1px solid {p['rose_border']};
        border-radius: 12px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn2 {{
        background-color: {p['amber_soft']};
        color: {p['amber']};
        border: 1px solid {p['amber_border']};
        border-radius: 12px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn3 {{
        background-color: {p['primary_soft']};
        color: {p['primary']};
        border: 1px solid {p['primary']};
        border-radius: 12px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QPushButton#SrsBtn4 {{
        background-color: {p['emerald_soft']};
        color: {p['emerald']};
        border: 1px solid {p['emerald_border']};
        border-radius: 12px;
        padding: 9px 10px;
        font-weight: 700;
    }}
    QLineEdit {{
        background-color: {p['surface_alt']};
        color: {p['text']};
        border: 2px solid {p['border']};
        border-radius: 12px;
        padding: 10px 14px;
        font-size: 14px;
    }}
    QLineEdit:focus {{
        border-color: {p['primary']};
        background-color: {p['surface']};
    }}
    QProgressBar {{
        background-color: {p['surface_alt']};
        border: none;
        border-radius: 5px;
        height: 8px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #0ea5e9, stop:0.5 #10b981, stop:1 #8b5cf6);
        border-radius: 5px;
    }}
    QTableWidget {{
        background-color: {p['surface']};
        alternate-background-color: {p['surface_alt']};
        border: 1px solid {p['border']};
        border-radius: 14px;
        gridline-color: {p['border']};
        font-size: 13px;
    }}
    QHeaderView::section {{
        background-color: {p['surface_alt']};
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
        border-radius: 14px;
        background-color: {p['surface']};
        padding: 8px;
    }}
    QTabBar::tab {{
        background-color: {p['surface_alt']};
        color: {p['text_muted']};
        padding: 8px 16px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        margin-right: 4px;
        font-weight: 600;
    }}
    QTabBar::tab:selected {{
        background-color: {p['primary']};
        color: #ffffff;
    }}
    """
