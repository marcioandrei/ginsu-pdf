"""Widgets reutilizáveis do Ginsu PDF (DropZone, Miniaturas, Cabeçalhos, Cards)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDragMoveEvent, QDropEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.icons import svg_pixmap
from ginsu_pdf.theme import (
    ThemeMode,
    get_palette,
    get_preferred_open_dir,
    get_preferred_output_dir,
    remember_open_dir,
    remember_output_dir,
)


def pick_open_files(
    parent: QWidget,
    title: str = "Selecionar arquivo",
    file_filter: str = "Arquivos PDF (*.pdf)",
    multiple: bool = False,
) -> list[str]:
    """Abre o diálogo na última pasta usada e memoriza a pasta escolhida."""
    start_dir = get_preferred_open_dir()
    if multiple:
        paths, _ = QFileDialog.getOpenFileNames(parent, title, start_dir, file_filter)
        if paths:
            remember_open_dir(paths[0])
        return paths
    path, _ = QFileDialog.getOpenFileName(parent, title, start_dir, file_filter)
    if path:
        remember_open_dir(path)
        return [path]
    return []


def pick_output_dir(
    parent: QWidget,
    title: str = "Selecionar pasta de saída",
    initial_dir: str = "",
) -> str:
    """Abre o seletor de pasta na pasta atual/padrão/última e memoriza a escolha."""
    start_dir = initial_dir if (initial_dir and Path(initial_dir).is_dir()) else get_preferred_output_dir()
    folder = QFileDialog.getExistingDirectory(parent, title, start_dir)
    if folder:
        remember_output_dir(folder)
    return folder


def pick_save_pdf(
    parent: QWidget,
    title: str,
    default_filename: str,
    fallback_dir: str | Path | None = None,
) -> str:
    """Abre o diálogo de salvar PDF usando pasta padrão ou última pasta de saída e memoriza a escolha."""
    base_dir = get_preferred_output_dir(fallback_dir)
    initial_path = str(Path(base_dir) / default_filename) if base_dir else default_filename
    dest, _ = QFileDialog.getSaveFileName(parent, title, initial_path, "Arquivos PDF (*.pdf)")
    if dest:
        remember_output_dir(dest)
    return dest


class ToolHeader(QWidget):
    """Cabeçalho padrão de cada ferramenta (título, descrição e badge opcional)."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        badge_text: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        lbl_title = QLabel(title)
        lbl_title.setProperty("role", "title")
        lbl_sub = QLabel(subtitle)
        lbl_sub.setProperty("role", "subtitle")
        lbl_sub.setWordWrap(True)
        text_col.addWidget(lbl_title)
        text_col.addWidget(lbl_sub)

        layout.addLayout(text_col, 1)

        if badge_text:
            badge = QLabel(badge_text)
            badge.setProperty("role", "badge")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)


class CardFrame(QFrame):
    """Container visual com borda suave e fundo de superfície."""

    def __init__(self, padding: int = 16, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.card_layout = QVBoxLayout(self)
        self.card_layout.setContentsMargins(padding, padding, padding, padding)
        self.card_layout.setSpacing(10)


class DropZone(QFrame):
    """Área de arrastar e soltar ou selecionar arquivo(s)."""

    files_selected = Signal(list)

    def __init__(
        self,
        title: str = "Arraste um arquivo PDF aqui",
        subtitle: str = "ou clique para selecionar do computador",
        file_filter: str = "Arquivos PDF (*.pdf)",
        multiple: bool = False,
        compact: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._file_filter = file_filter
        self._multiple = multiple

        if compact:
            layout = QHBoxLayout(self)
            layout.setContentsMargins(14, 10, 14, 10)
            layout.setSpacing(12)
            self.icon_label = QLabel()
            self.icon_label.setFixedSize(28, 28)
            self.icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            text_col = QVBoxLayout()
            text_col.setSpacing(1)
            self.lbl_title = QLabel(title)
            self.lbl_title.setProperty("role", "cardTitle")
            self.lbl_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.lbl_sub = QLabel(subtitle)
            self.lbl_sub.setProperty("role", "muted")
            self.lbl_sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            text_col.addWidget(self.lbl_title)
            text_col.addWidget(self.lbl_sub)
            self.btn_pick = QPushButton("Selecionar arquivo")
            self.btn_pick.setProperty("variant", "primary")
            self.btn_pick.clicked.connect(self._open_dialog)
            layout.addWidget(self.icon_label)
            layout.addLayout(text_col, 1)
            layout.addWidget(self.btn_pick)
        else:
            self.setMinimumHeight(130)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(20, 20, 20, 20)
            layout.setSpacing(6)
            layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_label = QLabel()
            self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.lbl_title = QLabel(title)
            self.lbl_title.setProperty("role", "cardTitle")
            self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.lbl_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.lbl_sub = QLabel(subtitle)
            self.lbl_sub.setProperty("role", "muted")
            self.lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.lbl_sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.btn_pick = QPushButton("Escolher arquivo(s)" if multiple else "Escolher PDF")
            self.btn_pick.setProperty("variant", "primary")
            self.btn_pick.clicked.connect(self._open_dialog)
            layout.addWidget(self.icon_label)
            layout.addWidget(self.lbl_title)
            layout.addWidget(self.lbl_sub)
            layout.addSpacing(4)
            layout.addWidget(self.btn_pick, 0, Qt.AlignmentFlag.AlignCenter)

    def refresh_icon(self, mode: ThemeMode, accent: str) -> None:
        self.icon_label.setPixmap(svg_pixmap("upload", accent, 26))

    def set_file_info(self, filename: str, detail: str) -> None:
        self.lbl_title.setText(filename)
        self.lbl_sub.setText(detail)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._open_dialog()
        super().mousePressEvent(event)

    def _open_dialog(self) -> None:
        paths = pick_open_files(
            self,
            title="Selecionar arquivos" if self._multiple else "Selecionar arquivo",
            file_filter=self._file_filter,
            multiple=self._multiple,
        )
        if paths:
            self.files_selected.emit(paths)

    def _extract_valid_paths(self, mime_data) -> list[str]:
        if not mime_data.hasUrls():
            return []
        paths = [u.toLocalFile() for u in mime_data.urls() if u.isLocalFile() and Path(u.toLocalFile()).is_file()]
        return paths

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if self._extract_valid_paths(event.mimeData()):
            event.acceptProposedAction()
            self.setProperty("dragActive", True)
            self.style().unpolish(self)
            self.style().polish(self)
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802
        if self._extract_valid_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)
        paths = self._extract_valid_paths(event.mimeData())
        if paths:
            remember_open_dir(paths[0])
            event.acceptProposedAction()
            self.files_selected.emit(paths if self._multiple else [paths[0]])
        else:
            event.ignore()


def render_pdf_page_pixmap(pdf_path: str | Path, page_index: int, max_width: int = 110, max_height: int = 148) -> QPixmap | None:
    """Renderiza uma miniatura real de página PDF via PyMuPDF (0-indexed)."""
    try:
        import pymupdf

        with pymupdf.open(str(pdf_path)) as doc:
            if page_index < 0 or page_index >= len(doc):
                return None
            page = doc[page_index]
            rect = page.rect
            scale = min(max_width / max(rect.width, 1), max_height / max(rect.height, 1))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            return QPixmap.fromImage(img.copy())
    except Exception:
        return None


class PageThumbPreview(QFrame):
    """Miniatura compacta de uma página (real quando PDF carregado, ou mockup visual limpo)."""

    def __init__(self, caption: str = "Pág. 1", width: int = 74, height: int = 98, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("subcard", True)
        self.setFixedWidth(width + 12)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 5)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.img_label = QLabel()
        self.img_label.setFixedSize(width, height)
        self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img_label.setStyleSheet(
            "background-color: #ffffff; color: #475569; border: 1px solid #cbd5e1; "
            "border-radius: 4px; font-size: 11px; font-weight: 700;"
        )
        self.img_label.setText(caption)

        self.caption_label = QLabel(caption)
        self.caption_label.setProperty("role", "muted")
        self.caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.img_label)
        layout.addWidget(self.caption_label)

    def set_page(self, page_num: int | None, pdf_path: str | None = None, label_prefix: str = "Pág.") -> None:
        if page_num is None or page_num < 1:
            self.img_label.setPixmap(QPixmap())
            self.img_label.setText("—")
            self.caption_label.setText(f"{label_prefix} —")
            return

        self.caption_label.setText(f"{label_prefix} {page_num}")
        if pdf_path:
            pm = render_pdf_page_pixmap(pdf_path, page_num - 1, self.img_label.width(), self.img_label.height())
            if pm is not None:
                self.img_label.setText("")
                self.img_label.setPixmap(
                    pm.scaled(
                        self.img_label.size(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                return

        self.img_label.setPixmap(QPixmap())
        self.img_label.setText(f"PDF\nPág. {page_num}")


def make_info_banner(text: str, mode: ThemeMode, accent: str) -> QLabel:
    p = get_palette(mode, accent)
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(
        f"background-color: {p['accent_soft']}; color: {p['text_primary']}; "
        f"border: 1px solid {p['accent_border']}; border-radius: 8px; padding: 10px 12px;"
    )
    return lbl


class ProgressBarRow(QWidget):
    """Linha de progresso compacta com texto de status, barra e botão Cancelar."""

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(10)

        self.lbl_status = QLabel("Processando...")
        self.lbl_status.setProperty("role", "subtitle")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setFixedWidth(220)
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setProperty("variant", "danger")
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)

        layout.addWidget(self.lbl_status, 1)
        layout.addWidget(self.bar)
        layout.addWidget(self.btn_cancel)
        self.setVisible(False)

    def start(self, text: str = "Iniciando...") -> None:
        self.lbl_status.setText(text)
        self.bar.setValue(0)
        self.setVisible(True)

    def update_progress(self, cur: int, total: int, text: str) -> None:
        self.lbl_status.setText(text)
        pct = int((cur / max(1, total)) * 100)
        self.bar.setValue(max(0, min(100, pct)))

    def finish(self) -> None:
        self.setVisible(False)


def open_folder_in_explorer(target_dir: Path, select_file: Path | None = None) -> None:
    """Abre a pasta no Windows Explorer de forma confiável (inclusive em unidades de rede/Drive)."""
    resolved_dir = Path(target_dir).resolve()
    try:
        if select_file is not None and Path(select_file).exists():
            resolved_file = Path(select_file).resolve()
            subprocess.Popen(["explorer", "/select,", os.path.normpath(str(resolved_file))])
            return
        if resolved_dir.exists():
            subprocess.Popen(["explorer", os.path.normpath(str(resolved_dir))])
            return
    except Exception:
        pass
    try:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(resolved_dir)))
    except Exception:
        pass


def show_output_success_dialog(
    parent: QWidget,
    title: str,
    message: str,
    target_dir: Path,
    select_file: Path | None = None,
) -> None:
    """Mostra diálogo de conclusão com botão direto para abrir a pasta no Explorer."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(title)
    box.setText(message)
    btn_open = box.addButton("Abrir pasta de destino", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Fechar", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is btn_open:
        open_folder_in_explorer(target_dir, select_file=select_file)

