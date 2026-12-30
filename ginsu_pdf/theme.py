"""Sistema de temas (Claro/Escuro + cor de destaque estilo YouCourse) e configurações."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Literal

ThemeMode = Literal["dark", "light"]

CONFIG_DIR = Path.home() / ".ginsu_pdf"
CONFIG_FILE = CONFIG_DIR / "settings.json"

PRESET_ACCENTS: list[tuple[str, str]] = [
    ("Azul", "#3b82f6"),
    ("Índigo", "#6366f1"),
    ("Roxo", "#8b5cf6"),
    ("Esmeralda", "#10b981"),
    ("Rosa", "#ec4899"),
    ("Laranja", "#f97316"),
    ("Vermelho", "#ef4444"),
    ("Ciano", "#06b6d4"),
]

DEFAULT_SPLIT_KEYWORDS = [
    "Capítulo",
    "CAPÍTULO",
    "Chapter",
    "CHAPTER",
    "Parte",
    "Seção",
    "Unidade",
]


@dataclass
class AppSettings:
    theme_mode: ThemeMode = "dark"
    accent: str = "#3b82f6"
    ocr_suffix: str = "_ocr"
    ocr_languages: str = "por+eng"
    split_keywords: list[str] = field(default_factory=lambda: list(DEFAULT_SPLIT_KEYWORDS))
    default_output_dir: str = ""
    last_open_dir: str = ""
    last_output_dir: str = ""
    never_overwrite: bool = True


_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    clean = hex_color.lstrip("#").strip()
    if not _HEX_RE.match(clean):
        return (59, 130, 246)
    return (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def darken_hex(hex_color: str, factor: float = 0.84) -> str:
    r, g, b = hex_to_rgb(hex_color)
    r = max(0, min(255, round(r * factor)))
    g = max(0, min(255, round(g * factor)))
    b = max(0, min(255, round(b * factor)))
    return f"#{r:02x}{g:02x}{b:02x}"


def rgba_str(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def contrast_text(hex_color: str) -> str:
    """Retorna branco ou escuro conforme luminância WCAG da cor de destaque."""
    r, g, b = hex_to_rgb(hex_color)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    return "#0f172a" if luminance > 0.68 else "#ffffff"


def load_settings() -> AppSettings:
    try:
        if not CONFIG_FILE.exists():
            return AppSettings()
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        mode = "light" if data.get("theme_mode") == "light" else "dark"
        accent = data.get("accent", "#3b82f6")
        if not _HEX_RE.match(str(accent)):
            accent = "#3b82f6"
        if not accent.startswith("#"):
            accent = f"#{accent}"
        keywords = data.get("split_keywords")
        if not isinstance(keywords, list) or not keywords:
            keywords = list(DEFAULT_SPLIT_KEYWORDS)
        return AppSettings(
            theme_mode=mode,
            accent=accent,
            ocr_suffix=str(data.get("ocr_suffix", "_ocr") or "_ocr"),
            ocr_languages=str(data.get("ocr_languages", "por+eng") or "por+eng"),
            split_keywords=[str(k) for k in keywords if str(k).strip()],
            default_output_dir=str(data.get("default_output_dir", "")),
            last_open_dir=str(data.get("last_open_dir", "")),
            last_output_dir=str(data.get("last_output_dir", "")),
            never_overwrite=bool(data.get("never_overwrite", True)),
        )
    except Exception:
        return AppSettings()


def save_settings(settings: AppSettings) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(
            json.dumps(asdict(settings), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def get_preferred_open_dir() -> str:
    """Retorna a última pasta usada para abrir arquivos (se ainda existir)."""
    s = load_settings()
    if s.last_open_dir and Path(s.last_open_dir).is_dir():
        return s.last_open_dir
    return ""


def remember_open_dir(file_or_dir: str | Path) -> None:
    """Salva a pasta de origem do último arquivo aberto."""
    try:
        p = Path(file_or_dir)
        folder = p if p.is_dir() else p.parent
        if folder.is_dir():
            s = load_settings()
            s.last_open_dir = str(folder)
            save_settings(s)
    except Exception:
        pass


def get_preferred_output_dir(fallback_dir: str | Path | None = None) -> str:
    """Prioridade: pasta padrão configurada -> última pasta de saída -> pasta fallback -> última de abertura."""
    s = load_settings()
    for cand in (s.default_output_dir, s.last_output_dir, str(fallback_dir or ""), s.last_open_dir):
        if cand and Path(cand).is_dir():
            return str(Path(cand))
    return ""


def remember_output_dir(file_or_dir: str | Path) -> None:
    """Salva a última pasta de saída usada pelo usuário."""
    try:
        p = Path(file_or_dir)
        folder = p if p.is_dir() else p.parent
        if folder.is_dir():
            s = load_settings()
            s.last_output_dir = str(folder)
            save_settings(s)
    except Exception:
        pass


def get_palette(mode: ThemeMode, accent: str) -> dict[str, str]:
    is_light = mode == "light"
    accent_hover = darken_hex(accent, 0.84)
    accent_pressed = darken_hex(accent, 0.72)
    accent_fg = contrast_text(accent)
    accent_soft = rgba_str(accent, 0.14 if is_light else 0.20)
    accent_border = rgba_str(accent, 0.45)
    accent_text = darken_hex(accent, 0.72) if is_light else accent

    if is_light:
        base = {
            "bg_base": "#f1f5f9",
            "bg_surface": "#ffffff",
            "bg_elevated": "#e2e8f0",
            "bg_hover": "#cbd5e1",
            "bg_input": "#f8fafc",
            "footer_bg": "#e2e8f0",
            "border": "#cbd5e1",
            "border_strong": "#94a3b8",
            "text_primary": "#0f172a",
            "text_secondary": "#475569",
            "text_muted": "#64748b",
            "danger": "#dc2626",
            "danger_soft": "rgba(239, 68, 68, 0.12)",
            "danger_text": "#b91c1c",
            "success": "#16a34a",
            "success_soft": "rgba(22, 163, 74, 0.12)",
            "success_text": "#15803d",
            "warning": "#d97706",
            "warning_soft": "rgba(217, 119, 6, 0.14)",
            "warning_text": "#b45309",
        }
    else:
        base = {
            "bg_base": "#0b0f19",
            "bg_surface": "#131a29",
            "bg_elevated": "#1b2438",
            "bg_hover": "#232e47",
            "bg_input": "#0e1422",
            "footer_bg": "#090d16",
            "border": "#26324d",
            "border_strong": "#37476b",
            "text_primary": "#f1f5f9",
            "text_secondary": "#94a3b8",
            "text_muted": "#64748b",
            "danger": "#ef4444",
            "danger_soft": "rgba(239, 68, 68, 0.15)",
            "danger_text": "#fca5a5",
            "success": "#22c55e",
            "success_soft": "rgba(34, 197, 94, 0.15)",
            "success_text": "#86efac",
            "warning": "#f59e0b",
            "warning_soft": "rgba(245, 158, 11, 0.15)",
            "warning_text": "#fcd34d",
        }

    base.update(
        {
            "accent": accent,
            "accent_hover": accent_hover,
            "accent_pressed": accent_pressed,
            "accent_fg": accent_fg,
            "accent_soft": accent_soft,
            "accent_border": accent_border,
            "accent_text": accent_text,
        }
    )
    return base


def build_stylesheet(mode: ThemeMode, accent: str) -> str:
    p = get_palette(mode, accent)
    return f"""
    * {{
        font-family: "Segoe UI", system-ui, sans-serif;
        font-size: 13px;
        color: {p["text_primary"]};
    }}

    QMainWindow, QWidget#AppRoot {{
        background-color: {p["bg_base"]};
    }}

    QWidget {{
        background-color: transparent;
    }}

    /* Top bar & Footer */
    QFrame#TopBar {{
        background-color: {p["bg_surface"]};
        border-bottom: 1px solid {p["border"]};
    }}

    QFrame#FooterBar {{
        background-color: {p["footer_bg"]};
        border-top: 1px solid {p["border"]};
    }}

    QFrame#Sidebar {{
        background-color: {p["bg_surface"]};
        border-right: 1px solid {p["border"]};
    }}

    /* Cards & Containers */
    QFrame[card="true"] {{
        background-color: {p["bg_surface"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
    }}

    QFrame[subcard="true"] {{
        background-color: {p["bg_input"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
    }}

    QFrame#DropZone {{
        background-color: {p["bg_surface"]};
        border: 2px dashed {p["border_strong"]};
        border-radius: 12px;
    }}
    QFrame#DropZone:hover, QFrame#DropZone[dragActive="true"] {{
        border-color: {p["accent"]};
        background-color: {p["accent_soft"]};
    }}

    QFrame#ThemePopover {{
        background-color: {p["bg_surface"]};
        border: 1px solid {p["border_strong"]};
        border-radius: 12px;
    }}

    /* Typography helpers */
    QLabel[role="brand"] {{
        font-size: 16px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}
    QLabel[role="author"] {{
        font-size: 12.5px;
        font-weight: 600;
        color: {p["text_secondary"]};
    }}
    QLabel[role="title"] {{
        font-size: 20px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}
    QLabel[role="subtitle"] {{
        font-size: 13px;
        color: {p["text_secondary"]};
    }}
    QLabel[role="section"] {{
        font-size: 11px;
        font-weight: 700;
        color: {p["text_muted"]};
        letter-spacing: 0.6px;
    }}
    QLabel[role="cardTitle"] {{
        font-size: 14px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}
    QLabel[role="muted"] {{
        font-size: 12px;
        color: {p["text_muted"]};
    }}
    QLabel[role="badge"] {{
        background-color: {p["accent_soft"]};
        color: {p["accent_text"]};
        border: 1px solid {p["accent_border"]};
        border-radius: 10px;
        padding: 2px 9px;
        font-size: 11.5px;
        font-weight: 600;
    }}
    QLabel[role="badgeSuccess"] {{
        background-color: {p["success_soft"]};
        color: {p["success_text"]};
        border-radius: 10px;
        padding: 2px 9px;
        font-size: 11.5px;
        font-weight: 600;
    }}
    QLabel[role="badgeWarn"] {{
        background-color: {p["warning_soft"]};
        color: {p["warning_text"]};
        border-radius: 10px;
        padding: 2px 9px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    /* Buttons */
    QPushButton {{
        background-color: {p["bg_elevated"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 7px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {p["bg_hover"]};
        border-color: {p["border_strong"]};
    }}
    QPushButton:disabled {{
        opacity: 0.5;
        color: {p["text_muted"]};
    }}

    QPushButton[variant="primary"] {{
        background-color: {p["accent"]};
        color: {p["accent_fg"]};
        border: 1px solid {p["accent"]};
    }}
    QPushButton[variant="primary"]:hover {{
        background-color: {p["accent_hover"]};
        border-color: {p["accent_hover"]};
    }}
    QPushButton[variant="primary"]:pressed {{
        background-color: {p["accent_pressed"]};
    }}

    QPushButton[variant="ghost"] {{
        background-color: transparent;
        color: {p["text_secondary"]};
        border: 1px solid transparent;
        padding: 6px 9px;
    }}
    QPushButton[variant="ghost"]:hover {{
        background-color: {p["bg_elevated"]};
        color: {p["text_primary"]};
    }}

    QPushButton[variant="danger"] {{
        background-color: {p["danger_soft"]};
        color: {p["danger_text"]};
        border: 1px solid rgba(239, 68, 68, 0.35);
    }}
    QPushButton[variant="danger"]:hover {{
        background-color: {p["danger"]};
        color: #ffffff;
    }}

    /* Sidebar Navigation Buttons */
    QPushButton[navItem="true"] {{
        background-color: transparent;
        color: {p["text_secondary"]};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 8px 11px;
        text-align: left;
        font-weight: 600;
        font-size: 13px;
    }}
    QPushButton[navItem="true"]:hover {{
        background-color: {p["bg_elevated"]};
        color: {p["text_primary"]};
    }}
    QPushButton[navItem="true"][active="true"] {{
        background-color: {p["accent"]};
        color: {p["accent_fg"]};
        border: 1px solid {p["accent"]};
    }}

    /* Inputs */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
        background-color: {p["bg_input"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 7px;
        padding: 7px 10px;
        selection-background-color: {p["accent"]};
        selection-color: {p["accent_fg"]};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {p["accent"]};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p["bg_surface"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border_strong"]};
        selection-background-color: {p["accent"]};
        selection-color: {p["accent_fg"]};
        outline: none;
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid {p["border"]};
        border-radius: 10px;
        background-color: {p["bg_surface"]};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {p["bg_elevated"]};
        color: {p["text_secondary"]};
        border: 1px solid {p["border"]};
        border-bottom: none;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        padding: 7px 12px;
        margin-right: 4px;
        font-weight: 600;
    }}
    QTabBar::tab:hover {{
        color: {p["text_primary"]};
        background-color: {p["bg_hover"]};
    }}
    QTabBar::tab:selected {{
        background-color: {p["accent"]};
        color: {p["accent_fg"]};
        border-color: {p["accent"]};
    }}

    /* Checkboxes & Radios */
    QCheckBox, QRadioButton {{
        spacing: 8px;
        color: {p["text_primary"]};
    }}
    QCheckBox::indicator, QRadioButton::indicator {{
        width: 16px;
        height: 16px;
        border: 1.5px solid {p["border_strong"]};
        background-color: {p["bg_input"]};
    }}
    QCheckBox::indicator {{
        border-radius: 4px;
    }}
    QRadioButton::indicator {{
        border-radius: 9px;
    }}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
        background-color: {p["accent"]};
        border-color: {p["accent"]};
    }}

    /* Sliders */
    QSlider::groove:horizontal {{
        height: 6px;
        background: {p["bg_elevated"]};
        border-radius: 3px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p["accent"]};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: {p["accent"]};
        border: 2px solid {p["bg_surface"]};
        width: 16px;
        height: 16px;
        margin: -6px 0;
        border-radius: 9px;
    }}

    /* Progress bar */
    QProgressBar {{
        background-color: {p["bg_elevated"]};
        border: 1px solid {p["border"]};
        border-radius: 6px;
        text-align: center;
        color: {p["text_primary"]};
        font-size: 11.5px;
        font-weight: 600;
        min-height: 18px;
    }}
    QProgressBar::chunk {{
        background-color: {p["accent"]};
        border-radius: 5px;
    }}

    /* Lists & Tables */
    QListWidget, QTreeWidget, QTableWidget {{
        background-color: {p["bg_input"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        outline: none;
    }}
    QListWidget::item, QTreeWidget::item {{
        padding: 6px 8px;
        border-radius: 6px;
    }}
    QListWidget::item:selected, QTreeWidget::item:selected {{
        background-color: {p["accent_soft"]};
        color: {p["text_primary"]};
    }}

    /* Scrollbars */
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p["border"]};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p["border_strong"]};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p["border"]};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {p["border_strong"]};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QToolTip {{
        background-color: {p["bg_elevated"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border_strong"]};
        border-radius: 6px;
        padding: 5px 8px;
    }}
    """
