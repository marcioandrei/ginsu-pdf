"""Tela de Scanner (WIA) para PDF e Impressão nativa de PDF."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.io_tools import (
    ScannerDeviceInfo,
    list_system_printers,
    list_wia_scanners,
    open_scanner_properties_dialog,
    print_pdf_document,
    scan_wia_pages,
)
from ginsu_pdf.core.organizer import images_to_pdf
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


class IoView(QWidget):
    """Criação de PDF a partir de Scanner (WIA) e Impressão direta de PDF."""

    send_pdf_to_ocr = Signal(str)

    def __init__(self, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._print_pdf_path: str | None = None
        self._scanners: list[ScannerDeviceInfo] = []
        self._scanned_images: list[Path] = []
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Scanner & Impressão",
                "Digitalize documentos diretamente para PDF via Windows WIA ou imprima PDFs com controle completo.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_scanner_tab(), "Scanner → PDF")
        self.tabs.addTab(self._build_print_tab(), "Imprimir PDF")
        self.tabs.setCurrentIndex(initial_tab)
        layout.addWidget(self.tabs, 1)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        layout.addWidget(self.progress_row)

        self._refresh_printers()

    def _build_scanner_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        row1 = QHBoxLayout()
        lbl_dev = QLabel("Dispositivo Scanner (WIA):")
        lbl_dev.setProperty("role", "subtitle")
        self.combo_scanner = QComboBox()
        self.combo_scanner.addItem("Clique em 'Detectar scanners' para listar dispositivos WIA", "")
        btn_refresh = QPushButton("Detectar scanners")
        btn_refresh.clicked.connect(self._refresh_scanners)
        self.btn_scanner_cfg = QPushButton("Configurar scanner...")
        self.btn_scanner_cfg.setToolTip("Abrir propriedades avançadas do scanner no Windows (WIA)")
        self.btn_scanner_cfg.clicked.connect(self._open_scanner_config)
        row1.addWidget(lbl_dev)
        row1.addWidget(self.combo_scanner, 1)
        row1.addWidget(btn_refresh)
        row1.addWidget(self.btn_scanner_cfg)
        card.card_layout.addLayout(row1)

        row2 = QHBoxLayout()
        lbl_color = QLabel("Modo de cor:")
        lbl_color.setProperty("role", "subtitle")
        self.combo_scan_color = QComboBox()
        self.combo_scan_color.addItems(["Colorido", "Escala de cinza", "Preto e branco (Texto)"])

        lbl_dpi = QLabel("Resolução:")
        lbl_dpi.setProperty("role", "subtitle")
        self.combo_scan_dpi = QComboBox()
        self.combo_scan_dpi.addItems(["150 DPI", "200 DPI", "300 DPI", "600 DPI"])
        self.combo_scan_dpi.setCurrentIndex(2)

        self.chk_adf = QCheckBox("Alimentador automático (ADF)")
        self.chk_duplex = QCheckBox("Frente e verso")

        row2.addWidget(lbl_color)
        row2.addWidget(self.combo_scan_color)
        row2.addSpacing(12)
        row2.addWidget(lbl_dpi)
        row2.addWidget(self.combo_scan_dpi)
        row2.addSpacing(12)
        row2.addWidget(self.chk_adf)
        row2.addWidget(self.chk_duplex)
        row2.addStretch()
        card.card_layout.addLayout(row2)
        v.addWidget(card)

        self.list_scanned = QListWidget()
        self.list_scanned.addItem("As páginas digitalizadas aparecerão aqui antes de gerar o PDF final.")
        v.addWidget(self.list_scanned, 1)

        btn_row = QHBoxLayout()
        btn_clear_scan = QPushButton("Limpar páginas")
        btn_clear_scan.setProperty("variant", "danger")
        btn_clear_scan.clicked.connect(self._clear_scanned)

        self.btn_scan_page = QPushButton("Digitalizar Página(s)")
        self.btn_scan_page.setProperty("variant", "primary")
        self.btn_scan_page.setMinimumHeight(38)
        self.btn_scan_page.clicked.connect(self._run_scan)

        self.btn_save_scan = QPushButton("Salvar PDF Digitalizado")
        self.btn_save_scan.setMinimumHeight(38)
        self.btn_save_scan.clicked.connect(lambda: self._save_scanned_pdf(send_to_ocr=False))

        self.btn_save_and_ocr = QPushButton("Salvar e Enviar para OCR")
        self.btn_save_and_ocr.setProperty("variant", "secondary")
        self.btn_save_and_ocr.setMinimumHeight(38)
        self.btn_save_and_ocr.setToolTip("Salva o PDF digitalizado e já o carrega na ferramenta OCR (Tesseract)")
        self.btn_save_and_ocr.clicked.connect(lambda: self._save_scanned_pdf(send_to_ocr=True))

        btn_row.addWidget(btn_clear_scan)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_scan_page)
        btn_row.addWidget(self.btn_save_scan)
        btn_row.addWidget(self.btn_save_and_ocr)
        v.addLayout(btn_row)
        return tab

    def _build_print_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        self.drop_print = DropZone(
            title="Selecione o PDF para imprimir",
            subtitle="Arraste o arquivo aqui ou clique para escolher",
            compact=True,
        )
        self.drop_print.files_selected.connect(self._on_print_file_loaded)
        v.addWidget(self.drop_print)

        card = CardFrame(padding=16)
        r1 = QHBoxLayout()
        lbl_p = QLabel("Impressora:")
        lbl_p.setProperty("role", "subtitle")
        self.combo_printer = QComboBox()
        btn_reload_p = QPushButton("Atualizar")
        btn_reload_p.clicked.connect(self._refresh_printers)
        lbl_c = QLabel("Cópias:")
        lbl_c.setProperty("role", "subtitle")
        self.spin_copies = QSpinBox()
        self.spin_copies.setRange(1, 999)
        self.spin_copies.setValue(1)
        r1.addWidget(lbl_p)
        r1.addWidget(self.combo_printer, 1)
        r1.addWidget(btn_reload_p)
        r1.addSpacing(12)
        r1.addWidget(lbl_c)
        r1.addWidget(self.spin_copies)
        card.card_layout.addLayout(r1)

        r2 = QHBoxLayout()
        lbl_rng = QLabel("Páginas:")
        lbl_rng.setProperty("role", "subtitle")
        self.edit_print_pages = QLineEdit()
        self.edit_print_pages.setPlaceholderText("Todas (ou ex.: 1-5, 8)")
        self.chk_print_duplex = QCheckBox("Imprimir frente e verso")
        self.chk_fit_page = QCheckBox("Ajustar à área imprimível")
        self.chk_fit_page.setChecked(True)
        r2.addWidget(lbl_rng)
        r2.addWidget(self.edit_print_pages, 1)
        r2.addWidget(self.chk_print_duplex)
        r2.addWidget(self.chk_fit_page)
        card.card_layout.addLayout(r2)
        v.addWidget(card)

        self.btn_print = QPushButton("Imprimir PDF")
        self.btn_print.setProperty("variant", "primary")
        self.btn_print.setMinimumHeight(38)
        self.btn_print.clicked.connect(self._run_print)
        v.addWidget(self.btn_print, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _refresh_scanners(self) -> None:
        self._scanners = list_wia_scanners()
        self.combo_scanner.clear()
        if not self._scanners:
            self.combo_scanner.addItem("Nenhum scanner WIA detectado", "")
            QMessageBox.information(
                self,
                "Nenhum scanner encontrado",
                "Nenhum scanner Windows WIA foi detectado. Verifique se o equipamento está ligado e conectado.",
            )
            return
        for dev in self._scanners:
            self.combo_scanner.addItem(dev.name, dev.device_id)

    def _open_scanner_config(self) -> None:
        dev_id = str(self.combo_scanner.currentData() or "")
        try:
            open_scanner_properties_dialog(dev_id or None)
        except Exception as exc:
            QMessageBox.warning(self, "Configuração do Scanner", f"Não foi possível abrir as propriedades do scanner:\n\n{exc}")

    def _refresh_printers(self) -> None:
        printers, default_name = list_system_printers()
        self.combo_printer.clear()
        if not printers:
            self.combo_printer.addItem("Nenhuma impressora instalada")
            return
        for name in printers:
            self.combo_printer.addItem(name)
        if default_name in printers:
            self.combo_printer.setCurrentText(default_name)

    def _on_print_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            with pymupdf.open(paths[0]) as doc:
                n = len(doc)
            self._print_pdf_path = paths[0]
            self.drop_print.set_file_info(Path(paths[0]).name, f"{n} páginas prontas para impressão")
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _clear_scanned(self) -> None:
        self._scanned_images.clear()
        self.list_scanned.clear()
        self.list_scanned.addItem("As páginas digitalizadas aparecerão aqui antes de gerar o PDF final.")

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def _run_scan(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        dev_id = str(self.combo_scanner.currentData() or "")
        color_map = {0: "color", 1: "gray", 2: "bw"}
        dpi_map = {0: 150, 1: 200, 2: 300, 3: 600}

        self._worker = FunctionWorker(
            scan_wia_pages,
            device_id=dev_id or None,
            color_mode=color_map.get(self.combo_scan_color.currentIndex(), "color"),
            dpi=dpi_map.get(self.combo_scan_dpi.currentIndex(), 300),
            use_adf=self.chk_adf.isChecked(),
            duplex=self.chk_duplex.isChecked(),
        )
        self.progress_row.start("Digitalizando...")
        self.btn_scan_page.setEnabled(False)
        self._worker.progress.connect(self.progress_row.update_progress)
        self._worker.succeeded.connect(self._on_scan_done)
        self._worker.failed.connect(self._on_scan_failed)
        self._worker.cancelled.connect(self._on_scan_cancelled)
        self._worker.start()

    def _on_scan_done(self, files: list[Path]) -> None:
        self.progress_row.finish()
        self.btn_scan_page.setEnabled(True)
        self._worker = None
        if not self._scanned_images:
            self.list_scanned.clear()
        for f in files:
            self._scanned_images.append(f)
            item = QListWidgetItem(f"Página digitalizada #{len(self._scanned_images)}  —  {f.name}")
            item.setData(Qt.ItemDataRole.UserRole, str(f))
            self.list_scanned.addItem(item)

    def _on_scan_failed(self, err: str) -> None:
        self.progress_row.finish()
        self.btn_scan_page.setEnabled(True)
        self._worker = None
        QMessageBox.warning(self, "Scanner WIA", f"Não foi possível digitalizar:\n\n{err}")

    def _on_scan_cancelled(self) -> None:
        self.progress_row.finish()
        self.btn_scan_page.setEnabled(True)
        self._worker = None

    def _save_scanned_pdf(self, send_to_ocr: bool = False) -> None:
        if not self._scanned_images:
            QMessageBox.warning(self, "Sem páginas", "Digitalize ao menos uma página antes de salvar o PDF.")
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Salvar PDF digitalizado", "documento_digitalizado.pdf", "Arquivos PDF (*.pdf)")
        if not dest:
            return
        try:
            saved = images_to_pdf(self._scanned_images, dest, page_size="original", margin_mm=0.0)
            if send_to_ocr:
                self.send_pdf_to_ocr.emit(str(saved))
                return

            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Information)
            box.setWindowTitle("PDF digitalizado salvo")
            box.setText(f"PDF criado com {len(self._scanned_images)} página(s) em:\n{saved}")
            btn_ocr = box.addButton("Enviar para OCR", QMessageBox.ButtonRole.ActionRole)
            btn_open = box.addButton("Abrir pasta de destino", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Fechar", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is btn_ocr:
                self.send_pdf_to_ocr.emit(str(saved))
            elif box.clickedButton() is btn_open:
                from ginsu_pdf.ui.widgets import open_folder_in_explorer

                open_folder_in_explorer(saved.parent, select_file=saved)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar PDF", str(exc))

    def _run_print(self) -> None:
        if not self._print_pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um PDF para imprimir.")
            return
        printer_name = self.combo_printer.currentText().strip()
        if not printer_name or printer_name == "Nenhuma impressora instalada":
            QMessageBox.warning(self, "Sem impressora", "Nenhuma impressora disponível foi selecionada.")
            return
        try:
            count = print_pdf_document(
                self._print_pdf_path,
                printer_name=printer_name,
                copies=self.spin_copies.value(),
                page_spec=self.edit_print_pages.text().strip(),
                duplex=self.chk_print_duplex.isChecked(),
                fit_to_page=self.chk_fit_page.isChecked(),
            )
            QMessageBox.information(
                self,
                "Impressão enviada",
                f"{count} página(s) enviada(s) para a impressora '{printer_name}'.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Erro na impressão", f"Não foi possível imprimir o documento:\n\n{exc}")

    def select_tab(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_print.refresh_icon(mode, accent)
        self.btn_scanner_cfg.setIcon(svg_icon("sliders", p["text_primary"], 15))
        self.btn_scan_page.setIcon(svg_icon("scanner", p["accent_fg"], 16))
        self.btn_save_and_ocr.setIcon(svg_icon("scan_text", p["text_primary"], 15))
        self.btn_print.setIcon(svg_icon("printer", p["accent_fg"], 16))
