"""Motores do Bloco C — Hardware: Scanner Windows WIA → PDF e Impressão nativa de PDF."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from ginsu_pdf.core.organizer import parse_page_spec
from ginsu_pdf.core.splitter import CancelCheck, OperationCancelled, ProgressCallback


@dataclass
class ScannerDeviceInfo:
    device_id: str
    name: str


# ---------------------------------------------------------------------------
# 1. Scanner Windows WIA (Windows Image Acquisition)
# ---------------------------------------------------------------------------

def list_wia_scanners() -> list[ScannerDeviceInfo]:
    """Lista scanners compatíveis com Windows WIA conectados ao PC."""
    try:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            manager = win32com.client.Dispatch("WIA.DeviceManager")
            devices: list[ScannerDeviceInfo] = []
            for i in range(1, manager.DeviceInfos.Count + 1):
                info = manager.DeviceInfos.Item(i)
                if info.Type == 1:  # WiaDeviceType.ScannerDeviceType == 1
                    name = str(info.Properties("Name").Value)
                    devices.append(ScannerDeviceInfo(device_id=str(info.DeviceID), name=name))
                del info
            del manager
            return devices
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        return []


def scan_wia_pages(
    device_id: str | None,
    color_mode: str = "color",
    dpi: int = 300,
    use_adf: bool = False,
    duplex: bool = False,
    progress_cb: ProgressCallback | None = None,
    cancel_check: CancelCheck | None = None,
) -> list[Path]:
    """Digitaliza uma ou mais páginas via WIA e retorna os caminhos das imagens temporárias."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    scanned_files: list[Path] = []
    out_dir = Path(tempfile.mkdtemp(prefix="ginsu_scan_"))

    try:
        manager = win32com.client.Dispatch("WIA.DeviceManager")
        target_info = None
        for i in range(1, manager.DeviceInfos.Count + 1):
            info = manager.DeviceInfos.Item(i)
            if info.Type != 1:
                continue
            if not device_id or str(info.DeviceID) == device_id:
                target_info = info
                break

        if target_info is None:
            raise RuntimeError("Nenhum scanner WIA foi encontrado. Verifique se o scanner está ligado e conectado.")

        device = target_info.Connect()

        # Configura alimentador ADF / Duplex quando solicitado
        if use_adf:
            try:
                handling = 1  # FEEDER
                if duplex:
                    handling |= 4  # DUPLEX
                device.Properties("Document Handling Select").Value = handling
            except Exception:
                pass

        item = device.Items.Item(1)

        # Intent: 1 = Color, 2 = Grayscale, 4 = Text (B&W)
        intent_map = {"color": 1, "gray": 2, "bw": 4}
        for prop_name, val in (
            ("Current Intent", intent_map.get(color_mode, 1)),
            ("Horizontal Resolution", dpi),
            ("Vertical Resolution", dpi),
        ):
            try:
                item.Properties(prop_name).Value = val
            except Exception:
                pass

        page_num = 0
        while True:
            if cancel_check is not None and cancel_check():
                raise OperationCancelled("Digitalização cancelada.")
            page_num += 1
            if progress_cb is not None:
                progress_cb(page_num, page_num + 1, f"Digitalizando página {page_num}...")
            try:
                img = item.Transfer("{B96B3CAF-0728-11D3-9D7B-0000F81EF32E}")  # PNG format GUID
                dest = out_dir / f"scan_{page_num:03d}.png"
                img.SaveFile(str(dest))
                scanned_files.append(dest)
            except Exception:
                # ADF vazio normalmente encerra com exceção COM após a última folha
                if page_num > 1 and use_adf:
                    break
                if page_num == 1:
                    raise
                break

            if not use_adf:
                break

        return scanned_files
    finally:
        pythoncom.CoUninitialize()


def open_scanner_properties_dialog(device_id: str | None = None) -> None:
    """Abre a janela nativa de configuração/propriedades do scanner Windows WIA."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        manager = win32com.client.Dispatch("WIA.DeviceManager")
        target_info = None
        for i in range(1, manager.DeviceInfos.Count + 1):
            info = manager.DeviceInfos.Item(i)
            if info.Type != 1:
                continue
            if not device_id or str(info.DeviceID) == device_id:
                target_info = info
                break

        if target_info is None:
            raise RuntimeError("Nenhum scanner WIA foi encontrado. Conecte o scanner e tente novamente.")

        device = target_info.Connect()
        common_dlg = win32com.client.Dispatch("WIA.CommonDialog")
        try:
            common_dlg.ShowDeviceProperties(device)
        except Exception:
            common_dlg.ShowItemProperties(device.Items.Item(1))
        del common_dlg
        del device
        del target_info
        del manager
    finally:
        pythoncom.CoUninitialize()


# ---------------------------------------------------------------------------
# 2. Impressão nativa de PDF via QtPrintSupport (QPrinter + PyMuPDF)
# ---------------------------------------------------------------------------

def list_system_printers() -> tuple[list[str], str]:
    """Retorna (nomes_das_impressoras, impressora_padrao)."""
    names = [p.printerName() for p in QPrinterInfo.availablePrinters()]
    default_name = QPrinterInfo.defaultPrinterName()
    return names, default_name


def print_pdf_document(
    pdf_path: str | Path,
    printer_name: str,
    copies: int = 1,
    page_spec: str = "",
    duplex: bool = False,
    fit_to_page: bool = True,
) -> int:
    """Imprime o PDF diretamente na impressora selecionada no Windows. Retorna total de páginas impressas."""
    src_path = Path(pdf_path)
    if not src_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {src_path}")

    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    if printer_name:
        printer.setPrinterName(printer_name)
    printer.setCopyCount(max(1, copies))
    if duplex:
        printer.setDuplex(QPrinter.DuplexMode.DuplexAuto)
    else:
        printer.setDuplex(QPrinter.DuplexMode.DuplexNone)

    with pymupdf.open(str(src_path)) as doc:
        total = len(doc)
        if page_spec.strip():
            pages = parse_page_spec(page_spec, total)
        else:
            pages = list(range(1, total + 1))

        if not pages:
            raise ValueError("Nenhuma página válida informada para impressão.")

        painter = QPainter()
        if not painter.begin(printer):
            raise RuntimeError(f"Não foi possível iniciar a impressão em '{printer.printerName()}'.")

        try:
            render_dpi = min(300, max(150, printer.resolution()))
            for idx, pnum in enumerate(pages):
                if idx > 0:
                    printer.newPage()
                page = doc[pnum - 1]
                pix = page.get_pixmap(dpi=render_dpi, alpha=False)
                qimg = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()

                target_rect = QRectF(printer.pageRect(QPrinter.Unit.DevicePixel))
                if fit_to_page:
                    scaled = qimg.scaled(
                        int(target_rect.width()),
                        int(target_rect.height()),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    x = (target_rect.width() - scaled.width()) / 2.0
                    y = (target_rect.height() - scaled.height()) / 2.0
                    painter.drawImage(int(x), int(y), scaled)
                else:
                    painter.drawImage(0, 0, qimg)
        finally:
            painter.end()

    return len(pages)
