"""Tela da ferramenta Recortar Páginas (Crop) conectada ao motor PyMuPDF + Auto-Crop real."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ginsu_pdf.core.organizer import crop_pdf, detect_autocrop_margins
from ginsu_pdf.icons import svg_icon
from ginsu_pdf.theme import ThemeMode, get_palette
from ginsu_pdf.ui.widgets import (
    CardFrame,
    DropZone,
    ProgressBarRow,
    ToolHeader,
    render_pdf_page_pixmap,
    show_output_success_dialog,
)
from ginsu_pdf.ui.workers import FunctionWorker


class CropPreviewCanvas(QWidget):
    """Canvas interativo com retângulo de recorte móvel, redimensionável (8 alças) e redesenhável."""

    margins_changed = Signal(float, float, float, float)  # top, right, bottom, left (%)

    _HANDLE_HIT = 10
    _MIN_CROP_PX = 24

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 400)
        self.setMouseTracking(True)
        self._pixmap: QPixmap | None = None
        self._accent = "#3b82f6"
        self._top = 0.08
        self._right = 0.08
        self._bottom = 0.08
        self._left = 0.08

        self._drag_mode: str | None = None
        self._drag_origin = QPoint()
        self._drag_start_crop = QRect()

    def set_accent(self, accent: str) -> None:
        self._accent = accent
        self.update()

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        self._pixmap = pixmap
        self.update()

    def set_margins_pct(self, top: float, right: float, bottom: float, left: float) -> None:
        t = max(0.0, min(0.95, top / 100.0))
        b = max(0.0, min(0.95, bottom / 100.0))
        l = max(0.0, min(0.95, left / 100.0))
        r = max(0.0, min(0.95, right / 100.0))
        if t + b > 0.95:
            b = max(0.0, 0.95 - t)
        if l + r > 0.95:
            r = max(0.0, 0.95 - l)
        self._top, self._right, self._bottom, self._left = t, r, b, l
        self.update()

    def _page_rect(self) -> QRect:
        margin = 16
        avail_w = max(40, self.width() - 2 * margin)
        avail_h = max(40, self.height() - 2 * margin)
        aspect = 210 / 297
        if self._pixmap and not self._pixmap.isNull():
            aspect = self._pixmap.width() / max(1, self._pixmap.height())
        if avail_w / avail_h > aspect:
            h = avail_h
            w = int(h * aspect)
        else:
            w = avail_w
            h = int(w / aspect)
        x = (self.width() - w) // 2
        y = (self.height() - h) // 2
        return QRect(x, y, w, h)

    def _crop_rect(self, page_r: QRect) -> QRect:
        x1 = page_r.left() + int(round(page_r.width() * self._left))
        y1 = page_r.top() + int(round(page_r.height() * self._top))
        x2 = page_r.right() - int(round(page_r.width() * self._right))
        y2 = page_r.bottom() - int(round(page_r.height() * self._bottom))
        if x2 - x1 < self._MIN_CROP_PX:
            x2 = min(page_r.right(), x1 + self._MIN_CROP_PX)
        if y2 - y1 < self._MIN_CROP_PX:
            y2 = min(page_r.bottom(), y1 + self._MIN_CROP_PX)
        return QRect(QPoint(x1, y1), QPoint(x2, y2))

    def _hit_test(self, pos: QPoint, page_r: QRect, crop_r: QRect) -> str:
        tol = self._HANDLE_HIT
        near_l = abs(pos.x() - crop_r.left()) <= tol
        near_r = abs(pos.x() - crop_r.right()) <= tol
        near_t = abs(pos.y() - crop_r.top()) <= tol
        near_b = abs(pos.y() - crop_r.bottom()) <= tol
        in_x = crop_r.left() - tol <= pos.x() <= crop_r.right() + tol
        in_y = crop_r.top() - tol <= pos.y() <= crop_r.bottom() + tol

        if near_t and near_l:
            return "tl"
        if near_t and near_r:
            return "tr"
        if near_b and near_l:
            return "bl"
        if near_b and near_r:
            return "br"
        if near_t and in_x:
            return "t"
        if near_b and in_x:
            return "b"
        if near_l and in_y:
            return "l"
        if near_r and in_y:
            return "r"
        if crop_r.contains(pos):
            return "move"
        if page_r.contains(pos):
            return "new"
        return ""

    def _cursor_for_mode(self, mode: str) -> Qt.CursorShape:
        mapping = {
            "tl": Qt.CursorShape.SizeFDiagCursor,
            "br": Qt.CursorShape.SizeFDiagCursor,
            "tr": Qt.CursorShape.SizeBDiagCursor,
            "bl": Qt.CursorShape.SizeBDiagCursor,
            "t": Qt.CursorShape.SizeVerCursor,
            "b": Qt.CursorShape.SizeVerCursor,
            "l": Qt.CursorShape.SizeHorCursor,
            "r": Qt.CursorShape.SizeHorCursor,
            "move": Qt.CursorShape.SizeAllCursor,
            "new": Qt.CursorShape.CrossCursor,
        }
        return mapping.get(mode, Qt.CursorShape.ArrowCursor)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        page_r = self._page_rect()
        painter.fillRect(page_r, QColor("#ffffff"))
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                page_r.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap(page_r.topLeft(), scaled)
        else:
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(
                page_r,
                Qt.AlignmentFlag.AlignCenter,
                "Pré-visualização da Página\n(mova, redimensione pelas alças ou arraste fora para redesenhar)",
            )

        crop_r = self._crop_rect(page_r)

        # Máscara escurecida fora do recorte
        shade = QColor(15, 23, 42, 115)
        painter.fillRect(QRect(page_r.left(), page_r.top(), page_r.width(), crop_r.top() - page_r.top()), shade)
        painter.fillRect(QRect(page_r.left(), crop_r.bottom() + 1, page_r.width(), page_r.bottom() - crop_r.bottom()), shade)
        painter.fillRect(QRect(page_r.left(), crop_r.top(), crop_r.left() - page_r.left(), crop_r.height()), shade)
        painter.fillRect(QRect(crop_r.right() + 1, crop_r.top(), page_r.right() - crop_r.right(), crop_r.height()), shade)

        # Borda do retângulo
        pen = QPen(QColor(self._accent), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRect(crop_r)

        # 8 alças (4 cantos + 4 centros das bordas)
        cx = (crop_r.left() + crop_r.right()) // 2
        cy = (crop_r.top() + crop_r.bottom()) // 2
        handles = [
            crop_r.topLeft(),
            crop_r.topRight(),
            crop_r.bottomLeft(),
            crop_r.bottomRight(),
            QPoint(cx, crop_r.top()),
            QPoint(cx, crop_r.bottom()),
            QPoint(crop_r.left(), cy),
            QPoint(crop_r.right(), cy),
        ]
        painter.setBrush(QColor(self._accent))
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        for pt in handles:
            painter.drawRect(pt.x() - 4, pt.y() - 4, 8, 8)
        painter.end()

    def _apply_crop_rect(self, page_r: QRect, new_r: QRect) -> None:
        pw = max(1, page_r.width())
        ph = max(1, page_r.height())
        self._left = max(0.0, (new_r.left() - page_r.left()) / pw)
        self._right = max(0.0, (page_r.right() - new_r.right()) / pw)
        self._top = max(0.0, (new_r.top() - page_r.top()) / ph)
        self._bottom = max(0.0, (page_r.bottom() - new_r.bottom()) / ph)
        self.update()
        self.margins_changed.emit(
            self._top * 100.0,
            self._right * 100.0,
            self._bottom * 100.0,
            self._left * 100.0,
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        page_r = self._page_rect()
        crop_r = self._crop_rect(page_r)
        mode = self._hit_test(pos, page_r, crop_r)
        if mode:
            self._drag_mode = mode
            self._drag_origin = pos
            self._drag_start_crop = QRect(crop_r)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position().toPoint()
        page_r = self._page_rect()

        if not self._drag_mode:
            crop_r = self._crop_rect(page_r)
            hover = self._hit_test(pos, page_r, crop_r)
            self.setCursor(self._cursor_for_mode(hover))
            return

        dx = pos.x() - self._drag_origin.x()
        dy = pos.y() - self._drag_origin.y()
        r = QRect(self._drag_start_crop)
        min_px = self._MIN_CROP_PX

        if self._drag_mode == "move":
            w, h = r.width(), r.height()
            nx = max(page_r.left(), min(page_r.right() - w + 1, r.left() + dx))
            ny = max(page_r.top(), min(page_r.bottom() - h + 1, r.top() + dy))
            new_r = QRect(nx, ny, w, h)
        elif self._drag_mode == "new":
            x1 = max(page_r.left(), min(self._drag_origin.x(), pos.x()))
            x2 = min(page_r.right(), max(self._drag_origin.x(), pos.x()))
            y1 = max(page_r.top(), min(self._drag_origin.y(), pos.y()))
            y2 = min(page_r.bottom(), max(self._drag_origin.y(), pos.y()))
            if x2 - x1 < min_px or y2 - y1 < min_px:
                return
            new_r = QRect(QPoint(x1, y1), QPoint(x2, y2))
        else:
            left, top, right, bottom = r.left(), r.top(), r.right(), r.bottom()
            if "l" in self._drag_mode:
                left = max(page_r.left(), min(right - min_px, left + dx))
            if "r" in self._drag_mode:
                right = min(page_r.right(), max(left + min_px, right + dx))
            if "t" in self._drag_mode:
                top = max(page_r.top(), min(bottom - min_px, top + dy))
            if "b" in self._drag_mode:
                bottom = min(page_r.bottom(), max(top + min_px, bottom + dy))
            new_r = QRect(QPoint(left, top), QPoint(right, bottom))

        self._apply_crop_rect(page_r, new_r)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_mode = None


class CropView(QWidget):
    """Tela completa de Recorte (Crop) de páginas PDF."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pdf_path: str | None = None
        self._total_pages: int = 1
        self._worker: FunctionWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)

        layout.addWidget(
            ToolHeader(
                "Recortar Páginas (Crop)",
                "Ajuste o retângulo visualmente arrastando sobre a página ou informe margens numéricas precisas.",
            )
        )

        self.drop_zone = DropZone(
            title="Selecione um PDF para recortar",
            subtitle="Você pode aplicar em todas as páginas, apenas pares, apenas ímpares ou intervalo",
            compact=True,
        )
        self.drop_zone.files_selected.connect(self._on_file_loaded)
        layout.addWidget(self.drop_zone)

        body = QHBoxLayout()
        body.setSpacing(16)

        # Canvas à esquerda + seletor de página para preview
        preview_card = CardFrame(padding=12)
        nav_row = QHBoxLayout()
        lbl_pv = QLabel("Página de pré-visualização:")
        lbl_pv.setProperty("role", "subtitle")
        self.spin_preview_page = QSpinBox()
        self.spin_preview_page.setRange(1, 1)
        self.spin_preview_page.setKeyboardTracking(False)
        self.spin_preview_page.setFixedWidth(84)
        self.spin_preview_page.valueChanged.connect(self._render_preview_page)
        self.lbl_total_pages = QLabel("de 1")
        self.lbl_total_pages.setProperty("role", "muted")
        nav_row.addWidget(lbl_pv)
        nav_row.addWidget(self.spin_preview_page)
        nav_row.addWidget(self.lbl_total_pages)
        nav_row.addStretch()
        preview_card.card_layout.addLayout(nav_row)

        self.canvas = CropPreviewCanvas()
        self.canvas.margins_changed.connect(self._sync_spins_from_canvas)
        preview_card.card_layout.addWidget(self.canvas, 1)
        body.addWidget(preview_card, 3)

        # Painel de controles à direita
        ctrl_card = CardFrame(padding=16)
        lbl_m = QLabel("Margens de recorte (%)")
        lbl_m.setProperty("role", "cardTitle")
        ctrl_card.card_layout.addWidget(lbl_m)

        self.spin_top = self._make_margin_row(ctrl_card, "Superior:", 8.0)
        self.spin_bottom = self._make_margin_row(ctrl_card, "Inferior:", 8.0)
        self.spin_left = self._make_margin_row(ctrl_card, "Esquerda:", 8.0)
        self.spin_right = self._make_margin_row(ctrl_card, "Direita:", 8.0)

        self.btn_autocrop = QPushButton("Auto-Crop (remover bordas brancas)")
        self.btn_autocrop.setProperty("variant", "secondary")
        self.btn_autocrop.clicked.connect(self._run_autocrop)
        ctrl_card.card_layout.addWidget(self.btn_autocrop)

        lbl_scope = QLabel("Aplicar recorte em:")
        lbl_scope.setProperty("role", "subtitle")
        self.combo_scope = QComboBox()
        self.combo_scope.addItems(["Todas as páginas", "Apenas páginas ímpares", "Apenas páginas pares", "Intervalo específico"])
        self.edit_scope_range = QLineEdit()
        self.edit_scope_range.setPlaceholderText("Ex.: 1-5, 10, 12-20")
        self.edit_scope_range.setEnabled(False)
        self.combo_scope.currentIndexChanged.connect(lambda idx: self.edit_scope_range.setEnabled(idx == 3))
        ctrl_card.card_layout.addWidget(lbl_scope)
        ctrl_card.card_layout.addWidget(self.combo_scope)
        ctrl_card.card_layout.addWidget(self.edit_scope_range)

        self.chk_hard_crop = QCheckBox("Recorte definitivo (remove conteúdo oculto fora da área)")
        ctrl_card.card_layout.addWidget(self.chk_hard_crop)

        ctrl_card.card_layout.addStretch()

        self.btn_apply = QPushButton("Aplicar Recorte e Salvar PDF")
        self.btn_apply.setProperty("variant", "primary")
        self.btn_apply.setMinimumHeight(38)
        self.btn_apply.clicked.connect(self._run_crop)
        ctrl_card.card_layout.addWidget(self.btn_apply)

        body.addWidget(ctrl_card, 2)
        layout.addLayout(body, 1)

        self.progress_row = ProgressBarRow()
        self.progress_row.cancel_requested.connect(self._cancel_worker)
        layout.addWidget(self.progress_row)

    def _make_margin_row(self, card: CardFrame, label: str, default: float) -> QDoubleSpinBox:
        row = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setProperty("role", "subtitle")
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 90.0)
        spin.setValue(default)
        spin.setSuffix(" %")
        spin.setSingleStep(1.0)
        spin.setKeyboardTracking(False)
        spin.valueChanged.connect(self._sync_canvas_from_spins)
        row.addWidget(lbl)
        row.addStretch()
        row.addWidget(spin)
        card.card_layout.addLayout(row)
        return spin

    def _sync_canvas_from_spins(self) -> None:
        self.canvas.set_margins_pct(
            self.spin_top.value(),
            self.spin_right.value(),
            self.spin_bottom.value(),
            self.spin_left.value(),
        )

    def _sync_spins_from_canvas(self, top: float, right: float, bottom: float, left: float) -> None:
        for spin, val in (
            (self.spin_top, top),
            (self.spin_right, right),
            (self.spin_bottom, bottom),
            (self.spin_left, left),
        ):
            spin.blockSignals(True)
            spin.setValue(round(val, 1))
            spin.blockSignals(False)

    def _run_autocrop(self) -> None:
        if not self._pdf_path:
            self._sync_spins_from_canvas(3.0, 3.0, 3.0, 3.0)
            self._sync_canvas_from_spins()
            return
        top, right, bottom, left = detect_autocrop_margins(
            self._pdf_path, page_index=self.spin_preview_page.value() - 1
        )
        self._sync_spins_from_canvas(top, right, bottom, left)
        self._sync_canvas_from_spins()

    def _on_file_loaded(self, paths: list[str]) -> None:
        if not paths:
            return
        try:
            with pymupdf.open(paths[0]) as doc:
                self._pdf_path = paths[0]
                self._total_pages = max(1, len(doc))
            self.spin_preview_page.blockSignals(True)
            self.spin_preview_page.setRange(1, self._total_pages)
            self.spin_preview_page.setValue(1)
            self.spin_preview_page.blockSignals(False)
            self.lbl_total_pages.setText(f"de {self._total_pages}")
            self.drop_zone.set_file_info(Path(self._pdf_path).name, f"{self._total_pages} páginas prontas para recorte")
            self._render_preview_page()
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao abrir PDF", f"Não foi possível ler o arquivo:\n{exc}")

    def _render_preview_page(self) -> None:
        if not self._pdf_path:
            return
        pm = render_pdf_page_pixmap(self._pdf_path, self.spin_preview_page.value() - 1, 520, 680)
        self.canvas.set_pixmap(pm)

    def _cancel_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def _run_crop(self) -> None:
        if not self._pdf_path:
            QMessageBox.warning(self, "Nenhum PDF", "Selecione um arquivo PDF primeiro.")
            return
        scope_map = {0: "all", 1: "odd", 2: "even", 3: "range"}
        scope = scope_map.get(self.combo_scope.currentIndex(), "all")
        if scope == "range" and not self.edit_scope_range.text().strip():
            QMessageBox.warning(self, "Intervalo vazio", "Informe o intervalo de páginas (ex.: 1-5, 10).")
            return

        src = Path(self._pdf_path)
        default_out = str(src.parent / f"{src.stem}_recortado.pdf")
        dest_path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF recortado", default_out, "Arquivos PDF (*.pdf)")
        if not dest_path:
            return

        self._worker = FunctionWorker(
            crop_pdf,
            self._pdf_path,
            top_pct=self.spin_top.value(),
            right_pct=self.spin_right.value(),
            bottom_pct=self.spin_bottom.value(),
            left_pct=self.spin_left.value(),
            scope=scope,
            output_path=dest_path,
            page_spec=self.edit_scope_range.text().strip(),
            hard_crop=self.chk_hard_crop.isChecked(),
        )
        self.progress_row.start("Aplicando recorte...")
        self.btn_apply.setEnabled(False)
        self._worker.progress.connect(self.progress_row.update_progress)
        self._worker.succeeded.connect(self._on_crop_done)
        self._worker.failed.connect(self._on_crop_failed)
        self._worker.cancelled.connect(self._on_crop_cancelled)
        self._worker.start()

    def _on_crop_done(self, saved: Path) -> None:
        self.progress_row.finish()
        self.btn_apply.setEnabled(True)
        self._worker = None
        show_output_success_dialog(
            self,
            "Recorte concluído",
            f"PDF recortado salvo com sucesso em:\n{saved}",
            saved.parent,
        )

    def _on_crop_failed(self, err: str) -> None:
        self.progress_row.finish()
        self.btn_apply.setEnabled(True)
        self._worker = None
        QMessageBox.critical(self, "Erro no recorte", f"Não foi possível recortar o PDF:\n\n{err}")

    def _on_crop_cancelled(self) -> None:
        self.progress_row.finish()
        self.btn_apply.setEnabled(True)
        self._worker = None
        QMessageBox.information(self, "Cancelado", "Recorte cancelado pelo usuário.")

    def refresh_theme(self, mode: ThemeMode, accent: str) -> None:
        p = get_palette(mode, accent)
        self.drop_zone.refresh_icon(mode, accent)
        self.canvas.set_accent(accent)
        self.btn_apply.setIcon(svg_icon("crop", p["accent_fg"], 16))
