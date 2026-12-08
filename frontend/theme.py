"""
GeoPulse Arena + Sharp Vector theme for GeoMaster PySide6 UI.
Signature dark palette: #0d0924 (bg), #1b1342 (surface), #7be82e (neon lime), #fbbf24 (gold).
Also includes a crisp Light theme. Zero emojis.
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
    "primary_text": "#ffffff",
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
    "bg": "#0d0924",
    "surface": "#1b1342",
    "surface_alt": "#261c59",
    "surface_hover": "#332673",
    "border": "#332673",
    "border_strong": "#4c3b9e",
    "text": "#f8fafc",
    "text_muted": "#a5b4fc",
    "primary": "#7be82e",
    "primary_hover": "#65cc20",
    "primary_text": "#0d0924",
    "primary_soft": "#1f3a1d",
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
    "ocean_top": "#09061a",
    "ocean_bottom": "#130d33",
    "land": "#261c59",
    "land_border": "#4c3b9e",
    "land_hover": "#433391",
    "land_correct": "#7be82e",
    "land_wrong": "#fb7185",
    "land_hint": "#fbbf24",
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
        padding: 14px 16px;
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
            stop:0 #7be82e, stop:1 #fbbf24);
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
