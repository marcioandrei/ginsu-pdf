"""Tela de Otimização & Processamento conectada: OCR (Tesseract), Comprimir PDF e Achatar PDF."""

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
    QRadioButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.optimizer import (
    CompressResult,
    compress_pdf,
    find_tesseract_executable,
    flatten_pdf,
    list_tesseract_languages,
    run_ocr_pdf,
)
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import AppSettings, ThemeMode, get_palette, get_preferred_output_dir
from ginsu_pdf.ui.widgets import (
    CardFrame,
    DropZone,
    ProgressBarRow,
    ToolHeader,
    pick_save_pdf,
    show_output_success_dialog,
)
from ginsu_pdf.ui.workers import FunctionWorker


def _fmt_size(num_bytes: int) -> str:
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


class OptimizeView(QWidget):
    """OCR multi-idioma (Tesseract), compressão inteligente e achatamento de PDFs."""

    def __init__(self, settings: AppSettings, initial_tab: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._pdf_path: str | None = None
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "OCR, Comprimir & Achatar PDF",
                "Torne PDFs digitalizados pesquisáveis com Tesseract OCR, reduza o tamanho do arquivo ou achate formulários e camadas.",
            )
        )

        self.drop_zone = DropZone(
            title="Selecione um PDF para processar",
            subtitle="O arquivo original nunca será sobrescrito por padrão",
            compact=True,
        )
        self.drop_zone.files_selected.connect(self._on_file_loaded)
        layout.addWidget(self.drop_zone)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_ocr_tab(), "OCR (Tesseract)")
        self.tabs.addTab(self._build_compress_tab(), "Comprimir PDF")
        self.tabs.addTab(self._build_flatten_tab(), "Achatar PDF")
        self.tabs.setCurrentIndex(initial_tab)
        layout.addWidget(self.tabs, 1)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        layout.addWidget(self.progress_row)

    def _build_ocr_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        hdr = QHBoxLayout()
        lbl = QLabel("Reconhecimento Óptico de Caracteres (Tesseract)")
        lbl.setProperty("role", "cardTitle")

        exe = find_tesseract_executable()
        langs_avail = list_tesseract_languages() if exe else []
        self.lbl_tess_status = QLabel(
            f"Tesseract pronto ({len(langs_avail)} idiomas)" if exe else "Tesseract não encontrado"
        )
        self.lbl_tess_status.setProperty("role", "badgeSuccess" if exe else "badgeWarn")
        hdr.addWidget(lbl)
        hdr.addStretch()
        hdr.addWidget(self.lbl_tess_status)
        card.card_layout.addLayout(hdr)

        lang_row = QHBoxLayout()
        lbl_lang = QLabel("Idiomas rápidos:")
        lbl_lang.setProperty("role", "subtitle")
        self.chk_por = QCheckBox("Português (por)")
        self.chk_por.setChecked("por" in self._settings.ocr_languages)
        self.chk_eng = QCheckBox("Inglês (eng)")
        self.chk_eng.setChecked("eng" in self._settings.ocr_languages)
        self.chk_spa = QCheckBox("Espanhol (spa)")
        self.chk_fra = QCheckBox("Francês (fra)")
        self.chk_deu = QCheckBox("Alemão (deu)")
        self.chk_ita = QCheckBox("Italiano (ita)")
        lang_row.addWidget(lbl_lang)
        for c in (self.chk_por, self.chk_eng, self.chk_spa, self.chk_fra, self.chk_deu, self.chk_ita):
            lang_row.addWidget(c)
        lang_row.addStretch()
        card.card_layout.addLayout(lang_row)

        extra_row = QHBoxLayout()
        lbl_extra = QLabel("Outros idiomas (códigos Tesseract):")
        lbl_extra.setProperty("role", "subtitle")
        self.edit_extra_langs = QLineEdit()
        self.edit_extra_langs.setPlaceholderText("Opcional: ex. lat, grc, jpn (separados por vírgula ou +)")
        extra_row.addWidget(lbl_extra)
        extra_row.addWidget(self.edit_extra_langs, 1)
        card.card_layout.addLayout(extra_row)

        suf_row = QHBoxLayout()
        lbl_suf = QLabel("Terminação do arquivo salvo:")
        lbl_suf.setProperty("role", "subtitle")
        self.edit_ocr_suffix = QLineEdit(self._settings.ocr_suffix)
        self.edit_ocr_suffix.setFixedWidth(180)
        self.edit_ocr_suffix.setPlaceholderText("_ocr")
        lbl_ex = QLabel(f"Ex.: documento.pdf → documento{self._settings.ocr_suffix or '_ocr'}.pdf")
        lbl_ex.setProperty("role", "muted")
        self.edit_ocr_suffix.textChanged.connect(
            lambda t: lbl_ex.setText(f"Ex.: documento.pdf → documento{t or '_ocr'}.pdf")
        )
        suf_row.addWidget(lbl_suf)
        suf_row.addWidget(self.edit_ocr_suffix)
        suf_row.addWidget(lbl_ex)
        suf_row.addStretch()
        card.card_layout.addLayout(suf_row)

        self.chk_skip_text = QCheckBox("Pular páginas que já contêm texto selecionável")
        self.chk_skip_text.setChecked(True)
        card.card_layout.addWidget(self.chk_skip_text)

        v.addWidget(card)
        self.btn_ocr = QPushButton("Executar OCR e Salvar PDF")
        self.btn_ocr.setProperty("variant", "primary")
        self.btn_ocr.setMinimumHeight(38)
        self.btn_ocr.clicked.connect(self._run_ocr)
        v.addWidget(self.btn_ocr, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _build_compress_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Perfil de compressão")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        self.rad_comp_web = QRadioButton("Máxima compressão — Web / E-mail (menor tamanho)")
        self.rad_comp_ebook = QRadioButton("Equilibrado — Leitura / E-book (recomendado)")
        self.rad_comp_ebook.setChecked(True)
        self.rad_comp_print = QRadioButton("Alta qualidade — Impressão (preserva máxima nitidez)")
        for r in (self.rad_comp_web, self.rad_comp_ebook, self.rad_comp_print):
            card.card_layout.addWidget(r)

        self.chk_strip_meta = QCheckBox("Remover metadados ocultos e miniaturas embutidas para economizar espaço")
        self.chk_strip_meta.setChecked(True)
        card.card_layout.addWidget(self.chk_strip_meta)

        self.lbl_compress_result = QLabel("")
        self.lbl_compress_result.setProperty("role", "badgeSuccess")
        self.lbl_compress_result.setVisible(False)
        card.card_layout.addWidget(self.lbl_compress_result, 0, Qt.AlignmentFlag.AlignLeft)

        v.addWidget(card)
        self.btn_compress = QPushButton("Comprimir PDF")
        self.btn_compress.setProperty("variant", "primary")
        self.btn_compress.setMinimumHeight(38)
        self.btn_compress.clicked.connect(self._run_compress)
        v.addWidget(self.btn_compress, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _build_flatten_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = CardFrame(padding=16)
        lbl = QLabel("Modo de achatamento (Flatten)")
        lbl.setProperty("role", "cardTitle")
        card.card_layout.addWidget(lbl)

        self.rad_flat_forms = QRadioButton("Achatar formulários, assinaturas e anotações (mantém texto vetorial selecionável)")
        self.rad_flat_forms.setChecked(True)
        self.rad_flat_raster = QRadioButton("Rasterizar páginas completas (converte tudo em imagem — proteção máxima contra edição)")
        card.card_layout.addWidget(self.rad_flat_forms)
        card.card_layout.addWidget(self.rad_flat_raster)

        dpi_row = QHBoxLayout()
        lbl_dpi = QLabel("Resolução da rasterização (se aplicável):")
        lbl_dpi.setProperty("role", "subtitle")
        self.combo_flat_dpi = QComboBox()
        self.combo_flat_dpi.addItems(["150 DPI", "200 DPI", "300 DPI"])
        self.combo_flat_dpi.setCurrentIndex(1)
        dpi_row.addWidget(lbl_dpi)
        dpi_row.addWidget(self.combo_flat_dpi)
        dpi_row.addStretch()
        card.card_layout.addLayout(dpi_row)

        v.addWidget(card)
        self.btn_flatten = QPushButton("Achatar PDF")
        self.btn_flatten.setProperty("variant", "primary")
        self.btn_flatten.setMinimumHeight(38)
        self.btn_flatten.clicked.connect(self._run_flatten)
        v.addWidget(self.btn_flatten, 0, Qt.AlignmentFlag.AlignRight)
        v.addStretch()
        return tab

    def _on_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            with pymupdf.open(paths[0]) as doc:
                n = len(doc)
            self._pdf_path = paths[0]
            size_str = _fmt_size(Path(paths[0]).stat().st_size)
            self.drop_zone.set_file_info(Path(paths[0]).name, f"{n} páginas  •  {size_str}")
            self.lbl_compress_result.setVisible(False)
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _set_busy(self, busy: bool) -> None:
        for b in (self.btn_ocr, self.btn_compress, self.btn_flatten):
            b.setEnabled(not busy)

    def _start_worker(self, worker: FunctionWorker, on_success) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = worker
        self._set_busy(True)
        self.progress_row.start("Processando...")
        worker.progress.connect(self.progress_row.update_progress)
        worker.succeeded.connect(lambda res: self._on_done(on_success, res))
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        worker.start()

    def _on_done(self, cb, res) -> None:
        self.progress_row.finish()
        self._set_busy(False)
        self._worker = None
        cb(res)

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

    def _collect_ocr_langs(self) -> list[str]:
        langs: list[str] = []
        for chk, code in (
            (self.chk_por, "por"),
            (self.chk_eng, "eng"),
            (self.chk_spa, "spa"),
            (self.chk_fra, "fra"),
            (self.chk_deu, "deu"),
            (self.chk_ita, "ita"),
        ):
            if chk.isChecked():
                langs.append(code)
        extra = self.edit_extra_langs.text().replace("+", ",")
        for tok in extra.split(","):
            t = tok.strip()
            if t and t not in langs:
                langs.append(t)
        return langs or ["por", "eng"]

    def _run_ocr(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        langs = self._collect_ocr_langs()
        suffix = self.edit_ocr_suffix.text().strip() or "_ocr"
        pref_out = get_preferred_output_dir(Path(self._pdf_path).parent)
        out_dir = Path(pref_out) if pref_out else Path(self._pdf_path).parent
        worker = FunctionWorker(
            run_ocr_pdf,
            self._pdf_path,
            languages=langs,
            suffix=suffix,
            output_dir=out_dir,
            skip_pages_with_text=self.chk_skip_text.isChecked(),
            never_overwrite=self._settings.never_overwrite,
        )

        def _done_ocr(res: tuple[Path, int, int]) -> None:
            saved, done_n, skipped_n = res
            show_output_success_dialog(
                self,
                "OCR concluído",
                f"PDF pesquisável salvo em:\n{saved}\n\n"
                f"Páginas processadas com OCR: {done_n}\n"
                f"Páginas mantidas (já tinham texto): {skipped_n}",
                saved.parent,
            )

        self._start_worker(worker, _done_ocr)

    def _run_compress(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        src = Path(self._pdf_path)
        dest = pick_save_pdf(self, "Salvar PDF comprimido", f"{src.stem}_comprimido.pdf", fallback_dir=src.parent)
        if not dest:
            return
        profile = "web" if self.rad_comp_web.isChecked() else ("print" if self.rad_comp_print.isChecked() else "ebook")
        worker = FunctionWorker(
            compress_pdf,
            self._pdf_path,
            output_path=dest,
            profile=profile,
            strip_metadata=self.chk_strip_meta.isChecked(),
            never_overwrite=self._settings.never_overwrite,
        )

        def _done_comp(res: CompressResult) -> None:
            summary = (
                f"Antes: {_fmt_size(res.original_bytes)}  →  "
                f"Depois: {_fmt_size(res.compressed_bytes)}  ({res.reduction_pct:+.1f}%)"
            )
            self.lbl_compress_result.setText(summary)
            self.lbl_compress_result.setVisible(True)
            show_output_success_dialog(
                self,
                "Compressão concluída",
                f"PDF salvo em:\n{res.output_path}\n\n{summary}",
                res.output_path.parent,
            )

        self._start_worker(worker, _done_comp)

    def _run_flatten(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        src = Path(self._pdf_path)
        dest = pick_save_pdf(self, "Salvar PDF achatado", f"{src.stem}_achatado.pdf", fallback_dir=src.parent)
        if not dest:
            return
        mode = "forms" if self.rad_flat_forms.isChecked() else "raster"
        dpi_map = {0: 150, 1: 200, 2: 300}
        worker = FunctionWorker(
            flatten_pdf,
            self._pdf_path,
            output_path=dest,
            mode=mode,
            dpi=dpi_map.get(self.combo_flat_dpi.currentIndex(), 200),
            never_overwrite=self._settings.never_overwrite,
        )
        self._start_worker(
            worker,
            lambda saved: show_output_success_dialog(
                self,
                "PDF achatado com sucesso",
                f"Arquivo salvo em:\n{saved}",
                saved.parent,
            ),
        )

    def sync_ocr_suffix(self, suffix: str) -> None:
        self.edit_ocr_suffix.setText(suffix)

    def select_tab(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_zone.refresh_icon(mode, accent)
        self.btn_ocr.setIcon(svg_icon("scan_text", p["accent_fg"], 16))
        self.btn_compress.setIcon(svg_icon("minimize", p["accent_fg"], 16))
        self.btn_flatten.setIcon(svg_icon("stamp", p["accent_fg"], 16))
