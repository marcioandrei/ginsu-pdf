"""Janela principal do Ginsu PDF com barra superior, sidebar categorizada, telas e rodapé."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.app_info import APP_AUTHOR, APP_COPYRIGHT, APP_NAME, APP_TITLE, APP_VERSION
from ginsu_pdf.icons import svg_icon, svg_pixmap
from ginsu_pdf.theme import (
    AppSettings,
    ThemeMode,
    build_stylesheet,
    get_palette,
    load_settings,
    remember_open_dir,
    save_settings,
)
from ginsu_pdf.ui.pdf_viewer import FloatingPdfViewer
from ginsu_pdf.ui.theme_popover import ThemeControlWidget
from ginsu_pdf.ui.views.convert_view import ConvertView
from ginsu_pdf.ui.views.crop_view import CropView
from ginsu_pdf.ui.views.io_view import IoView
from ginsu_pdf.ui.views.merge_view import MergeView
from ginsu_pdf.ui.views.optimize_view import OptimizeView
from ginsu_pdf.ui.views.pages_view import PagesView
from ginsu_pdf.ui.views.settings_view import SettingsView
from ginsu_pdf.ui.views.split_view import SplitView


@dataclass
class NavEntry:
    key: str
    label: str
    icon_name: str
    view_widget: QWidget
    tab_index: int | None = None


class MainWindow(QMainWindow):
    """Janela principal do aplicativo Ginsu PDF."""

    def __init__(self) -> None:
        super().__init__()
        self._settings: AppSettings = load_settings()
        self._pdf_viewer: FloatingPdfViewer | None = None
        self.setWindowTitle(APP_TITLE)
        self.setAcceptDrops(True)
        self.resize(1240, 800)
        self.setMinimumSize(980, 660)

        root = QWidget()
        root.setObjectName("AppRoot")
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Barra superior
        self._top_bar = self._build_top_bar()
        root_layout.addWidget(self._top_bar)

        # 2. Corpo: Sidebar + Área Principal
        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Instanciar views
        self.split_view = SplitView(self._settings)
        self.pages_view = PagesView()
        self.crop_view = CropView()
        self.merge_view = MergeView()
        self.convert_view = ConvertView()
        self.optimize_view = OptimizeView(self._settings)
        self.io_view = IoView()
        self.io_view.send_pdf_to_ocr.connect(self._send_pdf_to_ocr)
        self.settings_view = SettingsView(self._settings)
        self.settings_view.settings_saved.connect(self._on_settings_saved)

        self._all_views = [
            self.split_view,
            self.pages_view,
            self.crop_view,
            self.merge_view,
            self.convert_view,
            self.optimize_view,
            self.io_view,
            self.settings_view,
        ]

        self.stack = QStackedWidget()
        for v in self._all_views:
            self.stack.addWidget(v)

        self._nav_buttons: dict[str, tuple[QPushButton, NavEntry]] = {}
        self._active_key = "split"
        self._sidebar = self._build_sidebar()

        body_layout.addWidget(self._sidebar)
        body_layout.addWidget(self.stack, 1)
        root_layout.addWidget(body, 1)

        # 3. Rodapé
        root_layout.addWidget(self._build_footer())

        # Aplicar tema inicial e selecionar Dividir PDF
        self._apply_theme(self._settings.theme_mode, self._settings.accent, persist=False)
        self._select_nav("split")

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(54)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 0, 16, 0)
        layout.setSpacing(10)

        self._brand_icon = QLabel()
        self._brand_icon.setFixedSize(24, 24)

        lbl_brand = QLabel(APP_NAME)
        lbl_brand.setProperty("role", "brand")

        sep = QLabel("•")
        sep.setProperty("role", "muted")

        lbl_author = QLabel(APP_AUTHOR)
        lbl_author.setProperty("role", "author")

        layout.addWidget(self._brand_icon)
        layout.addWidget(lbl_brand)
        layout.addWidget(sep)
        layout.addWidget(lbl_author)
        layout.addStretch()

        self.btn_open_viewer = QPushButton("Visualizar PDF")
        self.btn_open_viewer.setProperty("variant", "secondary")
        self.btn_open_viewer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_viewer.setToolTip("Abrir visualizador flutuante de PDF (proporcional e pesquisável)")
        self.btn_open_viewer.clicked.connect(self._open_pdf_viewer)
        layout.addWidget(self.btn_open_viewer)
        layout.addSpacing(6)

        self.theme_control = ThemeControlWidget(self._settings.theme_mode, self._settings.accent)
        self.theme_control.theme_changed.connect(
            lambda mode, accent: self._apply_theme(mode, accent, persist=True)
        )
        layout.addWidget(self.theme_control)
        return bar

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(244)

        outer = QVBoxLayout(sidebar)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        nav_layout = QVBoxLayout(inner)
        nav_layout.setContentsMargins(12, 14, 12, 12)
        nav_layout.setSpacing(4)

        groups: list[tuple[str, list[NavEntry]]] = [
            (
                "ORGANIZAR & EDITAR",
                [
                    NavEntry("split", "Dividir PDF", "knife", self.split_view),
                    NavEntry("extract_pages", "Extrair Páginas", "file_output", self.pages_view, 0),
                    NavEntry("remove_pages", "Remover Páginas", "file_minus", self.pages_view, 1),
                    NavEntry("crop", "Recortar Páginas", "crop", self.crop_view),
                    NavEntry("merge_pdf", "Juntar PDFs", "layers", self.merge_view, 0),
                    NavEntry("img_to_pdf", "Imagens → PDF", "images", self.merge_view, 1),
                ],
            ),
            (
                "CONVERTER & EXTRAIR",
                [
                    NavEntry("extract_img", "Extrair Imagens", "images", self.convert_view, 0),
                    NavEntry("pdf_to_img", "PDF → Imagens", "file_image", self.convert_view, 1),
                    NavEntry("pdf_to_md", "Exportar TXT / MD", "file_text", self.convert_view, 2),
                ],
            ),
            (
                "OTIMIZAR & OCR",
                [
                    NavEntry("ocr", "OCR (Tesseract)", "scan_text", self.optimize_view, 0),
                    NavEntry("compress", "Comprimir PDF", "minimize", self.optimize_view, 1),
                    NavEntry("flatten", "Achatar PDF", "stamp", self.optimize_view, 2),
                ],
            ),
            (
                "ENTRADA & SAÍDA",
                [
                    NavEntry("scanner", "Scanner → PDF", "scanner", self.io_view, 0),
                    NavEntry("print", "Imprimir PDF", "printer", self.io_view, 1),
                ],
            ),
        ]

        for group_idx, (group_title, entries) in enumerate(groups):
            if group_idx > 0:
                nav_layout.addSpacing(10)
            lbl = QLabel(group_title)
            lbl.setProperty("role", "section")
            lbl.setContentsMargins(8, 2, 8, 4)
            nav_layout.addWidget(lbl)

            for entry in entries:
                btn = self._create_nav_button(entry)
                nav_layout.addWidget(btn)

        nav_layout.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        # Botão de Configurações fixo no rodapé da sidebar
        bottom_wrap = QWidget()
        bottom_layout = QVBoxLayout(bottom_wrap)
        bottom_layout.setContentsMargins(12, 8, 12, 12)
        settings_entry = NavEntry("settings", "Configurações", "settings", self.settings_view)
        bottom_layout.addWidget(self._create_nav_button(settings_entry))
        outer.addWidget(bottom_wrap)

        return sidebar

    def _create_nav_button(self, entry: NavEntry) -> QPushButton:
        btn = QPushButton(f"  {entry.label}")
        btn.setProperty("navItem", True)
        btn.setProperty("active", False)
        btn.setIconSize(QSize(16, 16))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _checked=False, k=entry.key: self._select_nav(k))
        self._nav_buttons[entry.key] = (btn, entry)
        return btn

    def _select_nav(self, key: str) -> None:
        if key not in self._nav_buttons:
            return
        self._active_key = key
        _, entry = self._nav_buttons[key]
        self.stack.setCurrentWidget(entry.view_widget)
        if entry.tab_index is not None and hasattr(entry.view_widget, "select_tab"):
            entry.view_widget.select_tab(entry.tab_index)
        self._refresh_nav_styles()

    def _refresh_nav_styles(self) -> None:
        p = get_palette(self._settings.theme_mode, self._settings.accent)
        for key, (btn, entry) in self._nav_buttons.items():
            is_active = key == self._active_key
            btn.setProperty("active", is_active)
            icon_color = p["accent_fg"] if is_active else p["text_secondary"]
            btn.setIcon(svg_icon(entry.icon_name, icon_color, 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer.setFixedHeight(30)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(16, 0, 16, 0)

        lbl_copy = QLabel(APP_COPYRIGHT)
        lbl_copy.setProperty("role", "muted")

        lbl_ver = QLabel(f"{APP_NAME} v{APP_VERSION}")
        lbl_ver.setProperty("role", "muted")

        layout.addWidget(lbl_copy)
        layout.addStretch()
        layout.addWidget(lbl_ver)
        return footer

    def _apply_theme(self, mode: ThemeMode, accent: str, persist: bool = True) -> None:
        self._settings.theme_mode = "light" if mode == "light" else "dark"
        self._settings.accent = accent
        if persist:
            save_settings(self._settings)

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(self._settings.theme_mode, self._settings.accent))

        self._brand_icon.setPixmap(svg_pixmap("knife", self._settings.accent, 22))
        self.setWindowIcon(svg_icon("knife", self._settings.accent, 32))
        p = get_palette(self._settings.theme_mode, self._settings.accent)
        self.btn_open_viewer.setIcon(svg_icon("eye", p["text_primary"], 15))
        self.theme_control.sync_state(self._settings.theme_mode, self._settings.accent)
        self._refresh_nav_styles()

        for view in self._all_views:
            if hasattr(view, "refresh_theme"):
                view.refresh_theme(self._settings.theme_mode, self._settings.accent)

        if self._pdf_viewer is not None:
            self._pdf_viewer.refresh_theme(self._settings.theme_mode, self._settings.accent)

    def _get_current_pdf_path(self) -> str | None:
        current = self.stack.currentWidget()
        for attr in ("_pdf_path", "_print_pdf_path"):
            val = getattr(current, attr, None)
            if isinstance(val, str) and val:
                return val
        if current is self.merge_view and self.merge_view.list_pdfs.count() > 0:
            item = self.merge_view.list_pdfs.currentItem() or self.merge_view.list_pdfs.item(0)
            if item is not None:
                p = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(p, str) and p:
                    return p
        return None

    def _open_pdf_viewer(self) -> None:
        if self._pdf_viewer is None:
            self._pdf_viewer = FloatingPdfViewer(self._settings.theme_mode, self._settings.accent, self)
        else:
            self._pdf_viewer.refresh_theme(self._settings.theme_mode, self._settings.accent)

        pdf_path = self._get_current_pdf_path()
        if pdf_path:
            self._pdf_viewer.load_pdf(pdf_path, 0)
        self._pdf_viewer.show()
        self._pdf_viewer.raise_()
        self._pdf_viewer.activateWindow()

    def _on_settings_saved(self, settings: AppSettings) -> None:
        self._settings = settings
        self.split_view.sync_keywords(settings.split_keywords)
        self.split_view.sync_output_dir(settings.default_output_dir)
        self.pages_view.sync_output_dir(settings.default_output_dir)
        self.convert_view.sync_output_dir(settings.default_output_dir)
        self.optimize_view.sync_ocr_suffix(settings.ocr_suffix)

    def _send_pdf_to_ocr(self, pdf_path: str) -> None:
        self._select_nav("ocr")
        self.optimize_view._on_file_loaded([pdf_path])

    # ------------------------------------------------------------------
    # Drag & Drop global em toda a janela principal
    # ------------------------------------------------------------------

    def _valid_dropped_files(self, mime_data) -> list[str]:
        if not mime_data.hasUrls():
            return []
        return [u.toLocalFile() for u in mime_data.urls() if u.isLocalFile() and Path(u.toLocalFile()).is_file()]

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if self._valid_dropped_files(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802
        if self._valid_dropped_files(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths = self._valid_dropped_files(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        remember_open_dir(paths[0])

        pdf_paths = [p for p in paths if p.lower().endswith(".pdf")]
        img_exts = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
        img_paths = [p for p in paths if p.lower().endswith(img_exts)]

        current = self.stack.currentWidget()
        if current is self.merge_view:
            if self.merge_view.tabs.currentIndex() == 1 and img_paths:
                self.merge_view._add_imgs(img_paths)
            elif pdf_paths:
                self.merge_view._add_pdfs(pdf_paths)
            elif img_paths:
                self.merge_view.select_tab(1)
                self.merge_view._add_imgs(img_paths)
            return

        if pdf_paths:
            if current is self.io_view:
                self.io_view.select_tab(1)
                self.io_view._on_print_file_loaded([pdf_paths[0]])
            elif hasattr(current, "_on_file_loaded"):
                current._on_file_loaded([pdf_paths[0]])
            else:
                self._select_nav("split")
                self.split_view._on_file_loaded([pdf_paths[0]])
        elif img_paths:
            self._select_nav("img_to_pdf")
            self.merge_view._add_imgs(img_paths)
