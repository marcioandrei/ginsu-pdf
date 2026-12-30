"""Tela de Configurações globais e Direitos Autorais do Ginsu PDF."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.app_info import APP_AUTHOR, APP_COPYRIGHT, APP_NAME, APP_SUBTITLE, APP_VERSION
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import AppSettings, ThemeMode, get_palette, save_settings
from ginsu_pdf.ui.widgets import CardFrame, ToolHeader


class SettingsView(QWidget):
    """Preferências globais: palavras-chave de divisão, sufixo OCR, pasta padrão e Sobre."""

    settings_saved = Signal(object)  # AppSettings

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Configurações",
                "Personalize palavras-chave de divisão automática, sufixo do OCR, pasta padrão de saída e segurança de arquivos.",
            )
        )

        # Card: Divisão automática
        split_card = CardFrame(padding=16)
        lbl_s = QLabel("Divisão Automática por Palavras-chave")
        lbl_s.setProperty("role", "cardTitle")
        sub_s = QLabel("Termos usados para detectar automaticamente inícios de capítulos ou seções (separados por vírgula).")
        sub_s.setProperty("role", "subtitle")
        sub_s.setWordWrap(True)
        self.edit_keywords = QLineEdit(", ".join(settings.split_keywords))
        split_card.card_layout.addWidget(lbl_s)
        split_card.card_layout.addWidget(sub_s)
        split_card.card_layout.addWidget(self.edit_keywords)
        layout.addWidget(split_card)

        # Card: OCR e Saída
        ocr_card = CardFrame(padding=16)
        lbl_o = QLabel("OCR e Arquivos de Saída")
        lbl_o.setProperty("role", "cardTitle")
        ocr_card.card_layout.addWidget(lbl_o)

        row_suf = QHBoxLayout()
        lbl_suf = QLabel("Sufixo padrão para arquivos OCR:")
        lbl_suf.setProperty("role", "subtitle")
        self.edit_ocr_suffix = QLineEdit(settings.ocr_suffix)
        self.edit_ocr_suffix.setFixedWidth(180)
        row_suf.addWidget(lbl_suf)
        row_suf.addWidget(self.edit_ocr_suffix)
        row_suf.addStretch()
        ocr_card.card_layout.addLayout(row_suf)

        row_dir = QHBoxLayout()
        lbl_dir = QLabel("Pasta padrão de exportação:")
        lbl_dir.setProperty("role", "subtitle")
        self.edit_out_dir = QLineEdit(settings.default_output_dir)
        self.edit_out_dir.setPlaceholderText("Deixe vazio para lembrar a última pasta de saída ou usar a pasta do PDF")
        self.btn_pick_dir = QPushButton("Escolher...")
        self.btn_pick_dir.clicked.connect(self._pick_dir)
        self.btn_clear_dir = QPushButton("Limpar")
        self.btn_clear_dir.clicked.connect(lambda: self.edit_out_dir.setText(""))
        row_dir.addWidget(lbl_dir)
        row_dir.addWidget(self.edit_out_dir, 1)
        row_dir.addWidget(self.btn_pick_dir)
        row_dir.addWidget(self.btn_clear_dir)
        ocr_card.card_layout.addLayout(row_dir)

        hint_dirs = QLabel(
            "O Ginsu PDF memoriza automaticamente a última pasta de abertura de arquivos e a última pasta de saída. "
            "Se uma pasta padrão for definida acima, ela terá prioridade."
        )
        hint_dirs.setProperty("role", "muted")
        hint_dirs.setWordWrap(True)
        ocr_card.card_layout.addWidget(hint_dirs)

        self.chk_never_overwrite = QCheckBox("Nunca sobrescrever o arquivo PDF original (criar sempre uma nova cópia)")
        self.chk_never_overwrite.setChecked(settings.never_overwrite)
        ocr_card.card_layout.addWidget(self.chk_never_overwrite)
        layout.addWidget(ocr_card)

        # Botão salvar
        self.btn_save = QPushButton("Salvar Configurações")
        self.btn_save.setProperty("variant", "primary")
        self.btn_save.setMinimumHeight(38)
        self.btn_save.clicked.connect(self._save)
        layout.addWidget(self.btn_save, 0, Qt.AlignmentFlag.AlignRight)

        # Card: Sobre & Direitos Autorais
        about_card = CardFrame(padding=16)
        lbl_about = QLabel(f"Sobre o {APP_NAME} v{APP_VERSION}")
        lbl_about.setProperty("role", "cardTitle")
        lbl_desc = QLabel(APP_SUBTITLE)
        lbl_desc.setProperty("role", "subtitle")
        lbl_desc.setWordWrap(True)
        lbl_author = QLabel(f"Autor: {APP_AUTHOR}")
        lbl_author.setProperty("role", "cardTitle")
        lbl_copy = QLabel(APP_COPYRIGHT)
        lbl_copy.setProperty("role", "muted")

        about_card.card_layout.addWidget(lbl_about)
        about_card.card_layout.addWidget(lbl_desc)
        about_card.card_layout.addSpacing(4)
        about_card.card_layout.addWidget(lbl_author)
        about_card.card_layout.addWidget(lbl_copy)
        layout.addWidget(about_card)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _pick_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Selecionar pasta padrão")
        if folder:
            self.edit_out_dir.setText(folder)

    def _save(self) -> None:
        kws = [k.strip() for k in self.edit_keywords.text().split(",") if k.strip()]
        if kws:
            self._settings.split_keywords = kws
        self._settings.ocr_suffix = self.edit_ocr_suffix.text().strip() or "_ocr"
        self._settings.default_output_dir = self.edit_out_dir.text().strip()
        self._settings.never_overwrite = self.chk_never_overwrite.isChecked()
        save_settings(self._settings)
        self.settings_saved.emit(self._settings)
        QMessageBox.information(self, "Configurações salvas", "Suas preferências foram salvas com sucesso.")

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.btn_pick_dir.setIcon(svg_icon("folder", p["text_primary"], 15))
        self.btn_save.setIcon(svg_icon("settings", p["accent_fg"], 15))
