"""Gera o ícone .ico oficial da faca Ginsu e compila o executável Windows (.exe)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from ginsu_pdf.app_info import APP_VERSION  # noqa: E402
from ginsu_pdf.icons import svg_pixmap  # noqa: E402

ASSETS_DIR = ROOT_DIR / "assets"
RELEASE_DIR = ROOT_DIR / "release"
ICO_PATH = ASSETS_DIR / "ginsu_pdf.ico"


def generate_ico() -> Path:
    """Renderiza o SVG oficial da faca Ginsu em um arquivo .ico multi-resolução."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    _ = app

    # Cria ícone sobre fundo escuro arredondado para se destacar na barra de tarefas/Explorer
    sizes = [256, 128, 64, 48, 32, 16]
    tmp_png = ASSETS_DIR / "_icon_256.png"
    pm = svg_pixmap("knife", "#ef4444", 200)
    pm.save(str(tmp_png))

    fg = Image.open(tmp_png).convert("RGBA")
    base = Image.new("RGBA", (256, 256), (11, 15, 25, 255))
    # Desenha borda sutil arredondada via máscara
    from PIL import ImageDraw

    mask = Image.new("L", (256, 256), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([8, 8, 248, 248], radius=48, fill=255)
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    canvas.paste(base, (0, 0), mask)
    canvas.paste(fg, (28, 28), fg)

    canvas.save(ICO_PATH, format="ICO", sizes=[(s, s) for s in sizes])
    try:
        tmp_png.unlink()
    except OSError:
        pass
    print(f"ICO gerado: {ICO_PATH}")
    return ICO_PATH


def build_executable(ico_path: Path) -> Path:
    """Compila o executável único Windows via PyInstaller excluindo módulos Qt não utilizados."""
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    exe_name = f"Ginsu PDF {APP_VERSION}"

    excluded = [
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic",
        "PySide6.Qt3DExtras",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtQuick3D",
        "PySide6.QtQml",
        "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtBluetooth",
        "PySide6.QtPositioning",
        "PySide6.QtSensors",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "tkinter",
        "matplotlib",
        "scipy",
    ]

    work_dir = Path(tempfile.mkdtemp(prefix="ginsu_pyi_"))
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        exe_name,
        "--icon",
        str(ico_path),
        "--distpath",
        str(RELEASE_DIR),
        "--workpath",
        str(work_dir / "work"),
        "--specpath",
        str(work_dir),
        "--collect-submodules",
        "pymupdf4llm",
    ]
    for mod in excluded:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(ROOT_DIR / "main.py"))

    print("Executando PyInstaller...")
    try:
        subprocess.run(cmd, check=True, cwd=str(ROOT_DIR))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    out_exe = RELEASE_DIR / f"{exe_name}.exe"
    if not out_exe.exists():
        raise FileNotFoundError(f"Executável não encontrado em {out_exe}")
    print(f"BUILD_OK: {out_exe} ({out_exe.stat().st_size / (1024 * 1024):.1f} MB)")
    return out_exe


def build_installer() -> Path | None:
    """Compila o instalador Windows Setup via NSIS (makensis.exe), se instalado."""
    nsi_script = ROOT_DIR / "scripts" / "installer.nsi"
    makensis = shutil.which("makensis")
    if not makensis:
        for cand in (
            Path(r"C:\Program Files (x86)\NSIS\makensis.exe"),
            Path(r"C:\Program Files\NSIS\makensis.exe"),
        ):
            if cand.exists():
                makensis = str(cand)
                break
    if not makensis or not nsi_script.exists():
        print("NSIS não encontrado; pulando geração do instalador Setup.")
        return None

    print(f"Compilando instalador NSIS com {makensis}...")
    subprocess.run([makensis, str(nsi_script)], check=True, cwd=str(ROOT_DIR))
    setup_exe = RELEASE_DIR / f"Ginsu PDF Setup {APP_VERSION}.exe"
    if setup_exe.exists():
        print(f"SETUP_OK: {setup_exe} ({setup_exe.stat().st_size / (1024 * 1024):.1f} MB)")
        return setup_exe
    return None


def main() -> int:
    ico = generate_ico()
    build_executable(ico)
    build_installer()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
