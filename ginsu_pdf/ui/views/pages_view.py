"""Tela de Extrair Páginas e Remover Páginas de um PDF (conectada ao motor PyMuPDF)."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.organizer import extract_pages, remove_pages
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import ThemeMode, get_palette, get_preferred_output_dir, load_settings, remember_output_dir
from ginsu_pdf.ui.widgets import (
    CardFrame,
    DropZone,
    ProgressBarRow,
    ToolHeader,
    pick_output_dir,
    pick_save_pdf,
    show_output_success_dialog,
)
from ginsu_pdf.ui.workers import FunctionWorker


class PagesView(QWidget):
    """Extração (todas, específicas, ímpares, pares) e remoção de páginas."""

    def __init__(self, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pdf_path: str | None = None
        self._total_pages: int = 0
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Extrair & Remover Páginas",
                "Extraia páginas individuais, específicas, pares ou ímpares, ou remova páginas indesejadas preservando o arquivo original.",
            )
        )

        self.drop_zone = DropZone(
            title="Selecione um PDF",
            subtitle="Arraste o documento aqui ou clique para escolher",
            compact=True,
        )
        self.drop_zone.files_selected.connect(self._on_file_loaded)
        layout.addWidget(self.drop_zone)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_extract_tab(), "Extrair Páginas")
        self.tabs.addTab(self._build_remove_tab(), "Remover Páginas")
        self.tabs.setCurrentIndex(initial_tab)
        layout.addWidget(self.tabs, 1)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        layout.addWidget(self.progress_row)

    def _build_extract_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Modo de extração")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        self.rad_all = QRadioButton("Todas as páginas individualmente (1 PDF por página)")
        self.rad_specific = QRadioButton("Páginas específicas (ex.: 1, 3, 5-8, 12)")
        self.rad_odd = QRadioButton("Apenas páginas ímpares (1, 3, 5, ...)")
        self.rad_even = QRadioButton("Apenas páginas pares (2, 4, 6, ...)")
        self.rad_specific.setChecked(True)

        self.edit_extract_pages = QLineEdit()
        self.edit_extract_pages.setPlaceholderText("Digite as páginas: ex. 1, 3, 5-10")

        self.chk_separate_files = QCheckBox("Salvar cada página extraída como um arquivo PDF separado")

        for w in (
            self.rad_all,
            self.rad_specific,
            self.edit_extract_pages,
            self.rad_odd,
            self.rad_even,
            self.chk_separate_files,
        ):
            card.card_layout.addWidget(w)

        v.addWidget(card)

        out_row = QHBoxLayout()
        lbl_out = QLabel("Pasta de saída:")
        lbl_out.setProperty("role", "subtitle")
        s = load_settings()
        self.edit_extract_out = QLineEdit(s.default_output_dir or s.last_output_dir)
        self.edit_extract_out.setPlaceholderText("Mesma pasta do arquivo original (subpasta _extraido)")
        self.btn_extract_dir = QPushButton("Escolher...")
        self.btn_extract_dir.clicked.connect(self._pick_extract_dir)

        self.btn_extract = QPushButton("Extrair Páginas")
        self.btn_extract.setProperty("variant", "primary")
        self.btn_extract.setMinimumHeight(38)
        self.btn_extract.clicked.connect(self._run_extract)

        out_row.addWidget(lbl_out)
        out_row.addWidget(self.edit_extract_out, 1)
        out_row.addWidget(self.btn_extract_dir)
        out_row.addSpacing(8)
        out_row.addWidget(self.btn_extract)
        v.addLayout(out_row)
        v.addStretch()
        return tab

    def _build_remove_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Páginas a remover")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        sub = QLabel("Informe os números ou intervalos das páginas que devem ser excluídas do novo PDF.")
        sub.setProperty("role", "subtitle")
        card.card_layout.addWidget(sub)

        self.edit_remove_pages = QLineEdit()
        self.edit_remove_pages.setPlaceholderText("Ex.: 2, 4-6, 15")
        card.card_layout.addWidget(self.edit_remove_pages)

        v.addWidget(card)

        self.btn_remove = QPushButton("Remover Páginas e Salvar Novo PDF")
        self.btn_remove.setProperty("variant", "primary")
        self.btn_remove.setMinimumHeight(38)
        self.btn_remove.clicked.connect(self._run_remove)
        v.addWidget(self.btn_remove, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _on_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            with pymupdf.open(paths[0]) as doc:
                self._pdf_path = paths[0]
                self._total_pages = len(doc)
            size_mb = Path(paths[0]).stat().st_size / (1024 * 1024)
            self.drop_zone.set_file_info(
                Path(paths[0]).name,
                f"{self._total_pages} páginas  •  {size_mb:.2f} MB",
            )
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _pick_extract_dir(self) -> None:
        folder = pick_output_dir(self, "Selecionar pasta de saída", self.edit_extract_out.text().strip())
        if folder:
            self.edit_extract_out.setText(folder)

    def sync_output_dir(self, default_dir: str) -> None:
        if default_dir:
            self.edit_extract_out.setText(default_dir)

    def _start_worker(self, worker: FunctionWorker, on_success) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = worker
        self.progress_row.start("Processando...")
        self.btn_extract.setEnabled(False)
        self.btn_remove.setEnabled(False)
        worker.progress.connect(self.progress_row.update_progress)
        worker.succeeded.connect(lambda res: self._done(on_success, res))
        worker.failed.connect(self._failed)
        worker.cancelled.connect(self._cancelled)
        worker.start()

    def _done(self, cb, res) -> None:
        self.progress_row.finish()
        self.btn_extract.setEnabled(True)
        self.btn_remove.setEnabled(True)
        self._worker = None
        cb(res)

    def _failed(self, err: str) -> None:
        self.progress_row.finish()
        self.btn_extract.setEnabled(True)
        self.btn_remove.setEnabled(True)
        self._worker = None
        QMessageBox.critical(self, "Erro", f"Não foi possível concluir a operação:\n\n{err}")

    def _cancelled(self) -> None:
        self.progress_row.finish()
        self.btn_extract.setEnabled(True)
        self.btn_remove.setEnabled(True)
        self._worker = None
        QMessageBox.information(self, "Cancelado", "Operação cancelada pelo usuário.")

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def _run_extract(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        if self.rad_all.isChecked():
            mode = "all"
        elif self.rad_odd.isChecked():
            mode = "odd"
        elif self.rad_even.isChecked():
            mode = "even"
        else:
            mode = "specific"
            if not self.edit_extract_pages.text().strip():
                QMessageBox.warning(self, "Páginas não informadas", "Digite os números ou intervalos das páginas (ex.: 1, 3, 5-8).")
                return

        src = Path(self._pdf_path)
        custom_out = self.edit_extract_out.text().strip()
        if custom_out:
            remember_output_dir(custom_out)
            out_dir = Path(custom_out)
        else:
            out_dir = src.parent / f"{src.stem}_extraido"

        worker = FunctionWorker(
            extract_pages,
            self._pdf_path,
            mode=mode,
            output_dir=out_dir,
            page_spec=self.edit_extract_pages.text().strip(),
            separate_files=self.chk_separate_files.isChecked(),
        )
        self._start_worker(
            worker,
            lambda files: (
                show_output_success_dialog(
                    self,
                    "Extração concluída",
                    f"{len(files)} arquivo(s) PDF salvo(s) em:\n{out_dir}",
                    out_dir,
                )
                if files
                else QMessageBox.warning(self, "Nenhuma página", "Nenhuma página correspondeu ao filtro informado.")
            ),
        )

    def _run_remove(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        spec = self.edit_remove_pages.text().strip()
        if not spec:
            QMessageBox.warning(self, "Páginas não informadas", "Informe as páginas que deseja remover (ex.: 2, 4-6).")
            return
        src = Path(self._pdf_path)
        dest_path = pick_save_pdf(self, "Salvar novo PDF", f"{src.stem}_sem_paginas.pdf", fallback_dir=src.parent)
        if not dest_path:
            return

        worker = FunctionWorker(remove_pages, self._pdf_path, page_spec=spec, output_path=dest_path)
        self._start_worker(
            worker,
            lambda saved: show_output_success_dialog(
                self,
                "Páginas removidas",
                f"Novo PDF salvo com sucesso em:\n{saved}",
                saved.parent,
            ),
        )

    def select_tab(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_zone.refresh_icon(mode, accent)
        self.btn_extract_dir.setIcon(svg_icon("folder", p["text_primary"], 15))
        self.btn_extract.setIcon(svg_icon("file_output", p["accent_fg"], 16))
        self.btn_remove.setIcon(svg_icon("file_minus", p["accent_fg"], 16))
