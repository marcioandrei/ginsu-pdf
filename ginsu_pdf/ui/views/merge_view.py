"""Tela de Juntar PDFs e Juntar Imagens em um PDF (conectada ao motor PyMuPDF + Pillow)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.organizer import images_to_pdf, merge_pdfs
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import ThemeMode, get_palette
from ginsu_pdf.ui.widgets import (
    CardFrame,
    DropZone,
    ProgressBarRow,
    ToolHeader,
    show_output_success_dialog,
)
from ginsu_pdf.ui.workers import FunctionWorker


class MergeView(QWidget):
    """Unificação de vários PDFs ou várias imagens (PNG, JPG, WebP, TIFF, BMP) em um PDF."""

    def __init__(self, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Juntar PDFs & Imagens → PDF",
                "Combine múltiplos documentos PDF ou reúna várias imagens de diferentes formatos em um único PDF.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_merge_pdfs_tab(), "Juntar Vários PDFs")
        self.tabs.addTab(self._build_images_to_pdf_tab(), "Imagens → PDF")
        self.tabs.setCurrentIndex(initial_tab)
        layout.addWidget(self.tabs, 1)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        layout.addWidget(self.progress_row)

    def _build_merge_pdfs_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        self.drop_pdfs = DropZone(
            title="Arraste vários PDFs aqui",
            subtitle="Reordene arrastando os itens na lista ou usando os botões abaixo",
            file_filter="Arquivos PDF (*.pdf)",
            multiple=True,
            compact=True,
        )
        self.drop_pdfs.files_selected.connect(self._add_pdfs)
        v.addWidget(self.drop_pdfs)

        self.list_pdfs = QListWidget()
        self.list_pdfs.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        v.addWidget(self.list_pdfs, 1)

        row = QHBoxLayout()
        btn_up = QPushButton("Subir")
        btn_down = QPushButton("Descer")
        btn_del = QPushButton("Remover")
        btn_clear = QPushButton("Limpar lista")
        btn_clear.setProperty("variant", "danger")
        btn_up.clicked.connect(lambda: self._move_item(self.list_pdfs, -1))
        btn_down.clicked.connect(lambda: self._move_item(self.list_pdfs, 1))
        btn_del.clicked.connect(lambda: self._remove_selected(self.list_pdfs))
        btn_clear.clicked.connect(self.list_pdfs.clear)

        self.btn_merge_pdf = QPushButton("Juntar PDFs em Um Só")
        self.btn_merge_pdf.setProperty("variant", "primary")
        self.btn_merge_pdf.setMinimumHeight(38)
        self.btn_merge_pdf.clicked.connect(self._run_merge_pdfs)

        row.addWidget(btn_up)
        row.addWidget(btn_down)
        row.addWidget(btn_del)
        row.addWidget(btn_clear)
        row.addStretch()
        row.addWidget(self.btn_merge_pdf)
        v.addLayout(row)
        return tab

    def _build_images_to_pdf_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        self.drop_imgs = DropZone(
            title="Arraste imagens (PNG, JPG, WebP, TIFF, BMP)",
            subtitle="As imagens serão convertidas e reunidas em um único PDF na ordem abaixo",
            file_filter="Imagens (*.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp)",
            multiple=True,
            compact=True,
        )
        self.drop_imgs.files_selected.connect(self._add_imgs)
        v.addWidget(self.drop_imgs)

        self.list_imgs = QListWidget()
        self.list_imgs.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        v.addWidget(self.list_imgs, 1)

        ctrl_row = QHBoxLayout()
        btn_up = QPushButton("Subir")
        btn_down = QPushButton("Descer")
        btn_del = QPushButton("Remover")
        btn_clear = QPushButton("Limpar")
        btn_clear.setProperty("variant", "danger")
        btn_up.clicked.connect(lambda: self._move_item(self.list_imgs, -1))
        btn_down.clicked.connect(lambda: self._move_item(self.list_imgs, 1))
        btn_del.clicked.connect(lambda: self._remove_selected(self.list_imgs))
        btn_clear.clicked.connect(self.list_imgs.clear)
        ctrl_row.addWidget(btn_up)
        ctrl_row.addWidget(btn_down)
        ctrl_row.addWidget(btn_del)
        ctrl_row.addWidget(btn_clear)
        ctrl_row.addStretch()
        v.addLayout(ctrl_row)

        opts_card = CardFrame(padding=12)
        opts_row = QHBoxLayout()
        lbl_size = QLabel("Tamanho da página:")
        lbl_size.setProperty("role", "subtitle")
        self.combo_page_size = QComboBox()
        self.combo_page_size.addItems(["Ajustar à imagem original", "A4 (Retrato)", "A4 (Paisagem)", "Carta (Letter)"])

        lbl_margin = QLabel("Margem (mm):")
        lbl_margin.setProperty("role", "subtitle")
        self.spin_img_margin = QSpinBox()
        self.spin_img_margin.setRange(0, 50)
        self.spin_img_margin.setValue(0)

        self.btn_merge_img = QPushButton("Gerar PDF das Imagens")
        self.btn_merge_img.setProperty("variant", "primary")
        self.btn_merge_img.setMinimumHeight(38)
        self.btn_merge_img.clicked.connect(self._run_images_to_pdf)

        opts_row.addWidget(lbl_size)
        opts_row.addWidget(self.combo_page_size)
        opts_row.addSpacing(12)
        opts_row.addWidget(lbl_margin)
        opts_row.addWidget(self.spin_img_margin)
        opts_row.addStretch()
        opts_row.addWidget(self.btn_merge_img)
        opts_card.card_layout.addLayout(opts_row)
        v.addWidget(opts_card)
        return tab

    def _add_pdfs(self, paths: list[str]) -> None:
        for p in paths:
            item = QListWidgetItem(f"{Path(p).name}   —   {p}")
            item.setData(Qt.ItemDataRole.UserRole, p)
            self.list_pdfs.addItem(item)

    def _add_imgs(self, paths: list[str]) -> None:
        for p in paths:
            item = QListWidgetItem(f"{Path(p).name}   —   {p}")
            item.setData(Qt.ItemDataRole.UserRole, p)
            self.list_imgs.addItem(item)

    def _collect_paths(self, lw: QListWidget) -> list[str]:
        return [str(lw.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(lw.count())]

    def _move_item(self, lw: QListWidget, delta: int) -> None:
        row = lw.currentRow()
        if row < 0:
            return
        target = row + delta
        if 0 <= target < lw.count():
            item = lw.takeItem(row)
            lw.insertItem(target, item)
            lw.setCurrentRow(target)

    def _remove_selected(self, lw: QListWidget) -> None:
        row = lw.currentRow()
        if row >= 0:
            lw.takeItem(row)

    def _start_worker(self, worker: FunctionWorker, title: str) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = worker
        self.progress_row.start("Processando...")
        self.btn_merge_pdf.setEnabled(False)
        self.btn_merge_img.setEnabled(False)
        worker.progress.connect(self.progress_row.update_progress)
        worker.succeeded.connect(lambda saved: self._on_done(title, saved))
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        worker.start()

    def _on_done(self, title: str, saved: Path) -> None:
        self.progress_row.finish()
        self.btn_merge_pdf.setEnabled(True)
        self.btn_merge_img.setEnabled(True)
        self._worker = None
        show_output_success_dialog(self, title, f"PDF gerado com sucesso em:\n{saved}", saved.parent)

    def _on_failed(self, err: str) -> None:
        self.progress_row.finish()
        self.btn_merge_pdf.setEnabled(True)
        self.btn_merge_img.setEnabled(True)
        self._worker = None
        QMessageBox.critical(self, "Erro", f"Não foi possível concluir a operação:\n\n{err}")

    def _on_cancelled(self) -> None:
        self.progress_row.finish()
        self.btn_merge_pdf.setEnabled(True)
        self.btn_merge_img.setEnabled(True)
        self._worker = None
        QMessageBox.information(self, "Cancelado", "Operação cancelada pelo usuário.")

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def _run_merge_pdfs(self) -> None:
        paths = self._collect_paths(self.list_pdfs)
        if len(paths) < 2:
            QMessageBox.warning(self, "Poucos arquivos", "Adicione ao menos 2 arquivos PDF para juntar.")
            return
        default_out = str(Path(paths[0]).parent / "documentos_unidos.pdf")
        dest_path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF unido", default_out, "Arquivos PDF (*.pdf)")
        if not dest_path:
            return
        self._start_worker(FunctionWorker(merge_pdfs, paths, dest_path), "PDFs unidos")

    def _run_images_to_pdf(self) -> None:
        paths = self._collect_paths(self.list_imgs)
        if not paths:
            QMessageBox.warning(self, "Sem imagens", "Adicione ao menos uma imagem na lista.")
            return
        default_out = str(Path(paths[0]).parent / "imagens_unidas.pdf")
        dest_path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF das imagens", default_out, "Arquivos PDF (*.pdf)")
        if not dest_path:
            return
        size_map = {0: "original", 1: "a4_portrait", 2: "a4_landscape", 3: "letter"}
        page_size = size_map.get(self.combo_page_size.currentIndex(), "original")
        self._start_worker(
            FunctionWorker(
                images_to_pdf,
                paths,
                dest_path,
                page_size=page_size,
                margin_mm=float(self.spin_img_margin.value()),
            ),
            "PDF criado a partir de imagens",
        )

    def select_tab(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_pdfs.refresh_icon(mode, accent)
        self.drop_imgs.refresh_icon(mode, accent)
        self.btn_merge_pdf.setIcon(svg_icon("layers", p["accent_fg"], 16))
        self.btn_merge_img.setIcon(svg_icon("images", p["accent_fg"], 16))
