"""Tela de Conversão e Extração conectada: Extrair Imagens (PDF2IMG), PDF → Imagens, Exportar TXT/MD (PDF2MD)."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.converter import (
    export_text_and_markdown,
    extract_embedded_images,
    pdf_to_images,
)
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import ThemeMode, get_palette, load_settings, remember_output_dir
from ginsu_pdf.ui.widgets import (
    CardFrame,
    DropZone,
    ProgressBarRow,
    ToolHeader,
    pick_output_dir,
    show_output_success_dialog,
)
from ginsu_pdf.ui.workers import FunctionWorker


class ConvertView(QWidget):
    """Agrupa Extrair Imagens Embutidas, Converter Páginas para Imagens e Exportar TXT / Markdown."""

    def __init__(self, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pdf_path: str | None = None
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Converter & Extrair Conteúdo",
                "Extraia figuras embutidas (estilo PDF2IMG), renderize páginas como imagens ou exporte o documento para TXT e Markdown (estilo PDF2MD).",
            )
        )

        self.drop_zone = DropZone(
            title="Selecione um PDF de origem",
            subtitle="Arraste o PDF aqui para extrair imagens, renderizar páginas ou exportar texto/Markdown",
            compact=True,
        )
        self.drop_zone.files_selected.connect(self._on_file_loaded)
        layout.addWidget(self.drop_zone)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_extract_images_tab(), "Extrair Imagens (PDF2IMG)")
        self.tabs.addTab(self._build_pdf_to_images_tab(), "PDF → Imagens")
        self.tabs.addTab(self._build_text_md_tab(), "Exportar TXT / MD (PDF2MD)")
        self.tabs.setCurrentIndex(initial_tab)
        layout.addWidget(self.tabs, 1)

        # Pasta de saída comum + Progresso
        out_card = CardFrame(padding=12)
        out_row = QHBoxLayout()
        lbl_out = QLabel("Pasta de saída:")
        lbl_out.setProperty("role", "subtitle")
        s = load_settings()
        self.edit_out_dir = QLineEdit(s.default_output_dir or s.last_output_dir)
        self.edit_out_dir.setPlaceholderText("Mesma pasta do arquivo original (subpasta automática)")
        self.btn_pick_out = QPushButton("Escolher...")
        self.btn_pick_out.clicked.connect(self._pick_out_dir)
        out_row.addWidget(lbl_out)
        out_row.addWidget(self.edit_out_dir, 1)
        out_row.addWidget(self.btn_pick_out)
        out_card.card_layout.addLayout(out_row)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        out_card.card_layout.addWidget(self.progress_row)
        layout.addWidget(out_card)

    def _build_extract_images_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Extrair figuras e fotos embutidas no PDF")
        lbl.setProperty("role", "cardTitle")
        sub = QLabel("Extrai as imagens originais contidas dentro do PDF sem re-renderizar a página inteira.")
        sub.setProperty("role", "subtitle")
        card.card_layout.addWidget(lbl)
        card.card_layout.addWidget(sub)

        row = QHBoxLayout()
        lbl_fmt = QLabel("Formato de saída:")
        lbl_fmt.setProperty("role", "subtitle")
        self.combo_extract_fmt = QComboBox()
        self.combo_extract_fmt.addItems(["Formato original", "PNG (sem perdas)", "JPEG (qualidade alta)", "WebP"])

        lbl_min = QLabel("Ignorar ícones menores que (px):")
        lbl_min.setProperty("role", "subtitle")
        self.spin_min_px = QSpinBox()
        self.spin_min_px.setRange(0, 2000)
        self.spin_min_px.setValue(64)

        row.addWidget(lbl_fmt)
        row.addWidget(self.combo_extract_fmt)
        row.addSpacing(16)
        row.addWidget(lbl_min)
        row.addWidget(self.spin_min_px)
        row.addStretch()
        card.card_layout.addLayout(row)

        self.chk_dedup_imgs = QCheckBox("Evitar imagens duplicadas (ex.: logotipos repetidos no cabeçalho)")
        self.chk_dedup_imgs.setChecked(True)
        card.card_layout.addWidget(self.chk_dedup_imgs)

        v.addWidget(card)
        self.btn_extract_imgs = QPushButton("Extrair Imagens do PDF")
        self.btn_extract_imgs.setProperty("variant", "primary")
        self.btn_extract_imgs.setMinimumHeight(38)
        self.btn_extract_imgs.clicked.connect(self._run_extract_images)
        v.addWidget(self.btn_extract_imgs, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _build_pdf_to_images_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Converter cada página do PDF em imagem")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        row = QHBoxLayout()
        lbl_fmt = QLabel("Formato:")
        lbl_fmt.setProperty("role", "subtitle")
        self.combo_render_fmt = QComboBox()
        self.combo_render_fmt.addItems(["PNG", "JPEG", "WebP", "TIFF", "BMP"])

        lbl_dpi = QLabel("Resolução (DPI):")
        lbl_dpi.setProperty("role", "subtitle")
        self.combo_dpi = QComboBox()
        self.combo_dpi.addItems(["150 DPI (Leitura)", "200 DPI (Padrão)", "300 DPI (Impressão)", "600 DPI (Alta definição)"])
        self.combo_dpi.setCurrentIndex(2)

        row.addWidget(lbl_fmt)
        row.addWidget(self.combo_render_fmt)
        row.addSpacing(16)
        row.addWidget(lbl_dpi)
        row.addWidget(self.combo_dpi)
        row.addStretch()
        card.card_layout.addLayout(row)

        v.addWidget(card)
        self.btn_render_imgs = QPushButton("Converter Páginas para Imagens")
        self.btn_render_imgs.setProperty("variant", "primary")
        self.btn_render_imgs.setMinimumHeight(38)
        self.btn_render_imgs.clicked.connect(self._run_pdf_to_images)
        v.addWidget(self.btn_render_imgs, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _build_text_md_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Exportar documento como Texto (.txt) ou Markdown (.md)")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        row = QHBoxLayout()
        lbl_fmt = QLabel("Formato:")
        lbl_fmt.setProperty("role", "subtitle")
        self.combo_doc_fmt = QComboBox()
        self.combo_doc_fmt.addItems(["Markdown estruturado (.md)", "Texto puro (.txt)", "Ambos (.md e .txt)"])
        row.addWidget(lbl_fmt)
        row.addWidget(self.combo_doc_fmt)
        row.addStretch()
        card.card_layout.addLayout(row)

        self.chk_md_images = QCheckBox("Exportar imagens referenciadas ao lado do arquivo .md")
        self.chk_md_images.setChecked(True)
        self.chk_md_page_breaks = QCheckBox("Inserir separadores de número de página")
        card.card_layout.addWidget(self.chk_md_images)
        card.card_layout.addWidget(self.chk_md_page_breaks)

        v.addWidget(card)
        self.btn_export_text = QPushButton("Exportar TXT / Markdown")
        self.btn_export_text.setProperty("variant", "primary")
        self.btn_export_text.setMinimumHeight(38)
        self.btn_export_text.clicked.connect(self._run_text_md)
        v.addWidget(self.btn_export_text, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _on_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            with pymupdf.open(paths[0]) as doc:
                n = len(doc)
            self._pdf_path = paths[0]
            size_mb = Path(paths[0]).stat().st_size / (1024 * 1024)
            self.drop_zone.set_file_info(Path(paths[0]).name, f"{n} páginas  •  {size_mb:.2f} MB")
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _pick_out_dir(self) -> None:
        folder = pick_output_dir(self, "Selecionar pasta de saída", self.edit_out_dir.text().strip())
        if folder:
            self.edit_out_dir.setText(folder)

    def sync_output_dir(self, default_dir: str) -> None:
        if default_dir:
            self.edit_out_dir.setText(default_dir)

    def _resolve_out_dir(self, suffix: str) -> Path:
        custom = self.edit_out_dir.text().strip()
        if custom:
            remember_output_dir(custom)
            return Path(custom)
        assert self._pdf_path is not None
        src = Path(self._pdf_path)
        return src.parent / f"{src.stem}{suffix}"

    def _set_busy(self, busy: bool) -> None:
        for b in (self.btn_extract_imgs, self.btn_render_imgs, self.btn_export_text):
            b.setEnabled(not busy)

    def _start_worker(self, worker: FunctionWorker, title: str, out_dir: Path, empty_msg: str) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = worker
        self._set_busy(True)
        self.progress_row.start("Processando...")
        worker.progress.connect(self.progress_row.update_progress)
        worker.succeeded.connect(lambda files: self._on_done(title, out_dir, files, empty_msg))
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        worker.start()

    def _on_done(self, title: str, out_dir: Path, files: list[Path], empty_msg: str) -> None:
        self.progress_row.finish()
        self._set_busy(False)
        self._worker = None
        if not files:
            QMessageBox.information(self, title, empty_msg)
            return
        show_output_success_dialog(
            self,
            title,
            f"{len(files)} arquivo(s) gerado(s) com sucesso em:\n{out_dir}",
            out_dir,
        )

    def _on_failed(self, err: str) -> None:
        self.progress_row.finish()
        self._set_busy(False)
        self._worker = None
        QMessageBox.critical(self, "Erro", f"Não foi possível concluir a operação:\n\n{err}")

    def _on_cancelled(self) -> None:
        self.progress_row.finish()
        self._set_busy(False)
        self._worker = None
        QMessageBox.information(self, "Cancelado", "Operação cancelada pelo usuário.")

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def _run_extract_images(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        fmt_map = {0: "original", 1: "png", 2: "jpeg", 3: "webp"}
        out_dir = self._resolve_out_dir("_imagens")
        worker = FunctionWorker(
            extract_embedded_images,
            self._pdf_path,
            output_dir=out_dir,
            output_format=fmt_map.get(self.combo_extract_fmt.currentIndex(), "original"),
            min_px=self.spin_min_px.value(),
            deduplicate=self.chk_dedup_imgs.isChecked(),
        )
        self._start_worker(
            worker,
            "Extração de imagens concluída",
            out_dir,
            "Nenhuma imagem embutida encontrada que atenda aos critérios mínimos de tamanho.",
        )

    def _run_pdf_to_images(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        fmt_map = {0: "png", 1: "jpeg", 2: "webp", 3: "tiff", 4: "bmp"}
        dpi_map = {0: 150, 1: 200, 2: 300, 3: 600}
        out_dir = self._resolve_out_dir("_paginas_img")
        worker = FunctionWorker(
            pdf_to_images,
            self._pdf_path,
            output_dir=out_dir,
            image_format=fmt_map.get(self.combo_render_fmt.currentIndex(), "png"),
            dpi=dpi_map.get(self.combo_dpi.currentIndex(), 300),
        )
        self._start_worker(worker, "Conversão para imagens concluída", out_dir, "Nenhuma página foi renderizada.")

    def _run_text_md(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        mode_map = {0: "md", 1: "txt", 2: "both"}
        out_dir = self._resolve_out_dir("_texto")
        worker = FunctionWorker(
            export_text_and_markdown,
            self._pdf_path,
            output_dir=out_dir,
            mode=mode_map.get(self.combo_doc_fmt.currentIndex(), "md"),
            export_md_images=self.chk_md_images.isChecked(),
            include_page_breaks=self.chk_md_page_breaks.isChecked(),
        )
        self._start_worker(worker, "Exportação TXT / Markdown concluída", out_dir, "Nenhum arquivo foi gerado.")

    def select_tab(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_zone.refresh_icon(mode, accent)
        self.btn_pick_out.setIcon(svg_icon("folder", p["text_primary"], 15))
        self.btn_extract_imgs.setIcon(svg_icon("images", p["accent_fg"], 16))
        self.btn_render_imgs.setIcon(svg_icon("file_image", p["accent_fg"], 16))
        self.btn_export_text.setIcon(svg_icon("file_text", p["accent_fg"], 16))
