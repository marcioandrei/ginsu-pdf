"""Motor completo da ferramenta Dividir PDF (6 modos) usando PyMuPDF + NumPy."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pymupdf
import numpy as np

ProgressCallback = Callable[[int, int, str], None]
CancelCheck = Callable[[], bool]

_INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


@dataclass
class SplitPart:
    """Representa um arquivo PDF resultante da divisão (páginas 1-indexed, inclusivas)."""

    start_page: int
    end_page: int
    filename: str
    label: str = ""


@dataclass
class KeywordHit:
    """Ocorrência detectada na busca por palavras-chave."""

    page_num: int  # 1-indexed
    keyword: str
    snippet: str


@dataclass
class BlankPageInfo:
    """Informações sobre uma página em branco detectada."""

    page_num: int  # 1-indexed
    dark_ratio_pct: float


@dataclass
class BookmarkEntry:
    """Marcador (outline) extraído do PDF."""

    level: int
    title: str
    page_num: int  # 1-indexed


class OperationCancelled(Exception):
    """Sinaliza cancelamento solicitado pelo usuário."""


def sanitize_filename(name: str, fallback: str = "parte") -> str:
    """Remove caracteres inválidos para nomes de arquivo no Windows."""
    cleaned = _INVALID_FILENAME_RE.sub("_", name).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if len(cleaned) > 100:
        cleaned = cleaned[:100].rstrip(" .")
    return cleaned or fallback


def resolve_output_path(output_dir: Path, filename: str, never_overwrite: bool = True) -> Path:
    """Garante extensão .pdf e evita sobrescrever arquivos existentes quando configurado."""
    if not filename.lower().endswith(".pdf"):
        filename = f"{filename}.pdf"
    stem = sanitize_filename(Path(filename).stem, "parte")
    candidate = output_dir / f"{stem}.pdf"
    if not never_overwrite or not candidate.exists():
        return candidate

    counter = 1
    while True:
        alt = output_dir / f"{stem}_{counter}.pdf"
        if not alt.exists():
            return alt
        counter += 1


def _check_cancel(cancel_check: CancelCheck | None) -> None:
    if cancel_check is not None and cancel_check():
        raise OperationCancelled("Operação cancelada pelo usuário.")


def _emit_progress(progress_cb: ProgressCallback | None, cur: int, total: int, msg: str) -> None:
    if progress_cb is not None:
        progress_cb(cur, max(1, total), msg)


def export_parts(
    pdf_path: str | Path,
    parts: list[SplitPart],
    output_dir: str | Path,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Exporta uma lista de SplitPart a partir do PDF original."""
    if not parts:
        return []

    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    created: list[Path] = []
    total = len(parts)

    with pymupdf.open(str(src_path)) as src_doc:
        num_pages = len(src_doc)
        for idx, part in enumerate(parts, start=1):
            _check_cancel(cancel_check)
            s = max(1, min(num_pages, part.start_page))
            e = max(s, min(num_pages, part.end_page))
            dest_path = resolve_output_path(out_dir, part.filename, never_overwrite=never_overwrite)

            _emit_progress(progress_cb, idx - 1, total, f"Exportando {dest_path.name} (págs. {s}–{e})...")
            out_doc = pymupdf.open()
            try:
                out_doc.insert_pdf(src_doc, from_page=s - 1, to_page=e - 1)
                out_doc.save(str(dest_path), garbage=3, deflate=True)
            finally:
                out_doc.close()

            created.append(dest_path)
            _emit_progress(progress_cb, idx, total, f"Salvo: {dest_path.name}")

    return created


# ---------------------------------------------------------------------------
# Modo 2: Capítulos / Seções (Bookmarks / Outlines)
# ---------------------------------------------------------------------------

def get_bookmarks(pdf_path: str | Path, max_level: int | None = None) -> list[BookmarkEntry]:
    """Extrai bookmarks do PDF filtrados pelo nível máximo (1, 2 ou None para todos)."""
    entries: list[BookmarkEntry] = []
    with pymupdf.open(str(pdf_path)) as doc:
        total_pages = len(doc)
        for level, title, page in doc.get_toc():
            if max_level is not None and level > max_level:
                continue
            if 1 <= page <= total_pages:
                entries.append(BookmarkEntry(level=level, title=title.strip() or f"Seção pág. {page}", page_num=page))
    return entries


def build_bookmark_parts(
    pdf_path: str | Path,
    selected_bookmarks: list[BookmarkEntry],
    use_titles: bool = True,
) -> list[SplitPart]:
    """Constrói SplitParts a partir dos marcadores selecionados pelo usuário."""
    if not selected_bookmarks:
        return []

    stem = Path(pdf_path).stem
    with pymupdf.open(str(pdf_path)) as doc:
        total_pages = len(doc)

    # Ordenar por página mantendo a primeira ocorrência quando dois marcadores caem na mesma página
    ordered = sorted(selected_bookmarks, key=lambda b: b.page_num)
    deduped: list[BookmarkEntry] = []
    seen_pages: set[int] = set()
    for bm in ordered:
        if bm.page_num not in seen_pages:
            seen_pages.add(bm.page_num)
            deduped.append(bm)

    parts: list[SplitPart] = []
    # Se o primeiro capítulo começar depois da pág. 1, preserva capa/sumário
    if deduped[0].page_num > 1:
        parts.append(
            SplitPart(
                start_page=1,
                end_page=deduped[0].page_num - 1,
                filename=f"00_{stem}_inicio.pdf",
                label="Páginas iniciais",
            )
        )

    for idx, bm in enumerate(deduped, start=1):
        start = bm.page_num
        end = (deduped[idx].page_num - 1) if idx < len(deduped) else total_pages
        end = max(start, end)
        if use_titles:
            fname = f"{idx:02d}_{sanitize_filename(bm.title, f'cap_{idx:02d}')}.pdf"
        else:
            fname = f"{stem}_cap{idx:02d}_p{start}-{end}.pdf"
        parts.append(SplitPart(start_page=start, end_page=end, filename=fname, label=bm.title))

    return parts


# ---------------------------------------------------------------------------
# Modo 3: Páginas em Branco
# ---------------------------------------------------------------------------

def detect_blank_pages(
    pdf_path: str | Path,
    threshold_pct: float = 0.15,
    ignore_margins: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[BlankPageInfo]:
    """Detecta páginas em branco combinando verificação de texto e densidade de tinta."""
    blanks: list[BlankPageInfo] = []
    matrix = pymupdf.Matrix(0.5, 0.5)  # ~36 DPI — ultra rápido e suficiente para densidade de tinta

    with pymupdf.open(str(pdf_path)) as doc:
        total = len(doc)
        for i, page in enumerate(doc):
            _check_cancel(cancel_check)
            _emit_progress(progress_cb, i + 1, total, f"Analisando página {i + 1} de {total}...")

            rect = page.rect
            clip = (
                pymupdf.Rect(
                    rect.width * 0.05,
                    rect.height * 0.07,
                    rect.width * 0.95,
                    rect.height * 0.93,
                )
                if ignore_margins
                else rect
            )

            # Se houver texto real na área útil, não é uma página em branco
            if (page.get_text("text", clip=clip) or "").strip():
                continue

            pix = page.get_pixmap(matrix=matrix, colorspace=pymupdf.csGRAY, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
            if ignore_margins and pix.height >= 20 and pix.width >= 20:
                mh = max(1, int(pix.height * 0.07))
                mw = max(1, int(pix.width * 0.05))
                arr = arr[mh : pix.height - mh, mw : pix.width - mw]
            if arr.size == 0:
                dark_pct = 0.0
            else:
                dark_pct = float(np.count_nonzero(arr < 235)) * 100.0 / float(arr.size)
            if dark_pct <= threshold_pct:
                blanks.append(BlankPageInfo(page_num=i + 1, dark_ratio_pct=dark_pct))

    return blanks


def build_blank_split_parts(
    pdf_path: str | Path,
    blank_pages: list[int],
    discard_blank: bool = True,
) -> list[SplitPart]:
    """Cria segmentos divididos pelas páginas em branco selecionadas."""
    stem = Path(pdf_path).stem
    with pymupdf.open(str(pdf_path)) as doc:
        total_pages = len(doc)

    blank_set = sorted({p for p in blank_pages if 1 <= p <= total_pages})
    if not blank_set:
        return [SplitPart(1, total_pages, f"{stem}_parte01.pdf", "Documento completo")]

    parts: list[SplitPart] = []
    cur_start = 1
    part_idx = 1

    for bp in blank_set:
        end = (bp - 1) if discard_blank else bp
        if cur_start <= end:
            parts.append(
                SplitPart(
                    start_page=cur_start,
                    end_page=end,
                    filename=f"{stem}_parte{part_idx:02d}_p{cur_start}-{end}.pdf",
                    label=f"Parte {part_idx} (págs. {cur_start}–{end})",
                )
            )
            part_idx += 1
        cur_start = bp + 1

    if cur_start <= total_pages:
        parts.append(
            SplitPart(
                start_page=cur_start,
                end_page=total_pages,
                filename=f"{stem}_parte{part_idx:02d}_p{cur_start}-{total_pages}.pdf",
                label=f"Parte {part_idx} (págs. {cur_start}–{total_pages})",
            )
        )

    return parts


# ---------------------------------------------------------------------------
# Modo 4: Palavras-chave (Automático)
# ---------------------------------------------------------------------------

def detect_keyword_pages(
    pdf_path: str | Path,
    keywords: list[str],
    top_only: bool = True,
    use_regex: bool = False,
    case_sensitive: bool = False,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[KeywordHit]:
    """Detecta páginas onde as palavras-chave configuradas aparecem."""
    clean_kws = [k.strip() for k in keywords if k.strip()]
    if not clean_kws:
        return []

    flags = 0 if case_sensitive else re.IGNORECASE
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for kw in clean_kws:
        pattern_str = kw if use_regex else re.escape(kw)
        try:
            compiled.append((kw, re.compile(pattern_str, flags)))
        except re.error:
            compiled.append((kw, re.compile(re.escape(kw), flags)))

    hits: list[KeywordHit] = []
    with pymupdf.open(str(pdf_path)) as doc:
        total = len(doc)
        for i, page in enumerate(doc):
            _check_cancel(cancel_check)
            _emit_progress(progress_cb, i + 1, total, f"Verificando texto da página {i + 1} de {total}...")
            clip = pymupdf.Rect(0, 0, page.rect.width, page.rect.height * 0.28) if top_only else None
            text = page.get_text("text", clip=clip) or ""
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            matched_hit: KeywordHit | None = None
            for ln in lines:
                for kw, rx in compiled:
                    if rx.search(ln):
                        snippet = ln if len(ln) <= 72 else ln[:69] + "..."
                        matched_hit = KeywordHit(page_num=i + 1, keyword=kw, snippet=snippet)
                        break
                if matched_hit is not None:
                    break
            if matched_hit is not None:
                hits.append(matched_hit)

    return hits


def build_keyword_split_parts(
    pdf_path: str | Path,
    selected_hits: list[KeywordHit],
) -> list[SplitPart]:
    """Constrói SplitParts a partir das páginas com palavras-chave confirmadas."""
    if not selected_hits:
        return []

    stem = Path(pdf_path).stem
    with pymupdf.open(str(pdf_path)) as doc:
        total_pages = len(doc)

    ordered = sorted(selected_hits, key=lambda h: h.page_num)
    deduped: list[KeywordHit] = []
    seen: set[int] = set()
    for h in ordered:
        if h.page_num not in seen and 1 <= h.page_num <= total_pages:
            seen.add(h.page_num)
            deduped.append(h)

    parts: list[SplitPart] = []
    if deduped[0].page_num > 1:
        parts.append(
            SplitPart(
                start_page=1,
                end_page=deduped[0].page_num - 1,
                filename=f"00_{stem}_inicio.pdf",
                label="Páginas iniciais",
            )
        )

    for idx, hit in enumerate(deduped, start=1):
        start = hit.page_num
        end = (deduped[idx].page_num - 1) if idx < len(deduped) else total_pages
        end = max(start, end)
        safe_title = sanitize_filename(hit.snippet, f"secao_{idx:02d}")
        parts.append(
            SplitPart(
                start_page=start,
                end_page=end,
                filename=f"{idx:02d}_{safe_title}.pdf",
                label=hit.snippet,
            )
        )

    return parts


# ---------------------------------------------------------------------------
# Modo 5: Por Tamanho (MB)
# ---------------------------------------------------------------------------

def split_by_size(
    pdf_path: str | Path,
    max_mb: float,
    output_dir: str | Path,
    never_overwrite: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> tuple[list[Path], list[str]]:
    """Divide o PDF em partes respeitando o limite máximo em MB.

    Retorna (arquivos_criados, avisos).
    """
    src_path = Path(pdf_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem
    max_bytes = int(max(0.1, max_mb) * 1024 * 1024)

    created: list[Path] = []
    warnings: list[str] = []

    with pymupdf.open(str(src_path)) as src_doc:
        total_pages = len(src_doc)
        cur_start = 0  # 0-indexed
        part_idx = 1

        while cur_start < total_pages:
            _check_cancel(cancel_check)
            _emit_progress(
                progress_cb,
                cur_start,
                total_pages,
                f"Calculando parte {part_idx} (a partir da pág. {cur_start + 1}/{total_pages})...",
            )

            # Busca binária para encontrar o maior bloco [cur_start..best_end] <= max_bytes
            lo = cur_start
            hi = total_pages - 1
            best_end = cur_start
            best_bytes: bytes | None = None

            def _measure(end_idx: int) -> bytes:
                tmp = pymupdf.open()
                try:
                    tmp.insert_pdf(src_doc, from_page=cur_start, to_page=end_idx)
                    return tmp.tobytes(garbage=3, deflate=True)
                finally:
                    tmp.close()

            # Primeiro testa se todo o restante já cabe
            full_data = _measure(hi)
            if len(full_data) <= max_bytes:
                best_end = hi
                best_bytes = full_data
            else:
                # Testa página única
                single_data = _measure(cur_start)
                if len(single_data) > max_bytes:
                    best_end = cur_start
                    best_bytes = single_data
                    warnings.append(
                        f"A página {cur_start + 1} sozinha tem {len(single_data) / (1024 * 1024):.2f} MB "
                        f"(acima do limite de {max_mb:.1f} MB) e foi salva individualmente."
                    )
                else:
                    best_end = cur_start
                    best_bytes = single_data
                    lo = cur_start + 1
                    while lo <= hi:
                        _check_cancel(cancel_check)
                        mid = (lo + hi) // 2
                        data = _measure(mid)
                        if len(data) <= max_bytes:
                            best_end = mid
                            best_bytes = data
                            lo = mid + 1
                        else:
                            hi = mid - 1

            dest = resolve_output_path(
                out_dir,
                f"{stem}_parte{part_idx:02d}_p{cur_start + 1}-{best_end + 1}.pdf",
                never_overwrite=never_overwrite,
            )
            dest.write_bytes(best_bytes)
            created.append(dest)
            cur_start = best_end + 1
            part_idx += 1

        _emit_progress(progress_cb, total_pages, total_pages, f"Concluído: {len(created)} arquivo(s) gerado(s).")

    return created, warnings


# ---------------------------------------------------------------------------
# Modo 6: Por Quantidade de Páginas
# ---------------------------------------------------------------------------

def build_page_count_parts(
    pdf_path: str | Path,
    quantity: int,
    every_n_pages: bool = True,
) -> list[SplitPart]:
    """Constrói SplitParts a cada N páginas ou em N partes iguais."""
    stem = Path(pdf_path).stem
    with pymupdf.open(str(pdf_path)) as doc:
        total_pages = len(doc)

    qty = max(1, quantity)
    parts: list[SplitPart] = []

    if every_n_pages:
        part_idx = 1
        for start in range(1, total_pages + 1, qty):
            end = min(total_pages, start + qty - 1)
            parts.append(
                SplitPart(
                    start_page=start,
                    end_page=end,
                    filename=f"{stem}_parte{part_idx:02d}_p{start}-{end}.pdf",
                    label=f"Parte {part_idx}",
                )
            )
            part_idx += 1
    else:
        num_parts = min(qty, total_pages)
        base_size = total_pages // num_parts
        remainder = total_pages % num_parts
        cur = 1
        for idx in range(1, num_parts + 1):
            size = base_size + (1 if idx <= remainder else 0)
            end = min(total_pages, cur + size - 1)
            parts.append(
                SplitPart(
                    start_page=cur,
                    end_page=end,
                    filename=f"{stem}_parte{idx:02d}_p{cur}-{end}.pdf",
                    label=f"Parte {idx}",
                )
            )
            cur = end + 1

    return parts
