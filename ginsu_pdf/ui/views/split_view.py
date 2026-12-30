"""Tela principal da ferramenta de Dividir PDF (Prioridade #1) conectada ao motor PyMuPDF."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.splitter import (
    BlankPageInfo,
    BookmarkEntry,
    KeywordHit,
    SplitPart,
    build_blank_split_parts,
    build_bookmark_parts,
    build_keyword_split_parts,
    build_page_count_parts,
    detect_blank_pages,
    detect_keyword_pages,
    export_parts,
    get_bookmarks,
    split_by_size,
)
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import AppSettings, ThemeMode, get_palette, get_preferred_output_dir, remember_output_dir
from ginsu_pdf.ui.widgets import CardFrame, DropZone, PageThumbPreview, ToolHeader, open_folder_in_explorer, pick_output_dir
from ginsu_pdf.ui.workers import FunctionWorker


class RangeRowWidget(QFrame):
    """Linha de um intervalo de divisão com miniaturas da página inicial e final."""

    removed = Signal(object)

    def __init__(
        self,
        index: int,
        start_page: int,
        end_page: int,
        total_pages: int,
        pdf_path: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("subcard", True)
        self._index = index
        self._pdf_path = pdf_path
        self._total_pages = max(1, total_pages)

        # Debounce apenas para atualizar as miniaturas sem atrapalhar a digitação
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(260)
        self._preview_timer.timeout.connect(self._refresh_previews_from_text)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(14)

        # Miniatura inicial -> Miniatura final
        thumbs_box = QHBoxLayout()
        thumbs_box.setSpacing(6)
        self.thumb_start = PageThumbPreview(f"Início {start_page}", width=64, height=84)
        arrow = QLabel("→")
        arrow.setProperty("role", "title")
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_end = PageThumbPreview(f"Fim {end_page}", width=64, height=84)
        thumbs_box.addWidget(self.thumb_start)
        thumbs_box.addWidget(arrow)
        thumbs_box.addWidget(self.thumb_end)
        root.addLayout(thumbs_box)

        # Controles do intervalo
        controls = QVBoxLayout()
        controls.setSpacing(8)

        header_row = QHBoxLayout()
        self.lbl_index = QLabel(f"Intervalo #{index}")
        self.lbl_index.setProperty("role", "cardTitle")
        self.lbl_count = QLabel("")
        self.lbl_count.setProperty("role", "badge")
        self.lbl_output_preview = QLabel("")
        self.lbl_output_preview.setProperty("role", "muted")
        header_row.addWidget(self.lbl_index)
        header_row.addWidget(self.lbl_count)
        header_row.addSpacing(6)
        header_row.addWidget(self.lbl_output_preview, 1)
        controls.addLayout(header_row)

        fields_row = QHBoxLayout()
        fields_row.setSpacing(10)

        lbl_from = QLabel("Página inicial:")
        lbl_from.setProperty("role", "subtitle")
        self.spin_start = QSpinBox()
        self.spin_start.setRange(1, self._total_pages)
        self.spin_start.setValue(min(start_page, self._total_pages))
        self.spin_start.setKeyboardTracking(False)
        self.spin_start.setFixedWidth(92)

        lbl_to = QLabel("Página final:")
        lbl_to.setProperty("role", "subtitle")
        self.spin_end = QSpinBox()
        self.spin_end.setRange(1, self._total_pages)
        self.spin_end.setValue(min(max(start_page, end_page), self._total_pages))
        self.spin_end.setKeyboardTracking(False)
        self.spin_end.setFixedWidth(92)

        fields_row.addWidget(lbl_from)
        fields_row.addWidget(self.spin_start)
        fields_row.addSpacing(8)
        fields_row.addWidget(lbl_to)
        fields_row.addWidget(self.spin_end)
        fields_row.addStretch()
        controls.addLayout(fields_row)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        self.combo_name_mode = QComboBox()
        self.combo_name_mode.addItems(["Nome original + sufixo", "Nome personalizado"])
        self.combo_name_mode.setFixedWidth(182)

        self.edit_name = QLineEdit()
        self.edit_name.setText(f"_parte{index:02d}")
        self.edit_name.setPlaceholderText("Ex.: _cap01")

        name_row.addWidget(self.combo_name_mode)
        name_row.addWidget(self.edit_name, 1)
        controls.addLayout(name_row)

        root.addLayout(controls, 1)

        # Botão remover
        self.btn_remove = QPushButton()
        self.btn_remove.setProperty("variant", "danger")
        self.btn_remove.setFixedSize(34, 34)
        self.btn_remove.setToolTip("Remover este intervalo")
        self.btn_remove.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_remove.clicked.connect(lambda: self.removed.emit(self))
        root.addWidget(self.btn_remove, 0, Qt.AlignmentFlag.AlignTop)

        # Sinais: não sobrescreve o texto durante a digitação!
        self.spin_start.valueChanged.connect(self._on_value_committed)
        self.spin_end.valueChanged.connect(self._on_value_committed)
        self.spin_start.editingFinished.connect(self._normalize_bounds)
        self.spin_end.editingFinished.connect(self._normalize_bounds)
        self.spin_start.lineEdit().textEdited.connect(lambda _t: self._preview_timer.start())
        self.spin_end.lineEdit().textEdited.connect(lambda _t: self._preview_timer.start())
        self.combo_name_mode.currentIndexChanged.connect(self._on_name_mode_changed)
        self.edit_name.textChanged.connect(self._update_output_preview)

        self._refresh_previews(self.spin_start.value(), self.spin_end.value())
        self._update_output_preview()

    def set_index(self, idx: int) -> None:
        self._index = idx
        self.lbl_index.setText(f"Intervalo #{idx}")
        self._update_output_preview()

    def set_pdf_context(self, pdf_path: str | None, total_pages: int) -> None:
        self._pdf_path = pdf_path
        self._total_pages = max(1, total_pages)
        self.spin_start.blockSignals(True)
        self.spin_end.blockSignals(True)
        self.spin_start.setMaximum(self._total_pages)
        self.spin_end.setMaximum(self._total_pages)
        if self.spin_start.value() > self._total_pages:
            self.spin_start.setValue(1)
        if self.spin_end.value() > self._total_pages:
            self.spin_end.setValue(self._total_pages)
        self.spin_start.blockSignals(False)
        self.spin_end.blockSignals(False)
        self._refresh_previews(self.spin_start.value(), self.spin_end.value())
        self._update_output_preview()

    def refresh_icons(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.btn_remove.setIcon(svg_icon("trash", p["danger_text"], 16))

    def _on_name_mode_changed(self, idx: int) -> None:
        if idx == 0:
            self.edit_name.setPlaceholderText("Ex.: _cap01")
            if not self.edit_name.text().strip():
                self.edit_name.setText(f"_parte{self._index:02d}")
        else:
            self.edit_name.setPlaceholderText(f"Ex.: Capitulo_{self._index:02d} (sem .pdf)")
        self._update_output_preview()

    def get_output_filename(self) -> str:
        base_stem = Path(self._pdf_path).stem if self._pdf_path else "documento"
        raw = self.edit_name.text().strip()
        if raw.lower().endswith(".pdf"):
            raw = raw[:-4]
        if self.combo_name_mode.currentIndex() == 0:
            suffix = raw if raw else f"_parte{self._index:02d}"
            return f"{base_stem}{suffix}.pdf"
        custom = raw if raw else f"{base_stem}_parte{self._index:02d}"
        return f"{custom}.pdf"

    def to_split_part(self) -> SplitPart:
        self.spin_start.interpretText()
        self.spin_end.interpretText()
        s = self.spin_start.value()
        e = self.spin_end.value()
        if e < s:
            s, e = e, s
        return SplitPart(start_page=s, end_page=e, filename=self.get_output_filename(), label=f"Intervalo #{self._index}")

    def _update_output_preview(self) -> None:
        self.lbl_output_preview.setText(f"Arquivo: {self.get_output_filename()}")

    def _on_value_committed(self) -> None:
        self._refresh_previews(self.spin_start.value(), self.spin_end.value())

    def _normalize_bounds(self) -> None:
        s = self.spin_start.value()
        e = self.spin_end.value()
        if e < s:
            if self.sender() is self.spin_start:
                self.spin_end.blockSignals(True)
                self.spin_end.setValue(s)
                self.spin_end.blockSignals(False)
                e = s
            else:
                self.spin_start.blockSignals(True)
                self.spin_start.setValue(e)
                self.spin_start.blockSignals(False)
                s = e
        self._refresh_previews(s, e)

    def _refresh_previews_from_text(self) -> None:
        s_txt = self.spin_start.lineEdit().text().strip()
        e_txt = self.spin_end.lineEdit().text().strip()
        s = int(s_txt) if s_txt.isdigit() else self.spin_start.value()
        e = int(e_txt) if e_txt.isdigit() else self.spin_end.value()
        s = max(1, min(self._total_pages, s))
        e = max(1, min(self._total_pages, e))
        self._refresh_previews(s, e)

    def _refresh_previews(self, s: int, e: int) -> None:
        if e < s:
            self.lbl_count.setText("Intervalo invertido")
            self.lbl_count.setProperty("role", "badgeWarn")
        else:
            count = e - s + 1
            self.lbl_count.setText(f"{count} página{'s' if count != 1 else ''}")
            self.lbl_count.setProperty("role", "badge")
        self.lbl_count.style().unpolish(self.lbl_count)
        self.lbl_count.style().polish(self.lbl_count)
        self.thumb_start.set_page(s, self._pdf_path, "Início")
        self.thumb_end.set_page(e, self._pdf_path, "Fim")


class SplitView(QWidget):
    """Interface completa da ferramenta Dividir PDF com os 6 modos totalmente funcionais."""

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._mode: ThemeMode = settings.theme_mode
        self._accent: str = settings.accent
        self._pdf_path: str | None = None
        self._total_pages: int = 24
        self._file_size_mb: float = 0.0
        self._range_rows: list[RangeRowWidget] = []
        self._worker: FunctionWorker | None = None
        self._last_output_dir: Path | None = None
        self._blanks_analyzed_for: str | None = None
        self._keywords_analyzed_for: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Dividir PDF",
                "Corte documentos com precisão por intervalos com miniaturas, capítulos, páginas em branco, palavras-chave, tamanho ou quantidade de páginas.",
                badge_text="Ferramenta Principal",
            )
        )

        # Seleção de arquivo PDF
        self.drop_zone = DropZone(
            title="Selecione ou arraste um PDF para dividir",
            subtitle="Ao carregar um PDF real, as miniaturas e capítulos serão exibidos automaticamente",
            compact=True,
        )
        self.drop_zone.files_selected.connect(self._on_file_loaded)
        layout.addWidget(self.drop_zone)

        # Abas dos 6 modos de divisão
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_ranges_tab(), "Intervalos")
        self.tabs.addTab(self._build_bookmarks_tab(), "Capítulos")
        self.tabs.addTab(self._build_blank_tab(), "Pág. em Branco")
        self.tabs.addTab(self._build_keywords_tab(), "Palavras-chave")
        self.tabs.addTab(self._build_size_tab(), "Por Tamanho")
        self.tabs.addTab(self._build_count_tab(), "Por Quantidade")
        layout.addWidget(self.tabs, 1)

        # Barra inferior de exportação + progresso
        action_bar = CardFrame(padding=12)

        # Linha de progresso (oculta quando ocioso)
        self.progress_widget = QWidget()
        prog_row = QHBoxLayout(self.progress_widget)
        prog_row.setContentsMargins(0, 0, 0, 6)
        prog_row.setSpacing(10)
        self.lbl_progress = QLabel("Processando...")
        self.lbl_progress.setProperty("role", "subtitle")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedWidth(220)
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setProperty("variant", "danger")
        self.btn_cancel.clicked.connect(self._cancel_worker)
        prog_row.addWidget(self.lbl_progress, 1)
        prog_row.addWidget(self.progress_bar)
        prog_row.addWidget(self.btn_cancel)
        self.progress_widget.setVisible(False)
        action_bar.card_layout.addWidget(self.progress_widget)

        bar_row = QHBoxLayout()
        bar_row.setSpacing(10)

        lbl_out = QLabel("Pasta de saída:")
        lbl_out.setProperty("role", "subtitle")
        initial_out = settings.default_output_dir or settings.last_output_dir
        self.edit_output = QLineEdit(initial_out)
        self.edit_output.setPlaceholderText("Mesma pasta do arquivo original (subpasta _dividido)")
        self.btn_browse_out = QPushButton("Escolher...")
        self.btn_browse_out.clicked.connect(self._choose_output_dir)

        self.btn_export = QPushButton("Exportar Divisão")
        self.btn_export.setProperty("variant", "primary")
        self.btn_export.setMinimumHeight(38)
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.clicked.connect(self._run_export)

        bar_row.addWidget(lbl_out)
        bar_row.addWidget(self.edit_output, 1)
        bar_row.addWidget(self.btn_browse_out)
        bar_row.addSpacing(10)
        bar_row.addWidget(self.btn_export)
        action_bar.card_layout.addLayout(bar_row)
        layout.addWidget(action_bar)

        # 2 intervalos iniciais
        self._add_range_row(1, 5)
        self._add_range_row(6, 12)

    # ------------------------------------------------------------------
    # Construção das 6 abas
    # ------------------------------------------------------------------

    def _build_ranges_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        top = QHBoxLayout()
        info = QLabel("Defina quantos intervalos desejar. As miniaturas da página inicial e final atualizam automaticamente.")
        info.setProperty("role", "subtitle")
        info.setWordWrap(True)
        self.btn_add_range = QPushButton("Adicionar intervalo")
        self.btn_add_range.setProperty("variant", "primary")
        self.btn_add_range.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_range.clicked.connect(self._add_next_range)
        top.addWidget(info, 1)
        top.addWidget(self.btn_add_range)
        v.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.ranges_container = QWidget()
        self.ranges_layout = QVBoxLayout(self.ranges_container)
        self.ranges_layout.setContentsMargins(0, 0, 6, 0)
        self.ranges_layout.setSpacing(10)
        self.ranges_layout.addStretch()
        scroll.setWidget(self.ranges_container)
        v.addWidget(scroll, 1)
        return tab

    def _build_bookmarks_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        row = QHBoxLayout()
        lbl = QLabel("Nível da hierarquia do sumário (bookmarks):")
        lbl.setProperty("role", "subtitle")
        self.combo_bookmark_level = QComboBox()
        self.combo_bookmark_level.addItems(["Nível 1 (Capítulos principais)", "Nível 2 (Seções)", "Todos os níveis"])
        self.combo_bookmark_level.currentIndexChanged.connect(self._reload_bookmarks_list)
        self.chk_bookmark_names = QCheckBox("Usar o título do capítulo como nome do arquivo")
        self.chk_bookmark_names.setChecked(True)
        row.addWidget(lbl)
        row.addWidget(self.combo_bookmark_level)
        row.addSpacing(12)
        row.addWidget(self.chk_bookmark_names)
        row.addStretch()
        v.addLayout(row)

        self.list_bookmarks = QListWidget()
        self.list_bookmarks.addItem("Carregue um PDF para listar automaticamente os capítulos/marcadores.")
        v.addWidget(self.list_bookmarks, 1)

        hint = QLabel("Marque ou desmarque os capítulos que deseja usar como pontos de divisão.")
        hint.setProperty("role", "muted")
        v.addWidget(hint)
        return tab

    def _build_blank_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        desc = QLabel("Detecta páginas em branco usadas como separadores de documentos (ideal para lotes digitalizados).")
        desc.setProperty("role", "subtitle")
        desc.setWordWrap(True)
        v.addWidget(desc)

        sens_row = QHBoxLayout()
        lbl_s = QLabel("Tolerância de tinta/ruído:")
        lbl_s.setProperty("role", "subtitle")
        self.slider_blank = QSlider(Qt.Orientation.Horizontal)
        self.slider_blank.setRange(0, 40)  # 0.00% a 2.00% em passos de 0.05%
        self.slider_blank.setValue(3)      # 0.15% padrão
        self.lbl_blank_val = QLabel("0,15% de pixels escuros")
        self.lbl_blank_val.setProperty("role", "badge")
        self.slider_blank.valueChanged.connect(
            lambda val: self.lbl_blank_val.setText(f"{val * 0.05:.2f}% de pixels escuros".replace(".", ","))
        )
        sens_row.addWidget(lbl_s)
        sens_row.addWidget(self.slider_blank, 1)
        sens_row.addWidget(self.lbl_blank_val)
        v.addLayout(sens_row)

        opts_row = QHBoxLayout()
        self.chk_ignore_margins = QCheckBox("Ignorar cabeçalho/rodapé (10%)")
        self.chk_ignore_margins.setChecked(True)
        self.chk_discard_blank = QCheckBox("Descartar páginas em branco nos PDFs gerados")
        self.chk_discard_blank.setChecked(True)
        self.btn_scan_blank = QPushButton("Analisar páginas em branco")
        self.btn_scan_blank.setProperty("variant", "primary")
        self.btn_scan_blank.clicked.connect(self._analyze_blank_pages)
        opts_row.addWidget(self.chk_ignore_margins)
        opts_row.addSpacing(12)
        opts_row.addWidget(self.chk_discard_blank)
        opts_row.addStretch()
        opts_row.addWidget(self.btn_scan_blank)
        v.addLayout(opts_row)

        self.list_blank_preview = QListWidget()
        self.list_blank_preview.addItem("Clique em 'Analisar páginas em branco' para localizar os separadores antes de exportar.")
        v.addWidget(self.list_blank_preview, 1)
        return tab

    def _build_keywords_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        desc = QLabel(
            "Identifica automaticamente pontos de divisão procurando termos como 'Capítulo' ou 'Chapter' no texto das páginas."
        )
        desc.setProperty("role", "subtitle")
        desc.setWordWrap(True)
        v.addWidget(desc)

        kw_row = QHBoxLayout()
        lbl_kw = QLabel("Palavras-chave (separadas por vírgula):")
        lbl_kw.setProperty("role", "subtitle")
        self.edit_keywords = QLineEdit(", ".join(self._settings.split_keywords))
        kw_row.addWidget(lbl_kw)
        kw_row.addWidget(self.edit_keywords, 1)
        v.addLayout(kw_row)

        opts = QHBoxLayout()
        self.chk_kw_top = QCheckBox("Buscar apenas no topo da página (28%)")
        self.chk_kw_top.setChecked(True)
        self.chk_kw_regex = QCheckBox("Expressão Regular (Regex)")
        self.chk_kw_case = QCheckBox("Diferenciar maiúsculas")
        self.btn_detect_kw = QPushButton("Detectar pontos de divisão")
        self.btn_detect_kw.setProperty("variant", "primary")
        self.btn_detect_kw.clicked.connect(self._analyze_keywords)
        opts.addWidget(self.chk_kw_top)
        opts.addWidget(self.chk_kw_regex)
        opts.addWidget(self.chk_kw_case)
        opts.addStretch()
        opts.addWidget(self.btn_detect_kw)
        v.addLayout(opts)

        self.list_kw_preview = QListWidget()
        self.list_kw_preview.addItem("Clique em 'Detectar pontos de divisão' para revisar e confirmar os cortes antes de exportar.")
        v.addWidget(self.list_kw_preview, 1)
        return tab

    def _build_size_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        desc = QLabel("Divide o PDF em partes menores respeitando um limite máximo de tamanho por arquivo.")
        desc.setProperty("role", "subtitle")
        v.addWidget(desc)

        row = QHBoxLayout()
        lbl = QLabel("Tamanho máximo por arquivo:")
        lbl.setProperty("role", "subtitle")
        self.spin_max_mb = QDoubleSpinBox()
        self.spin_max_mb.setRange(0.2, 500.0)
        self.spin_max_mb.setValue(5.0)
        self.spin_max_mb.setSuffix(" MB")
        self.spin_max_mb.setSingleStep(0.5)
        self.spin_max_mb.setFixedWidth(120)
        self.spin_max_mb.valueChanged.connect(self._update_size_estimate)
        row.addWidget(lbl)
        row.addWidget(self.spin_max_mb)
        row.addStretch()
        v.addLayout(row)

        self.lbl_size_estimate = QLabel("Carregue um PDF para calcular a estimativa de partes.")
        self.lbl_size_estimate.setProperty("role", "muted")
        v.addWidget(self.lbl_size_estimate)
        v.addStretch()
        return tab

    def _build_count_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        self.radio_every_n = QRadioButton("Dividir a cada N páginas")
        self.radio_every_n.setChecked(True)
        self.radio_n_parts = QRadioButton("Dividir em N partes iguais")

        row = QHBoxLayout()
        row.addWidget(self.radio_every_n)
        row.addSpacing(16)
        row.addWidget(self.radio_n_parts)
        row.addStretch()
        v.addLayout(row)

        val_row = QHBoxLayout()
        lbl = QLabel("Quantidade:")
        lbl.setProperty("role", "subtitle")
        self.spin_page_qty = QSpinBox()
        self.spin_page_qty.setRange(1, 9999)
        self.spin_page_qty.setValue(5)
        self.spin_page_qty.setFixedWidth(100)
        val_row.addWidget(lbl)
        val_row.addWidget(self.spin_page_qty)
        val_row.addStretch()
        v.addLayout(val_row)

        self.lbl_count_estimate = QLabel("")
        self.lbl_count_estimate.setProperty("role", "badge")
        self.spin_page_qty.valueChanged.connect(self._update_count_estimate)
        self.radio_every_n.toggled.connect(self._update_count_estimate)
        v.addWidget(self.lbl_count_estimate, 0, Qt.AlignmentFlag.AlignLeft)
        v.addStretch()
        self._update_count_estimate()
        return tab

    # ------------------------------------------------------------------
    # Gestão de intervalos e carregamento de PDF
    # ------------------------------------------------------------------

    def _add_range_row(self, start_page: int, end_page: int) -> None:
        idx = len(self._range_rows) + 1
        row = RangeRowWidget(idx, start_page, end_page, self._total_pages, self._pdf_path)
        row.removed.connect(self._remove_range_row)
        row.refresh_icons(self._mode, self._accent)
        self._range_rows.append(row)
        self.ranges_layout.insertWidget(self.ranges_layout.count() - 1, row)

    def _add_next_range(self) -> None:
        if self._range_rows:
            last_end = self._range_rows[-1].spin_end.value()
            start = min(self._total_pages, last_end + 1)
            end = min(self._total_pages, start + 4)
        else:
            start, end = 1, min(self._total_pages, 5)
        self._add_range_row(start, end)

    def _remove_range_row(self, row: RangeRowWidget) -> None:
        if row in self._range_rows:
            self._range_rows.remove(row)
            self.ranges_layout.removeWidget(row)
            row.deleteLater()
            for i, r in enumerate(self._range_rows, start=1):
                r.set_index(i)

    def _on_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        pdf_path = paths[0]
        try:
            import pymupdf

            with pymupdf.open(pdf_path) as doc:
                self._pdf_path = pdf_path
                self._total_pages = max(1, len(doc))
                self._file_size_mb = Path(pdf_path).stat().st_size / (1024 * 1024)
                toc_count = len(doc.get_toc())

            self._blanks_analyzed_for = None
            self._keywords_analyzed_for = None

            self.drop_zone.set_file_info(
                Path(pdf_path).name,
                f"{self._total_pages} páginas  •  {self._file_size_mb:.2f} MB  •  {toc_count} marcadores",
            )

            for r in self._range_rows:
                r.set_pdf_context(self._pdf_path, self._total_pages)

            self._reload_bookmarks_list()
            self._update_size_estimate()
            self._update_count_estimate()
            self.list_blank_preview.clear()
            self.list_blank_preview.addItem("PDF carregado. Clique em 'Analisar páginas em branco' para localizar separadores.")
            self.list_kw_preview.clear()
            self.list_kw_preview.addItem("PDF carregado. Clique em 'Detectar pontos de divisão' para pré-visualizar os cortes.")
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _reload_bookmarks_list(self) -> None:
        self.list_bookmarks.clear()
        if not self._pdf_path:
            self.list_bookmarks.addItem("Carregue um PDF para listar automaticamente os capítulos/marcadores.")
            return
        level_map = {0: 1, 1: 2, 2: None}
        max_level = level_map.get(self.combo_bookmark_level.currentIndex(), None)
        entries = get_bookmarks(self._pdf_path, max_level=max_level)
        if not entries:
            self.list_bookmarks.addItem("Nenhum marcador encontrado neste nível para o PDF carregado.")
            return
        for entry in entries:
            indent = "   " * max(0, entry.level - 1)
            item = QListWidgetItem(f"{indent}{entry.title}  (pág. {entry.page_num})")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list_bookmarks.addItem(item)

    def _update_size_estimate(self) -> None:
        if not self._pdf_path:
            return
        est_parts = max(1, int(self._file_size_mb / max(0.1, self.spin_max_mb.value())) + 1)
        self.lbl_size_estimate.setText(
            f"Arquivo atual: {self._file_size_mb:.2f} MB ({self._total_pages} páginas) — estimativa aproximada: ~{est_parts} parte(s)."
        )

    def _update_count_estimate(self) -> None:
        qty = max(1, self.spin_page_qty.value())
        if self.radio_every_n.isChecked():
            parts = (self._total_pages + qty - 1) // qty
            self.lbl_count_estimate.setText(f"Estimativa ({self._total_pages} págs.): {parts} arquivo(s) de até {qty} pág.")
        else:
            per_part = max(1, (self._total_pages + qty - 1) // qty)
            self.lbl_count_estimate.setText(f"Estimativa ({self._total_pages} págs.): {qty} parte(s) (~{per_part} págs. cada)")

    def _choose_output_dir(self) -> None:
        folder = pick_output_dir(self, "Selecionar pasta de saída", self.edit_output.text().strip())
        if folder:
            self.edit_output.setText(folder)

    def _resolve_output_dir(self) -> Path:
        custom = self.edit_output.text().strip()
        if custom:
            remember_output_dir(custom)
            return Path(custom)
        pref = get_preferred_output_dir()
        if pref and self._settings.default_output_dir:
            return Path(pref)
        assert self._pdf_path is not None
        src = Path(self._pdf_path)
        return src.parent / f"{src.stem}_dividido"

    def sync_output_dir(self, default_dir: str) -> None:
        if default_dir:
            self.edit_output.setText(default_dir)

    # ------------------------------------------------------------------
    # Análises em segundo plano (Páginas em Branco e Palavras-chave)
    # ------------------------------------------------------------------

    def _require_pdf(self) -> bool:
        if not self._pdf_path or not Path(self._pdf_path).exists():
            QMessageBox.warning(self, "Nenhum PDF selecionado", "Selecione ou arraste um arquivo PDF primeiro.")
            return False
        return True

    def _start_worker(self, worker: FunctionWorker, on_success) -> None:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "Operação em andamento", "Aguarde a conclusão ou cancele a tarefa atual.")
            return
        self._worker = worker
        self._set_busy(True, "Iniciando...")
        worker.progress.connect(self._on_worker_progress)
        worker.succeeded.connect(lambda res: self._on_worker_done(on_success, res))
        worker.failed.connect(self._on_worker_failed)
        worker.cancelled.connect(self._on_worker_cancelled)
        worker.start()

    def _set_busy(self, busy: bool, status_text: str = "") -> None:
        self.progress_widget.setVisible(busy)
        self.btn_export.setEnabled(not busy)
        self.btn_scan_blank.setEnabled(not busy)
        self.btn_detect_kw.setEnabled(not busy)
        if busy:
            self.lbl_progress.setText(status_text)
            self.progress_bar.setValue(0)

    def _on_worker_progress(self, cur: int, total: int, msg: str) -> None:
        self.lbl_progress.setText(msg)
        pct = int((cur / max(1, total)) * 100)
        self.progress_bar.setValue(max(0, min(100, pct)))

    def _on_worker_done(self, callback, result) -> None:
        self._set_busy(False)
        self._worker = None
        callback(result)

    def _on_worker_failed(self, err: str) -> None:
        self._set_busy(False)
        self._worker = None
        QMessageBox.critical(self, "Erro na operação", f"Ocorreu um erro durante o processamento:\n\n{err}")

    def _on_worker_cancelled(self) -> None:
        self._set_busy(False)
        self._worker = None
        QMessageBox.information(self, "Operação cancelada", "O processamento foi cancelado.")

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self.lbl_progress.setText("Cancelando...")

    def _analyze_blank_pages(self) -> None:
        if not self._require_pdf():
            return
        threshold = self.slider_blank.value() * 0.05
        ignore_margins = self.chk_ignore_margins.isChecked()
        worker = FunctionWorker(
            detect_blank_pages,
            self._pdf_path,
            threshold_pct=threshold,
            ignore_margins=ignore_margins,
        )
        self._start_worker(worker, self._on_blanks_detected)

    def _on_blanks_detected(self, blanks: list[BlankPageInfo]) -> None:
        self._blanks_analyzed_for = self._pdf_path
        self.list_blank_preview.clear()
        if not blanks:
            self.list_blank_preview.addItem("Nenhuma página em branco detectada com a tolerância atual.")
            return
        for info in blanks:
            item = QListWidgetItem(f"Página {info.page_num}  —  {info.dark_ratio_pct:.2f}% de pixels escuros")
            item.setData(Qt.ItemDataRole.UserRole, info.page_num)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list_blank_preview.addItem(item)

    def _analyze_keywords(self) -> None:
        if not self._require_pdf():
            return
        kws = [k.strip() for k in self.edit_keywords.text().split(",") if k.strip()]
        if not kws:
            QMessageBox.warning(self, "Palavras-chave vazias", "Informe ao menos uma palavra-chave para busca.")
            return
        worker = FunctionWorker(
            detect_keyword_pages,
            self._pdf_path,
            keywords=kws,
            top_only=self.chk_kw_top.isChecked(),
            use_regex=self.chk_kw_regex.isChecked(),
            case_sensitive=self.chk_kw_case.isChecked(),
        )
        self._start_worker(worker, self._on_keywords_detected)

    def _on_keywords_detected(self, hits: list[KeywordHit]) -> None:
        self._keywords_analyzed_for = self._pdf_path
        self.list_kw_preview.clear()
        if not hits:
            self.list_kw_preview.addItem("Nenhuma ocorrência encontrada com os filtros atuais.")
            return
        for hit in hits:
            item = QListWidgetItem(f"Pág. {hit.page_num}   [{hit.keyword}]   {hit.snippet}")
            item.setData(Qt.ItemDataRole.UserRole, hit)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list_kw_preview.addItem(item)

    # ------------------------------------------------------------------
    # Exportação real dos 6 modos
    # ------------------------------------------------------------------

    def _run_export(self) -> None:
        if not self._require_pdf():
            return
        assert self._pdf_path is not None
        out_dir = self._resolve_output_dir()
        self._last_output_dir = out_dir
        never_overwrite = self._settings.never_overwrite
        tab_idx = self.tabs.currentIndex()

        if tab_idx == 0:
            # Modo 1: Intervalos
            if not self._range_rows:
                QMessageBox.warning(self, "Sem intervalos", "Adicione ao menos um intervalo para exportar.")
                return
            parts = [row.to_split_part() for row in self._range_rows]
            worker = FunctionWorker(
                export_parts, self._pdf_path, parts, out_dir, never_overwrite=never_overwrite
            )
            self._start_worker(worker, lambda files: self._show_export_success(files, []))

        elif tab_idx == 1:
            # Modo 2: Capítulos / Seções
            selected: list[BookmarkEntry] = []
            for i in range(self.list_bookmarks.count()):
                it = self.list_bookmarks.item(i)
                data = it.data(Qt.ItemDataRole.UserRole)
                if isinstance(data, BookmarkEntry) and it.checkState() == Qt.CheckState.Checked:
                    selected.append(data)
            if not selected:
                QMessageBox.warning(
                    self, "Nenhum capítulo selecionado", "Selecione ao menos um marcador/capítulo na lista."
                )
                return
            parts = build_bookmark_parts(
                self._pdf_path, selected, use_titles=self.chk_bookmark_names.isChecked()
            )
            worker = FunctionWorker(
                export_parts, self._pdf_path, parts, out_dir, never_overwrite=never_overwrite
            )
            self._start_worker(worker, lambda files: self._show_export_success(files, []))

        elif tab_idx == 2:
            # Modo 3: Páginas em Branco
            selected_pages: list[int] = []
            for i in range(self.list_blank_preview.count()):
                it = self.list_blank_preview.item(i)
                page_num = it.data(Qt.ItemDataRole.UserRole)
                if isinstance(page_num, int) and it.checkState() == Qt.CheckState.Checked:
                    selected_pages.append(page_num)

            if self._blanks_analyzed_for != self._pdf_path:
                # Roda análise + exportação em uma única tarefa se usuário foi direto para Exportar
                threshold = self.slider_blank.value() * 0.05
                ignore_margins = self.chk_ignore_margins.isChecked()
                discard_blank = self.chk_discard_blank.isChecked()

                def _blank_pipeline(pdf_p, progress_cb=None, cancel_check=None):
                    blanks = detect_blank_pages(
                        pdf_p, threshold, ignore_margins, progress_cb=progress_cb, cancel_check=cancel_check
                    )
                    parts_b = build_blank_split_parts(pdf_p, [b.page_num for b in blanks], discard_blank)
                    return export_parts(
                        pdf_p, parts_b, out_dir, never_overwrite=never_overwrite, progress_cb=progress_cb, cancel_check=cancel_check
                    )

                self._start_worker(
                    FunctionWorker(_blank_pipeline, self._pdf_path),
                    lambda files: self._show_export_success(files, []),
                )
            else:
                parts = build_blank_split_parts(
                    self._pdf_path, selected_pages, discard_blank=self.chk_discard_blank.isChecked()
                )
                worker = FunctionWorker(
                    export_parts, self._pdf_path, parts, out_dir, never_overwrite=never_overwrite
                )
                self._start_worker(worker, lambda files: self._show_export_success(files, []))

        elif tab_idx == 3:
            # Modo 4: Palavras-chave
            selected_hits: list[KeywordHit] = []
            for i in range(self.list_kw_preview.count()):
                it = self.list_kw_preview.item(i)
                hit = it.data(Qt.ItemDataRole.UserRole)
                if isinstance(hit, KeywordHit) and it.checkState() == Qt.CheckState.Checked:
                    selected_hits.append(hit)

            if self._keywords_analyzed_for != self._pdf_path:
                kws = [k.strip() for k in self.edit_keywords.text().split(",") if k.strip()]
                if not kws:
                    QMessageBox.warning(self, "Palavras-chave vazias", "Informe ao menos uma palavra-chave.")
                    return
                top_only = self.chk_kw_top.isChecked()
                use_regex = self.chk_kw_regex.isChecked()
                case_sensitive = self.chk_kw_case.isChecked()

                def _kw_pipeline(pdf_p, progress_cb=None, cancel_check=None):
                    hits = detect_keyword_pages(
                        pdf_p, kws, top_only, use_regex, case_sensitive, progress_cb=progress_cb, cancel_check=cancel_check
                    )
                    if not hits:
                        return []
                    parts_k = build_keyword_split_parts(pdf_p, hits)
                    return export_parts(
                        pdf_p, parts_k, out_dir, never_overwrite=never_overwrite, progress_cb=progress_cb, cancel_check=cancel_check
                    )

                self._start_worker(
                    FunctionWorker(_kw_pipeline, self._pdf_path),
                    lambda files: self._show_export_success(files, []),
                )
            else:
                if not selected_hits:
                    QMessageBox.warning(
                        self, "Nenhum ponto selecionado", "Marque ao menos um ponto de divisão detectado na lista."
                    )
                    return
                parts = build_keyword_split_parts(self._pdf_path, selected_hits)
                worker = FunctionWorker(
                    export_parts, self._pdf_path, parts, out_dir, never_overwrite=never_overwrite
                )
                self._start_worker(worker, lambda files: self._show_export_success(files, []))

        elif tab_idx == 4:
            # Modo 5: Por Tamanho (MB)
            worker = FunctionWorker(
                split_by_size,
                self._pdf_path,
                max_mb=self.spin_max_mb.value(),
                output_dir=out_dir,
                never_overwrite=never_overwrite,
            )
            self._start_worker(worker, lambda res: self._show_export_success(res[0], res[1]))

        elif tab_idx == 5:
            # Modo 6: Por Quantidade de Páginas
            parts = build_page_count_parts(
                self._pdf_path,
                quantity=self.spin_page_qty.value(),
                every_n_pages=self.radio_every_n.isChecked(),
            )
            worker = FunctionWorker(
                export_parts, self._pdf_path, parts, out_dir, never_overwrite=never_overwrite
            )
            self._start_worker(worker, lambda files: self._show_export_success(files, []))

    def _show_export_success(self, created_files: list[Path], warnings: list[str]) -> None:
        if not created_files:
            QMessageBox.information(
                self, "Nenhum arquivo gerado", "Nenhum ponto de divisão foi encontrado com os critérios escolhidos."
            )
            return

        out_dir = self._last_output_dir or created_files[0].parent
        msg_lines = [
            f"Divisão concluída com sucesso!",
            f"{len(created_files)} arquivo(s) PDF gerado(s) em:\n{out_dir}",
        ]
        if warnings:
            msg_lines.append("\nAvisos:\n• " + "\n• ".join(warnings))

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle("Divisão concluída")
        box.setText("\n\n".join(msg_lines))
        btn_open = box.addButton("Abrir pasta de destino", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Fechar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is btn_open:
            open_folder_in_explorer(out_dir, select_file=created_files[0] if len(created_files) == 1 else None)

    def sync_keywords(self, keywords: list[str]) -> None:
        self.edit_keywords.setText(", ".join(keywords))

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        self._mode = mode
        self._accent = accent
        p = get_palette(mode, accent)
        self.drop_zone.refresh_icon(mode, accent)
        self.btn_add_range.setIcon(svg_icon("plus", p["accent_fg"], 15))
        self.btn_export.setIcon(svg_icon("knife", p["accent_fg"], 16))
        self.btn_browse_out.setIcon(svg_icon("folder", p["text_primary"], 15))
        for r in self._range_rows:
            r.refresh_icons(mode, accent)
