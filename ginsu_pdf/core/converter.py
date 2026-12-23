"""Motores do Bloco B — Converter & Extrair (Extrair Imagens, PDF→Imagens, Exportar TXT/MD)."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Literal

import pymupdf
from PIL import Image

from ginsu_pdf.core.splitter import (
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    sanitize_filename,
)


def _check_cancel(cancel_check: CancelCheck | None) -> None:
    if cancel_check is not None and cancel_check():
        raise OperationCancelled("Operação cancelada pelo usuário.")


def _emit(progress_cb: ProgressCallback | None, cur: int, total: int, msg: str) -> None:
    if progress_cb is not None:
        progress_cb(cur, max(1, total), msg)


def _unique_file(out_dir: Path, stem: str, ext: str, never_overwrite: bool = True) -> Path:
    ext = ext.lstrip(".").lower()
    clean_stem = sanitize_filename(stem, "arquivo")
    candidate = out_dir / f"{clean_stem}.{ext}"
    if not never_overwrite or not candidate.exists():
        return candidate
    idx = 1
    while True:
        alt = out_dir / f"{clean_stem}_{idx}.{ext}"
        if not alt.exists():
            return alt
        idx += 1


# ---------------------------------------------------------------------------
# 1. Extrair Imagens Embutidas (estilo PDF2IMG)
# ---------------------------------------------------------------------------

def extract_embedded_images(
    pdf_path: str | Path,
    output_dir: str | Path,
    output_format: Literal["original", "png", "jpeg", "webp"] = "original",
    min_px: int = 64,
    deduplicate: bool = True,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Extrai figuras e fotos embutidas no PDF (sem re-renderizar a página inteira)."""
    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem

    created: list[Path] = []
    seen_xrefs: set[int] = set()
    seen_hashes: set[str] = set()

    with pymupdf.open(str(src_path)) as doc:
        total_pages = len(doc)
        pad_p = max(2, len(str(total_pages)))
        img_counter = 0

        for page_idx, page in enumerate(doc, start=1):
            _check_cancel(cancel_check)
            _emit(progress_cb, page_idx, total_pages, f"Buscando imagens na página {page_idx} de {total_pages}...")
            images = page.get_images(full=True)
            for img_info in images:
                _check_cancel(cancel_check)
                xref = img_info[0]
                if deduplicate and xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)

                extracted = doc.extract_image(xref)
                if not extracted or not extracted.get("image"):
                    continue

                w = int(extracted.get("width", 0))
                h = int(extracted.get("height", 0))
                if min_px > 0 and (w < min_px or h < min_px):
                    continue

                raw_bytes: bytes = extracted["image"]
                if deduplicate:
                    digest = hashlib.md5(raw_bytes).hexdigest()
                    if digest in seen_hashes:
                        continue
                    seen_hashes.add(digest)

                img_counter += 1
                orig_ext = str(extracted.get("ext", "png")).lower()
                base_name = f"{stem}_p{page_idx:0{pad_p}d}_img{img_counter:03d}"

                if output_format == "original":
                    dest = _unique_file(out_dir, base_name, orig_ext, never_overwrite)
                    dest.write_bytes(raw_bytes)
                else:
                    ext_map = {"png": "png", "jpeg": "jpg", "webp": "webp"}
                    target_ext = ext_map[output_format]
                    dest = _unique_file(out_dir, base_name, target_ext, never_overwrite)
                    with Image.open(io.BytesIO(raw_bytes)) as im:
                        if output_format == "jpeg" and im.mode not in ("RGB", "L"):
                            im = im.convert("RGB")
                        elif output_format in ("png", "webp") and im.mode == "CMYK":
                            im = im.convert("RGB")
                        if output_format == "jpeg":
                            im.save(dest, format="JPEG", quality=92)
                        elif output_format == "webp":
                            im.save(dest, format="WEBP", quality=90)
                        else:
                            im.save(dest, format="PNG")
                created.append(dest)

    return created


# ---------------------------------------------------------------------------
# 2. Converter Páginas do PDF → Imagens
# ---------------------------------------------------------------------------

def pdf_to_images(
    pdf_path: str | Path,
    output_dir: str | Path,
    image_format: Literal["png", "jpeg", "webp", "tiff", "bmp"] = "png",
    dpi: int = 300,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Renderiza cada página do PDF como uma imagem no formato e DPI escolhidos."""
    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem

    ext_map = {"png": "png", "jpeg": "jpg", "webp": "webp", "tiff": "tif", "bmp": "bmp"}
    target_ext = ext_map[image_format]
    created: list[Path] = []

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        pad = max(2, len(str(total)))
        for idx, page in enumerate(doc, start=1):
            _check_cancel(cancel_check)
            _emit(progress_cb, idx - 1, total, f"Renderizando página {idx} de {total} ({dpi} DPI)...")
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            dest = _unique_file(out_dir, f"{stem}_pag{idx:0{pad}d}", target_ext, never_overwrite)

            if image_format == "png":
                pix.save(str(dest))
            else:
                im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                if image_format == "jpeg":
                    im.save(dest, format="JPEG", quality=92, dpi=(dpi, dpi))
                elif image_format == "webp":
                    im.save(dest, format="WEBP", quality=90)
                elif image_format == "tiff":
                    im.save(dest, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
                elif image_format == "bmp":
                    im.save(dest, format="BMP")

            created.append(dest)
            _emit(progress_cb, idx, total, f"Salvo: {dest.name}")

    return created


# ---------------------------------------------------------------------------
# 3. Exportar PDF → TXT e Markdown (estilo PDF2MD)
# ---------------------------------------------------------------------------

def export_text_and_markdown(
    pdf_path: str | Path,
    output_dir: str | Path,
    mode: Literal["md", "txt", "both"] = "md",
    export_md_images: bool = True,
    include_page_breaks: bool = False,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Exporta o PDF como Markdown estruturado (pymupdf4llm) e/ou Texto puro (.txt)."""
    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem

    created: list[Path] = []
    steps_total = 2 if mode == "both" else 1
    step_cur = 0

    if mode in ("md", "both"):
        _check_cancel(cancel_check)
        _emit(progress_cb, step_cur, steps_total, "Convertendo PDF para Markdown estruturado...")
        import pymupdf4llm

        img_dir = out_dir / f"{stem}_imagens"
        if export_md_images:
            img_dir.mkdir(parents=True, exist_ok=True)

        if include_page_breaks:
            chunks = pymupdf4llm.to_markdown(
                str(src_path),
                page_chunks=True,
                write_images=export_md_images,
                image_path=str(img_dir) if export_md_images else "",
            )
            parts_md: list[str] = []
            for idx, chunk in enumerate(chunks, start=1):
                _check_cancel(cancel_check)
                text = chunk.get("text", "") if isinstance(chunk, dict) else str(chunk)
                parts_md.append(f"<!-- Página {idx} -->\n\n{text.strip()}")
            md_content = "\n\n---\n\n".join(parts_md) + "\n"
        else:
            md_content = pymupdf4llm.to_markdown(
                str(src_path),
                write_images=export_md_images,
                image_path=str(img_dir) if export_md_images else "",
            )

        # Se pasta de imagens ficou vazia, remove para manter diretório limpo
        if export_md_images and img_dir.exists() and not any(img_dir.iterdir()):
            try:
                img_dir.rmdir()
            except OSError:
                pass

        md_dest = _unique_file(out_dir, stem, "md", never_overwrite)
        md_dest.write_text(md_content, encoding="utf-8")
        created.append(md_dest)
        step_cur += 1
        _emit(progress_cb, step_cur, steps_total, f"Markdown salvo: {md_dest.name}")

    if mode in ("txt", "both"):
        _check_cancel(cancel_check)
        _emit(progress_cb, step_cur, steps_total, "Extraindo texto puro (.txt)...")
        with pymupdf.open(str(src_path)) as doc:
            pages_txt: list[str] = []
            for idx, page in enumerate(doc, start=1):
                _check_cancel(cancel_check)
                txt = (page.get_text("text", sort=True) or "").strip()
                if include_page_breaks:
                    pages_txt.append(f"===== Página {idx} =====\n{txt}")
                else:
                    pages_txt.append(txt)
        full_txt = "\n\n".join(pages_txt) + "\n"
        txt_dest = _unique_file(out_dir, stem, "txt", never_overwrite)
        txt_dest.write_text(full_txt, encoding="utf-8")
        created.append(txt_dest)
        step_cur += 1
        _emit(progress_cb, step_cur, steps_total, f"Texto salvo: {txt_dest.name}")

    return created
