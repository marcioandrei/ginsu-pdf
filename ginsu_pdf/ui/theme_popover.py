"""Controle de Tema (Claro/Escuro) e Seletor de Cor de Destaque estilo YouCourse."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import PRESET_ACCENTS, ThemeMode, get_palette


class ThemePopover(QFrame):
    """Popup flutuante de Aparência (idêntico ao ThemeControl do YouCourse)."""

    mode_selected = Signal(str)
    accent_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("ThemePopover")
        self.setFixedWidth(248)
        self._mode: ThemeMode = "dark"
        self._accent: str = "#3b82f6"
        self._swatch_buttons: list[tuple[str, QPushButton]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        title = QLabel("Aparência")
        title.setProperty("role", "cardTitle")
        layout.addWidget(title)

        # Toggle Escuro / Claro
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.btn_dark = QPushButton("Escuro")
        self.btn_dark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dark.clicked.connect(lambda: self.mode_selected.emit("dark"))

        self.btn_light = QPushButton("Claro")
        self.btn_light.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_light.clicked.connect(lambda: self.mode_selected.emit("light"))

        mode_row.addWidget(self.btn_dark)
        mode_row.addWidget(self.btn_light)
        layout.addLayout(mode_row)

        # Cor de destaque (presets)
        lbl_accent = QLabel("Cor de destaque dos botões")
        lbl_accent.setProperty("role", "muted")
        layout.addWidget(lbl_accent)

        swatches_grid = QGridLayout()
        swatches_grid.setSpacing(8)
        for idx, (name, hex_color) in enumerate(PRESET_ACCENTS):
            btn = QPushButton()
            btn.setFixedSize(28, 28)
            btn.setToolTip(name)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, c=hex_color: self.accent_selected.emit(c))
            self._swatch_buttons.append((hex_color, btn))
            swatches_grid.addWidget(btn, idx // 4, idx % 4, Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(swatches_grid)

        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        self._sep = sep
        layout.addWidget(sep)

        # Cor personalizada
        custom_row = QHBoxLayout()
        lbl_custom = QLabel("Cor personalizada:")
        lbl_custom.setProperty("role", "subtitle")
        self.btn_custom = QPushButton()
        self.btn_custom.setFixedSize(46, 26)
        self.btn_custom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_custom.setToolTip("Escolher qualquer cor")
        self.btn_custom.clicked.connect(self._pick_custom_color)
        custom_row.addWidget(lbl_custom)
        custom_row.addStretch()
        custom_row.addWidget(self.btn_custom)
        layout.addLayout(custom_row)

    def _pick_custom_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._accent), self, "Escolher cor dos botões")
        if color.isValid():
            self.accent_selected.emit(color.name())

    def sync_state(self, mode: ThemeMode, accent: str) -> None:
        self._mode = mode
        self._accent = accent
        p = get_palette(mode, accent)

        self.btn_dark.setProperty("variant", "primary" if mode == "dark" else "secondary")
        self.btn_light.setProperty("variant", "primary" if mode == "light" else "secondary")
        self.btn_dark.setIcon(svg_icon("moon", p["accent_fg"] if mode == "dark" else p["text_primary"], 14))
        self.btn_light.setIcon(svg_icon("sun", p["accent_fg"] if mode == "light" else p["text_primary"], 14))

        for btn in (self.btn_dark, self.btn_light):
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        for hex_color, btn in self._swatch_buttons:
            active = hex_color.lower() == accent.lower()
            border_color = p["text_primary"] if active else "transparent"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hex_color}; border-radius: 14px; "
                f"border: 2.5px solid {border_color}; padding: 0; }}"
                f"QPushButton:hover {{ border: 2px solid {p['text_primary']}; }}"
            )

        self._sep.setStyleSheet(f"background-color: {p['border']}; border: none;")
        self.btn_custom.setStyleSheet(
            f"QPushButton {{ background-color: {accent}; border: 1.5px solid {p['border_strong']}; "
            f"border-radius: 6px; padding: 0; }}"
        )


class ThemeControlWidget(QWidget):
    """Par de botões discretos na barra superior (Sol/Lua + Paleta) igual ao YouCourse."""

    theme_changed = Signal(str, str)  # mode, accent

    def __init__(self, mode: ThemeMode, accent: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mode: ThemeMode = mode
        self._accent: str = accent

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.btn_toggle_mode = QPushButton()
        self.btn_toggle_mode.setProperty("variant", "ghost")
        self.btn_toggle_mode.setFixedSize(34, 34)
        self.btn_toggle_mode.setIconSize(QSize(17, 17))
        self.btn_toggle_mode.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_mode.clicked.connect(self._toggle_mode)

        self.btn_palette = QPushButton()
        self.btn_palette.setProperty("variant", "ghost")
        self.btn_palette.setFixedSize(34, 34)
        self.btn_palette.setIconSize(QSize(17, 17))
        self.btn_palette.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_palette.setToolTip("Personalizar tema e cor dos botões")
        self.btn_palette.clicked.connect(self._open_popover)

        layout.addWidget(self.btn_toggle_mode)
        layout.addWidget(self.btn_palette)

        self._popover = ThemePopover(self)
        self._popover.mode_selected.connect(self._set_mode)
        self._popover.accent_selected.connect(self._set_accent)

        self.sync_state(mode, accent)

    def _toggle_mode(self) -> None:
        next_mode: ThemeMode = "light" if self._mode == "dark" else "dark"
        self._set_mode(next_mode)

    def _set_mode(self, mode: str) -> None:
        self._mode = "light" if mode == "light" else "dark"
        self.sync_state(self._mode, self._accent)
        self.theme_changed.emit(self._mode, self._accent)

    def _set_accent(self, accent: str) -> None:
        self._accent = accent
        self.sync_state(self._mode, self._accent)
        self.theme_changed.emit(self._mode, self._accent)

    def _open_popover(self) -> None:
        self._popover.sync_state(self._mode, self._accent)
        pos = self.btn_palette.mapToGlobal(QPoint(self.btn_palette.width() - self._popover.width(), self.btn_palette.height() + 6))
        self._popover.move(pos)
        self._popover.show()

    def sync_state(self, mode: ThemeMode, accent: str) -> None:
        self._mode = mode
        self._accent = accent
        p = get_palette(mode, accent)

        if mode == "dark":
            self.btn_toggle_mode.setIcon(svg_icon("sun", p["text_secondary"], 17))
            self.btn_toggle_mode.setToolTip("Mudar para tema claro")
        else:
            self.btn_toggle_mode.setIcon(svg_icon("moon", p["text_secondary"], 17))
            self.btn_toggle_mode.setToolTip("Mudar para tema escuro")

        self.btn_palette.setIcon(svg_icon("palette", accent, 17))
        self._popover.sync_state(mode, accent)
