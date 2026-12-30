"""Visualizador flutuante de PDF com trava de proporção exata, pesquisa e navegação de capítulos."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

import pymupdf
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPixmap, QResizeEvent, QShortcut, QWheelEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.app_info import APP_NAME
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import ThemeMode, get_palette, remember_open_dir
from ginsu_pdf.ui.widgets import pick_open_files


class _PdfPageCanvas(QWidget):
    """Renderiza a página atual preenchendo proporcionalmente a área e destacando resultados de busca."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._highlight_rects: list[QRectF] = []  # coordenadas normalizadas [0..1]
        self._empty_text = "Nenhum PDF aberto.\nClique em 'Abrir PDF' ou arraste um arquivo aqui."

    def set_page_render(self, pixmap: QPixmap | None, norm_highlights: list[QRectF] | None = None) -> None:
        self._pixmap = pixmap
        self._highlight_rects = norm_highlights or []
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._pixmap is None or self._pixmap.isNull():
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._empty_text)
            painter.end()
            return

        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)

        if self._highlight_rects:
            painter.setBrush(QColor(250, 204, 21, 120))  # amarelo marca-texto
            painter.setPen(QColor(217, 119, 6, 200))
            for nr in self._highlight_rects:
                rx = x + nr.x() * scaled.width()
                ry = y + nr.y() * scaled.height()
                rw = nr.width() * scaled.width()
                rh = nr.height() * scaled.height()
                painter.drawRect(QRectF(rx, ry, rw, rh))

        painter.end()


class FloatingPdfViewer(QDialog):
    """Janela flutuante de visualização de PDF proporcional, pesquisável e com navegação de páginas."""

    def __init__(self, mode: ThemeMode = "dark", accent: str = "#3b82f6", parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle(f"Visualizador — {APP_NAME}")
        self.setAcceptDrops(True)
        self.setMinimumSize(360, 460)

        self._mode: ThemeMode = mode
        self._accent: str = accent
        self._pdf_path: str | None = None
        self._doc: pymupdf.Document | None = None
        self._current_page: int = 0  # 0-indexed
        self._page_aspect: float = 210.0 / 297.0  # largura / altura

        # Estado da busca
        self._search_hits: list[int] = []  # páginas 0-indexed com ocorrências
        self._search_hit_pos: int = -1
        self._active_query: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra 1: Navegação + Abrir PDF + Capítulos
        self.nav_bar = QFrame()
        self.nav_bar.setObjectName("TopBar")
        self.nav_bar.setFixedHeight(46)
        nav_l = QHBoxLayout(self.nav_bar)
        nav_l.setContentsMargins(10, 4, 10, 4)
        nav_l.setSpacing(6)

        self.btn_open = QPushButton("Abrir PDF")
        self.btn_open.setProperty("variant", "secondary")
        self.btn_open.clicked.connect(self._pick_pdf)

        self.btn_prev = QPushButton()
        self.btn_prev.setProperty("variant", "ghost")
        self.btn_prev.setFixedSize(30, 30)
        self.btn_prev.setToolTip("Página anterior (←)")
        self.btn_prev.clicked.connect(lambda: self.go_to_page(self._current_page - 1))

        self.spin_page = QSpinBox()
        self.spin_page.setRange(1, 1)
        self.spin_page.setKeyboardTracking(False)
        self.spin_page.setFixedWidth(74)
        self.spin_page.valueChanged.connect(lambda v: self.go_to_page(v - 1))

        self.lbl_total = QLabel("/ 0")
        self.lbl_total.setProperty("role", "muted")

        self.btn_next = QPushButton()
        self.btn_next.setProperty("variant", "ghost")
        self.btn_next.setFixedSize(30, 30)
        self.btn_next.setToolTip("Próxima página (→)")
        self.btn_next.clicked.connect(lambda: self.go_to_page(self._current_page + 1))

        self.combo_toc = QComboBox()
        self.combo_toc.setMinimumWidth(140)
        self.combo_toc.setMaximumWidth(260)
        self.combo_toc.addItem("Sumário / Capítulos", -1)
        self.combo_toc.currentIndexChanged.connect(self._on_toc_selected)

        nav_l.addWidget(self.btn_open)
        nav_l.addSpacing(4)
        nav_l.addWidget(self.btn_prev)
        nav_l.addWidget(self.spin_page)
        nav_l.addWidget(self.lbl_total)
        nav_l.addWidget(self.btn_next)
        nav_l.addSpacing(6)
        nav_l.addWidget(self.combo_toc, 1)
        root.addWidget(self.nav_bar)

        # Barra 2: Pesquisa de texto (Ctrl+F)
        self.search_bar = QFrame()
        self.search_bar.setObjectName("FooterBar")
        self.search_bar.setFixedHeight(42)
        s_l = QHBoxLayout(self.search_bar)
        s_l.setContentsMargins(10, 4, 10, 4)
        s_l.setSpacing(6)

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("Pesquisar texto no PDF (Ctrl+F)...")
        self.edit_search.returnPressed.connect(self._find_next)

        self.btn_find_prev = QPushButton("Anterior")
        self.btn_find_prev.clicked.connect(self._find_prev)
        self.btn_find_next = QPushButton("Buscar")
        self.btn_find_next.setProperty("variant", "primary")
        self.btn_find_next.clicked.connect(self._find_next)

        self.lbl_search_status = QLabel("")
        self.lbl_search_status.setProperty("role", "muted")

        s_l.addWidget(self.edit_search, 1)
        s_l.addWidget(self.btn_find_prev)
        s_l.addWidget(self.btn_find_next)
        s_l.addWidget(self.lbl_search_status)
        root.addWidget(self.search_bar)

        # Área central da página
        self.canvas = _PdfPageCanvas()
        root.addWidget(self.canvas, 1)

        # Atalhos de teclado
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=lambda: self.go_to_page(self._current_page - 1))
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=lambda: self.go_to_page(self._current_page + 1))
        QShortcut(QKeySequence(Qt.Key.Key_PageUp), self, activated=lambda: self.go_to_page(self._current_page - 1))
        QShortcut(QKeySequence(Qt.Key.Key_PageDown), self, activated=lambda: self.go_to_page(self._current_page + 1))
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search)

        self.refresh_theme(mode, accent)
        self.resize(560, int(560 / self._page_aspect) + self._chrome_height())

    def _chrome_height(self) -> int:
        return self.nav_bar.height() + self.search_bar.height()

    def _focus_search(self) -> None:
        self.edit_search.setFocus()
        self.edit_search.selectAll()

    def load_pdf(self, pdf_path: str | Path, page_index: int = 0) -> None:
        path_str = str(pdf_path)
        if not Path(path_str).exists():
            return
        try:
            if self._doc is not None:
                self._doc.close()
            self._doc = pymupdf.open(path_str)
            self._pdf_path = path_str
            total = len(self._doc)
            self.setWindowTitle(f"{Path(path_str).name} — Visualizador {APP_NAME}")

            self.spin_page.blockSignals(True)
            self.spin_page.setRange(1, max(1, total))
            self.spin_page.setValue(min(max(1, page_index + 1), max(1, total)))
            self.spin_page.blockSignals(False)
            self.lbl_total.setText(f"/ {total}")

            # Popula sumário/capítulos
            self.combo_toc.blockSignals(True)
            self.combo_toc.clear()
            toc = self._doc.get_toc()
            if toc:
                self.combo_toc.addItem(f"Capítulos ({len(toc)})", -1)
                for lvl, title, pg in toc:
                    indent = "  " * max(0, lvl - 1)
                    self.combo_toc.addItem(f"{indent}{title} (pág. {pg})", pg - 1)
            else:
                self.combo_toc.addItem("Sem marcadores", -1)
            self.combo_toc.blockSignals(False)

            self._search_hits = []
            self._search_hit_pos = -1
            self._active_query = ""
            self.lbl_search_status.setText("")

            self._current_page = max(0, min(total - 1, page_index))
            self._sync_window_aspect_to_current_page(fit_initial=True)
            self._render_current_page()
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível visualizar o arquivo:\n{exc}")

    def _sync_window_aspect_to_current_page(self, fit_initial: bool = False) -> None:
        if self._doc is None or len(self._doc) == 0:
            return
        rect = self._doc[self._current_page].rect
        if rect.height <= 0:
            return
        self._page_aspect = max(0.25, min(4.0, rect.width / rect.height))
        chrome_h = self._chrome_height()

        if fit_initial:
            # Ajusta janela para caber confortavelmente na tela mantendo a proporção exata
            screen = self.screen().availableGeometry() if self.screen() else None
            max_h = int(screen.height() * 0.84) if screen else 860
            max_w = int(screen.width() * 0.78) if screen else 1100
            target_h = min(max_h, 820)
            canvas_h = max(320, target_h - chrome_h)
            target_w = int(round(canvas_h * self._page_aspect))
            if target_w > max_w:
                target_w = max_w
                canvas_h = int(round(target_w / self._page_aspect))
                target_h = canvas_h + chrome_h
            self.resize(max(self.minimumWidth(), target_w), max(self.minimumHeight(), target_h))
        else:
            # Mantém largura atual e ajusta altura para a proporção da nova página
            w = self.width()
            new_h = max(self.minimumHeight(), int(round(w / self._page_aspect)) + chrome_h)
            if abs(new_h - self.height()) > 3:
                self.resize(w, new_h)

    def nativeEvent(self, eventType, message):  # noqa: N802
        """Trava a proporção exata da página diretamente no WM_SIZING do Windows (sem tremulação)."""
        if sys.platform == "win32" and eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0214:  # WM_SIZING
                    rect = ctypes.cast(msg.lParam, ctypes.POINTER(wintypes.RECT)).contents
                    edge = int(msg.wParam)
                    dpr = self.devicePixelRatioF() or 1.0

                    frame_w = max(0, self.frameGeometry().width() - self.geometry().width())
                    frame_h = max(0, self.frameGeometry().height() - self.geometry().height())
                    extra_w = int(round(frame_w * dpr))
                    extra_h = int(round((frame_h + self._chrome_height()) * dpr))

                    min_w = int(round(self.minimumWidth() * dpr)) + extra_w
                    min_h = int(round(self.minimumHeight() * dpr)) + extra_h
                    aspect = self._page_aspect

                    # Bordas superior (3) ou inferior (6): largura acompanha a altura
                    if edge in (3, 6):
                        total_h = max(min_h, rect.bottom - rect.top)
                        canvas_h = max(60, total_h - extra_h)
                        canvas_w = max(60, int(round(canvas_h * aspect)))
                        total_w = max(min_w, canvas_w + extra_w)
                        rect.right = rect.left + total_w
                        if edge == 3:
                            rect.top = rect.bottom - total_h
                        else:
                            rect.bottom = rect.top + total_h
                    else:
                        # Bordas laterais (1, 2) ou cantos (4, 5, 7, 8): altura acompanha a largura
                        total_w = max(min_w, rect.right - rect.left)
                        canvas_w = max(60, total_w - extra_w)
                        canvas_h = max(60, int(round(canvas_w / aspect)))
                        total_h = max(min_h, canvas_h + extra_h)
                        if edge in (1, 4, 7):
                            rect.left = rect.right - total_w
                        else:
                            rect.right = rect.left + total_w
                        if edge in (4, 5):
                            rect.top = rect.bottom - total_h
                        else:
                            rect.bottom = rect.top + total_h

                    return True, 1
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._render_current_page()

    def _render_current_page(self) -> None:
        if self._doc is None or len(self._doc) == 0:
            self.canvas.set_page_render(None)
            return

        page = self._doc[self._current_page]
        rect = page.rect
        avail_w = max(200, self.canvas.width())
        avail_h = max(200, self.canvas.height())
        # Renderiza com oversampling 1.5x para texto super nítido
        scale = min(avail_w / max(1.0, rect.width), avail_h / max(1.0, rect.height)) * 1.5
        scale = max(0.5, min(3.5, scale))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        qimg = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()

        highlights: list[QRectF] = []
        if self._active_query:
            for r in page.search_for(self._active_query):
                highlights.append(
                    QRectF(
                        r.x0 / max(1.0, rect.width),
                        r.y0 / max(1.0, rect.height),
                        r.width / max(1.0, rect.width),
                        r.height / max(1.0, rect.height),
                    )
                )

        self.canvas.set_page_render(QPixmap.fromImage(qimg), highlights)

    def go_to_page(self, page_index: int) -> None:
        if self._doc is None or len(self._doc) == 0:
            return
        clamped = max(0, min(len(self._doc) - 1, page_index))
        if clamped == self._current_page and self.spin_page.value() == clamped + 1:
            return
        self._current_page = clamped
        self.spin_page.blockSignals(True)
        self.spin_page.setValue(clamped + 1)
        self.spin_page.blockSignals(False)
        self._sync_window_aspect_to_current_page(fit_initial=False)
        self._render_current_page()

    def _on_toc_selected(self, idx: int) -> None:
        pg = self.combo_toc.itemData(idx)
        if isinstance(pg, int) and pg >= 0:
            self.go_to_page(pg)

    def _run_search_if_needed(self) -> None:
        query = self.edit_search.text().strip()
        if not query or self._doc is None:
            self._active_query = ""
            self._search_hits = []
            self._search_hit_pos = -1
            self.lbl_search_status.setText("")
            self._render_current_page()
            return
        if query != self._active_query:
            self._active_query = query
            self._search_hits = [
                i for i, page in enumerate(self._doc) if page.search_for(query)
            ]
            self._search_hit_pos = -1

    def _find_next(self) -> None:
        self._run_search_if_needed()
        if not self._search_hits:
            self.lbl_search_status.setText("Sem resultados")
            self._render_current_page()
            return
        self._search_hit_pos = (self._search_hit_pos + 1) % len(self._search_hits)
        self._jump_to_hit()

    def _find_prev(self) -> None:
        self._run_search_if_needed()
        if not self._search_hits:
            self.lbl_search_status.setText("Sem resultados")
            self._render_current_page()
            return
        self._search_hit_pos = (self._search_hit_pos - 1) % len(self._search_hits)
        self._jump_to_hit()

    def _jump_to_hit(self) -> None:
        target_page = self._search_hits[self._search_hit_pos]
        self.lbl_search_status.setText(
            f"{self._search_hit_pos + 1}/{len(self._search_hits)} pág."
        )
        self.go_to_page(target_page)
        self._render_current_page()

    def _pick_pdf(self) -> None:
        paths = pick_open_files(self, "Abrir PDF para visualização", "Arquivos PDF (*.pdf)", multiple=False)
        if paths:
            self.load_pdf(paths[0], 0)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        delta = event.angleDelta().y()
        if delta < 0:
            self.go_to_page(self._current_page + 1)
        elif delta > 0:
            self.go_to_page(self._current_page - 1)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        for u in event.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith(".pdf"):
                remember_open_dir(p)
                event.acceptProposedAction()
                self.load_pdf(p, 0)
                break

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        self._mode = mode
        self._accent = accent
        p = get_palette(mode, accent)
        self.setWindowIcon(svg_icon("knife", accent, 32))
        self.btn_open.setIcon(svg_icon("folder", p["text_primary"], 15))
        self.btn_prev.setIcon(svg_icon("chevron_left", p["text_primary"], 16))
        self.btn_next.setIcon(svg_icon("chevron_right", p["text_primary"], 16))
        self.btn_find_next.setIcon(svg_icon("search", p["accent_fg"], 14))

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._doc is not None:
            try:
                self._doc.close()
            except Exception:
                pass
            self._doc = None
        super().closeEvent(event)
