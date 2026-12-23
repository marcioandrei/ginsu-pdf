"""Motores do Bloco C — Otimização: OCR (Tesseract), Comprimir PDF e Achatar PDF."""

from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pymupdf
from PIL import Image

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


# ---------------------------------------------------------------------------
# 1. OCR (Tesseract multi-idioma)
# ---------------------------------------------------------------------------

def find_tesseract_executable() -> Path | None:
    """Localiza tesseract.exe no PATH ou nos diretórios padrão do Windows."""
    from_path = shutil.which("tesseract")
    if from_path:
        return Path(from_path)
    candidates = [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path.home() / "AppData" / "Local" / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def list_tesseract_languages() -> list[str]:
    """Lista os códigos de idiomas instalados no Tesseract."""
    exe = find_tesseract_executable()
    if not exe:
        return []
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            [str(exe), "--list-langs"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        langs: list[str] = []
        for ln in (res.stdout or "").splitlines():
            s = ln.strip()
            if s and not s.lower().startswith("list of available") and s != "osd":
                langs.append(s)
        return sorted(langs)
    except Exception:
        return []


def run_ocr_pdf(
    pdf_path: str | Path,
    languages: list[str],
    suffix: str = "_ocr",
    output_dir: str | Path | None = None,
    skip_pages_with_text: bool = True,
    dpi: int = 250,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[Path, int, int]:
    """Aplica Tesseract OCR página a página gerando PDF pesquisável.

    Retorna (caminho_salvo, paginas_com_ocr, paginas_puladas).
    """
    exe = find_tesseract_executable()
    if not exe:
        raise FileNotFoundError(
            "Tesseract OCR não foi encontrado neste computador.\n"
            "Instale o Tesseract-OCR (ex.: C:\\Program Files\\Tesseract-OCR\\tesseract.exe) e tente novamente."
        )

    installed = set(list_tesseract_languages())
    chosen = [lang for lang in languages if not installed or lang in installed]
    if not chosen:
        chosen = ["eng"] if "eng" in installed else (sorted(installed)[:1] or ["eng"])
    lang_arg = "+".join(chosen)

    src_path = Path(pdf_path)
    out_dir = Path(output_dir) if output_dir else src_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_suffix = suffix.strip() or "_ocr"
    dest = resolve_output_path(out_dir, f"{src_path.stem}{clean_suffix}.pdf", never_overwrite=never_overwrite)

    ocr_done = 0
    skipped = 0
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    out_doc = pymupdf.open()
    try:
        with pymupdf.open(str(src_path)) as src_doc, tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            total = len(src_doc)
            for idx, page in enumerate(src_doc, start=1):
                _check_cancel(cancel_check)
                existing_text = (page.get_text("text") or "").strip()
                if skip_pages_with_text and len(existing_text) >= 20:
                    _emit(progress_cb, idx, total, f"Página {idx}/{total} já possui texto (mantida original).")
                    out_doc.insert_pdf(src_doc, from_page=idx - 1, to_page=idx - 1)
                    skipped += 1
                    continue

                _emit(progress_cb, idx - 1, total, f"Executando OCR ({lang_arg}) na página {idx} de {total}...")
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                img_file = tmp_path / f"page_{idx}.png"
                pdf_base = tmp_path / f"page_{idx}_ocr"
                pix.save(str(img_file))

                cmd = [
                    str(exe),
                    str(img_file),
                    str(pdf_base),
                    "-l",
                    lang_arg,
                    "--dpi",
                    str(dpi),
                    "pdf",
                ]
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    creationflags=creationflags,
                )
                ocr_pdf_file = Path(f"{pdf_base}.pdf")
                if proc.returncode != 0 or not ocr_pdf_file.exists():
                    raise RuntimeError(f"Erro no Tesseract (pág. {idx}): {proc.stderr or proc.stdout}")

                with pymupdf.open(str(ocr_pdf_file)) as ocr_page_doc:
                    out_doc.insert_pdf(ocr_page_doc)
                ocr_done += 1
                _emit(progress_cb, idx, total, f"OCR concluído na página {idx} de {total}.")

        out_doc.save(str(dest), garbage=3, deflate=True)
    finally:
        out_doc.close()

    return dest, ocr_done, skipped


# ---------------------------------------------------------------------------
# 2. Comprimir PDF
# ---------------------------------------------------------------------------

@dataclass
class CompressResult:
    output_path: Path
    original_bytes: int
    compressed_bytes: int

    @property
    def reduction_pct(self) -> float:
        if self.original_bytes <= 0:
            return 0.0
        return (1.0 - self.compressed_bytes / self.original_bytes) * 100.0


def compress_pdf(
    pdf_path: str | Path,
    output_path: str | Path,
    profile: Literal["web", "ebook", "print"] = "ebook",
    strip_metadata: bool = True,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> CompressResult:
    """Comprime o PDF reamostrando imagens embutidas e otimizando streams sem perder texto vetorial."""
    src_path = Path(pdf_path)
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    original_bytes = src_path.stat().st_size

    # Parâmetros por perfil: (max_dim_px, jpeg_quality)
    profile_cfg = {
        "web": (1000, 62),
        "ebook": (1500, 75),
        "print": (2400, 86),
    }
    max_dim, quality = profile_cfg.get(profile, (1500, 75))

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        processed_xrefs: set[int] = set()

        for idx, page in enumerate(doc, start=1):
            _check_cancel(cancel_check)
            _emit(progress_cb, idx, total + 1, f"Otimizando imagens da página {idx} de {total}...")
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in processed_xrefs:
                    continue
                processed_xrefs.add(xref)
                try:
                    extracted = doc.extract_image(xref)
                    if not extracted or not extracted.get("image"):
                        continue
                    raw = extracted["image"]
                    with Image.open(io.BytesIO(raw)) as im:
                        # Preserva imagens com canal alfa ou muito pequenas
                        if im.mode in ("RGBA", "LA") or max(im.size) < 120:
                            continue
                        if im.mode != "RGB":
                            im = im.convert("RGB")
                        w, h = im.size
                        if max(w, h) > max_dim:
                            scale = max_dim / float(max(w, h))
                            im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, format="JPEG", quality=quality, optimize=True)
                        new_bytes = buf.getvalue()
                        if len(new_bytes) < len(raw):
                            page.replace_image(xref, stream=new_bytes)
                except Exception:
                    continue

        _check_cancel(cancel_check)
        _emit(progress_cb, total + 1, total + 1, "Salvando PDF otimizado...")
        if strip_metadata:
            doc.set_metadata({})
            try:
                doc.del_xml_metadata()
            except Exception:
                pass

        doc.save(
            str(dest),
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )

    compressed_bytes = dest.stat().st_size
    return CompressResult(dest, original_bytes, compressed_bytes)


# ---------------------------------------------------------------------------
# 3. Achatar PDF (Flatten)
# ---------------------------------------------------------------------------

def flatten_pdf(
    pdf_path: str | Path,
    output_path: str | Path,
    mode: Literal["forms", "raster"] = "forms",
    dpi: int = 200,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> Path:
    """Achata formulários/anotações (mantendo texto) ou rasteriza páginas completas."""
    src_path = Path(pdf_path)
    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_output_path(out_p.parent, out_p.name, never_overwrite=never_overwrite)

    if mode == "forms":
        _emit(progress_cb, 0, 2, "Achatando formulários e anotações...")
        with pymupdf.open(str(src_path)) as doc:
            _check_cancel(cancel_check)
            doc.bake(annots=True, widgets=True)
            _emit(progress_cb, 1, 2, "Salvando PDF achatado...")
            doc.save(str(dest), garbage=3, deflate=True)
        _emit(progress_cb, 2, 2, "Concluído.")
        return dest

    # Modo raster: transforma cada página em imagem (proteção máxima)
    out_doc = pymupdf.open()
    try:
        with pymupdf.open(str(src_path)) as src_doc:
            total = len(src_doc)
            for idx, page in enumerate(src_doc, start=1):
                _check_cancel(cancel_check)
                _emit(progress_cb, idx - 1, total, f"Rasterizando página {idx} de {total} ({dpi} DPI)...")
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                rect = page.rect
                new_page = out_doc.new_page(width=rect.width, height=rect.height)
                new_page.insert_image(rect, stream=pix.tobytes("jpeg", jpg_quality=90))
                _emit(progress_cb, idx, total, f"Página {idx}/{total} achatada.")
        out_doc.save(str(dest), garbage=3, deflate=True)
    finally:
        out_doc.close()

    return dest
