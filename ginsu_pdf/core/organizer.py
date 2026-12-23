"""Motores do Bloco A — Organizar & Editar (Extrair, Remover, Crop, Juntar PDFs e Imagens→PDF)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Literal

import numpy as np
import pymupdf

from ginsu_pdf.core.splitter import (
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    resolve_output_path,
)


def _check_cancel(cancel_check: CancelCheck | None) -> None:
    if cancel_check is not None and cancel_check():
        raise OperationCancelled("Operação cancelada pelo usuário.")


def _emit(progress_cb: ProgressCallback | None, cur: int, total: int, msg: str) -> None:
    if progress_cb is not None:
        progress_cb(cur, max(1, total), msg)


def parse_page_spec(spec: str, total_pages: int) -> list[int]:
    """Converte uma especificação como '1, 3, 5-8, 12' em lista ordenada de páginas 1-indexed."""
    pages: set[int] = set()
    for token in spec.replace(";", ",").split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token:
            parts = token.split("-", 1)
            a_str, b_str = parts[0].strip(), parts[1].strip()
            if a_str.isdigit() and b_str.isdigit():
                a, b = int(a_str), int(b_str)
                if a > b:
                    a, b = b, a
                for p in range(max(1, a), min(total_pages, b) + 1):
                    pages.add(p)
        elif token.isdigit():
            p = int(token)
            if 1 <= p <= total_pages:
                pages.add(p)
    return sorted(pages)


# ---------------------------------------------------------------------------
# 1. Extrair Páginas
# ---------------------------------------------------------------------------

def extract_pages(
    pdf_path: str | Path,
    mode: Literal["all", "specific", "odd", "even"],
    output_dir: str | Path,
    page_spec: str = "",
    separate_files: bool = False,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Extrai páginas (todas individualmente, específicas, ímpares ou pares)."""
    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        if mode == "all":
            selected = list(range(1, total + 1))
            separate_files = True
        elif mode == "odd":
            selected = [p for p in range(1, total + 1) if p % 2 == 1]
        elif mode == "even":
            selected = [p for p in range(1, total + 1) if p % 2 == 0]
        else:
            selected = parse_page_spec(page_spec, total)

        if not selected:
            return []

        created: list[Path] = []
        if separate_files:
            n = len(selected)
            pad = max(2, len(str(total)))
            for idx, pnum in enumerate(selected, start=1):
                _check_cancel(cancel_check)
                dest = resolve_output_path(out_dir, f"{stem}_pag{pnum:0{pad}d}.pdf", never_overwrite=never_overwrite)
                _emit(progress_cb, idx - 1, n, f"Extraindo página {pnum} ({idx}/{n})...")
                out_doc = pymupdf.open()
                try:
                    out_doc.insert_pdf(doc, from_page=pnum - 1, to_page=pnum - 1)
                    out_doc.save(str(dest), garbage=3, deflate=True)
                finally:
                    out_doc.close()
                created.append(dest)
                _emit(progress_cb, idx, n, f"Salvo: {dest.name}")
        else:
            suffix_map = {"odd": "_impares", "even": "_pares", "specific": "_extraidas", "all": "_todas"}
            dest = resolve_output_path(out_dir, f"{stem}{suffix_map.get(mode, '_extraidas')}.pdf", never_overwrite=never_overwrite)
            n = len(selected)
            out_doc = pymupdf.open()
            try:
                for idx, pnum in enumerate(selected, start=1):
                    _check_cancel(cancel_check)
                    _emit(progress_cb, idx, n, f"Adicionando página {pnum} ({idx}/{n})...")
                    out_doc.insert_pdf(doc, from_page=pnum - 1, to_page=pnum - 1)
                out_doc.save(str(dest), garbage=3, deflate=True)
            finally:
                out_doc.close()
            created.append(dest)

    return created


# ---------------------------------------------------------------------------
# 2. Remover Páginas
# ---------------------------------------------------------------------------

def remove_pages(
    pdf_path: str | Path,
    page_spec: str,
    output_path: str | Path,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> Path:
    """Remove as páginas especificadas e salva um novo PDF preservando o original."""
    src_path = Path(pdf_path)
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        to_remove = set(parse_page_spec(page_spec, total))
        if not to_remove:
            raise ValueError("Nenhuma página válida foi informada para remoção.")
        keep = [p for p in range(1, total + 1) if p not in to_remove]
        if not keep:
            raise ValueError("Não é possível remover todas as páginas do documento.")

        out_doc = pymupdf.open()
        try:
            n = len(keep)
            for idx, pnum in enumerate(keep, start=1):
                _check_cancel(cancel_check)
                _emit(progress_cb, idx, n, f"Mantendo página {pnum} ({idx}/{n})...")
                out_doc.insert_pdf(doc, from_page=pnum - 1, to_page=pnum - 1)
            out_doc.save(str(dest), garbage=3, deflate=True)
        finally:
            out_doc.close()

    return dest


# ---------------------------------------------------------------------------
# 3. Recortar Páginas (Crop + Auto-Crop)
# ---------------------------------------------------------------------------

def detect_autocrop_margins(pdf_path: str | Path, page_index: int = 0, padding_pct: float = 1.5) -> tuple[float, float, float, float]:
    """Calcula margens brancas (top, right, bottom, left em %) de uma página."""
    with pymupdf.open(str(pdf_path)) as doc:
        if page_index < 0 or page_index >= len(doc):
            return (0.0, 0.0, 0.0, 0.0)
        page = doc[page_index]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(1.0, 1.0), colorspace=pymupdf.csGRAY, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
        mask = arr < 245
        if not np.any(mask):
            return (0.0, 0.0, 0.0, 0.0)
        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)
        rmin, rmax = int(np.argmax(rows)), int(len(rows) - 1 - np.argmax(rows[::-1]))
        cmin, cmax = int(np.argmax(cols)), int(len(cols) - 1 - np.argmax(cols[::-1]))

        top = max(0.0, (rmin / pix.height) * 100.0 - padding_pct)
        bottom = max(0.0, ((pix.height - 1 - rmax) / pix.height) * 100.0 - padding_pct)
        left = max(0.0, (cmin / pix.width) * 100.0 - padding_pct)
        right = max(0.0, ((pix.width - 1 - cmax) / pix.width) * 100.0 - padding_pct)
        return (round(min(45.0, top), 1), round(min(45.0, right), 1), round(min(45.0, bottom), 1), round(min(45.0, left), 1))


def crop_pdf(
    pdf_path: str | Path,
    top_pct: float,
    right_pct: float,
    bottom_pct: float,
    left_pct: float,
    scope: Literal["all", "odd", "even", "range"],
    output_path: str | Path,
    page_spec: str = "",
    hard_crop: bool = False,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> Path:
    """Aplica recorte visual (CropBox) ou definitivo (redação + CropBox) nas páginas selecionadas."""
    src_path = Path(pdf_path)
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        if scope == "all":
            targets = set(range(1, total + 1))
        elif scope == "odd":
            targets = {p for p in range(1, total + 1) if p % 2 == 1}
        elif scope == "even":
            targets = {p for p in range(1, total + 1) if p % 2 == 0}
        else:
            targets = set(parse_page_spec(page_spec, total))

        if not targets:
            raise ValueError("Nenhuma página válida selecionada para recorte.")

        for idx in range(total):
            _check_cancel(cancel_check)
            pnum = idx + 1
            _emit(progress_cb, pnum, total, f"Processando página {pnum} de {total}...")
            if pnum not in targets:
                continue

            page = doc[idx]
            r = page.cropbox
            dx_l = r.width * (left_pct / 100.0)
            dx_r = r.width * (right_pct / 100.0)
            dy_t = r.height * (top_pct / 100.0)
            dy_b = r.height * (bottom_pct / 100.0)

            new_rect = pymupdf.Rect(
                r.x0 + dx_l,
                r.y0 + dy_t,
                max(r.x0 + dx_l + 10, r.x1 - dx_r),
                max(r.y0 + dy_t + 10, r.y1 - dy_b),
            )

            if hard_crop:
                # Remove fisicamente conteúdo fora da área de recorte
                outer_strips = [
                    pymupdf.Rect(r.x0, r.y0, r.x1, new_rect.y0),
                    pymupdf.Rect(r.x0, new_rect.y1, r.x1, r.y1),
                    pymupdf.Rect(r.x0, new_rect.y0, new_rect.x0, new_rect.y1),
                    pymupdf.Rect(new_rect.x1, new_rect.y0, r.x1, new_rect.y1),
                ]
                for strip in outer_strips:
                    if strip.width > 0.5 and strip.height > 0.5:
                        page.add_redact_annot(strip, fill=False)
                page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_REMOVE)

            page.set_cropbox(new_rect)

        doc.save(str(dest), garbage=3, deflate=True)

    return dest


# ---------------------------------------------------------------------------
# 4. Juntar Vários PDFs
# ---------------------------------------------------------------------------

def merge_pdfs(
    pdf_paths: list[str | Path],
    output_path: str | Path,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> Path:
    """Junta múltiplos PDFs na ordem fornecida, preservando marcadores (TOC)."""
    if not pdf_paths:
        raise ValueError("Adicione ao menos dois arquivos PDF para juntar.")

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    merged = pymupdf.open()
    combined_toc: list[list] = []
    page_offset = 0
    total = len(pdf_paths)

    try:
        for idx, p in enumerate(pdf_paths, start=1):
            _check_cancel(cancel_check)
            path_obj = Path(p)
            _emit(progress_cb, idx - 1, total, f"Unindo {path_obj.name} ({idx}/{total})...")
            with pymupdf.open(str(path_obj)) as src:
                toc = src.get_toc()
                if toc:
                    for lvl, title, pg in toc:
                        combined_toc.append([lvl, title, pg + page_offset])
                else:
                    combined_toc.append([1, path_obj.stem, page_offset + 1])
                merged.insert_pdf(src)
                page_offset += len(src)
            _emit(progress_cb, idx, total, f"Adicionado: {path_obj.name}")

        if combined_toc:
            merged.set_toc(combined_toc)
        merged.save(str(dest), garbage=3, deflate=True)
    finally:
        merged.close()

    return dest


# ---------------------------------------------------------------------------
# 5. Juntar Imagens em um PDF
# ---------------------------------------------------------------------------

_PAGE_SIZES_PT: dict[str, tuple[float, float]] = {
    "a4_portrait": (595.28, 841.89),
    "a4_landscape": (841.89, 595.28),
    "letter": (612.0, 792.0),
}


def images_to_pdf(
    image_paths: list[str | Path],
    output_path: str | Path,
    page_size: Literal["original", "a4_portrait", "a4_landscape", "letter"] = "original",
    margin_mm: float = 0.0,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> Path:
    """Converte e reúne várias imagens (PNG, JPG, WebP, TIFF, BMP) em um único PDF."""
    if not image_paths:
        raise ValueError("Adicione ao menos uma imagem.")

    from PIL import Image, ImageOps

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    margin_pt = max(0.0, margin_mm) * 72.0 / 25.4
    doc = pymupdf.open()
    total = len(image_paths)

    try:
        for idx, img_path in enumerate(image_paths, start=1):
            _check_cancel(cancel_check)
            p_obj = Path(img_path)
            _emit(progress_cb, idx - 1, total, f"Processando imagem {p_obj.name} ({idx}/{total})...")

            with Image.open(p_obj) as im:
                im = ImageOps.exif_transpose(im)
                if im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                elif im.mode != "RGB":
                    im = im.convert("RGB")

                w_px, h_px = im.size
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=92)
                img_bytes = buf.getvalue()

            if page_size == "original":
                # Assume 96 DPI para dimensões naturais em pontos
                pw = (w_px * 72.0 / 96.0) + 2 * margin_pt
                ph = (h_px * 72.0 / 96.0) + 2 * margin_pt
                page = doc.new_page(width=pw, height=ph)
                target = pymupdf.Rect(margin_pt, margin_pt, pw - margin_pt, ph - margin_pt)
            else:
                pw, ph = _PAGE_SIZES_PT[page_size]
                page = doc.new_page(width=pw, height=ph)
                avail_w = max(10.0, pw - 2 * margin_pt)
                avail_h = max(10.0, ph - 2 * margin_pt)
                scale = min(avail_w / max(1, w_px), avail_h / max(1, h_px))
                rw = w_px * scale
                rh = h_px * scale
                x0 = (pw - rw) / 2.0
                y0 = (ph - rh) / 2.0
                target = pymupdf.Rect(x0, y0, x0 + rw, y0 + rh)

            page.insert_image(target, stream=img_bytes)
            _emit(progress_cb, idx, total, f"Adicionada: {p_obj.name}")

        doc.save(str(dest), garbage=3, deflate=True)
    finally:
        doc.close()

    return dest
