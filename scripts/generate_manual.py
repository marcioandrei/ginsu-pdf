"""Gera screenshots reais do Ginsu PDF e compila o Manual Profissional em PDF e Markdown."""

from __future__ import annotations

import base64
import io
import os
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw
from PySide6.QtCore import QEventLoop, QMarginsF, QTimer, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from ginsu_pdf.app_info import APP_AUTHOR, APP_COPYRIGHT, APP_NAME, APP_VERSION  # noqa: E402
from ginsu_pdf.core.splitter import detect_keyword_pages  # noqa: E402
from ginsu_pdf.ui.main_window import MainWindow  # noqa: E402

DOCS_DIR = ROOT_DIR / "docs"
SHOTS_DIR = DOCS_DIR / "screenshots"
PDF_OUT = DOCS_DIR / "Manual-Ginsu-PDF.pdf"
MD_OUT = DOCS_DIR / "MANUAL.md"


def build_demo_pdf(dest: Path) -> Path:
    """Cria um PDF acadêmico fictício bem diagramado para demonstrar o app nas capturas."""
    doc = pymupdf.open()

    # Gera gráfico ilustrativo para a página 4
    chart = Image.new("RGB", (600, 320), (248, 250, 252))
    draw = ImageDraw.Draw(chart)
    draw.rectangle([20, 20, 580, 300], outline=(203, 213, 225), width=2)
    bars = [(80, 190, (59, 130, 246)), (180, 120, (16, 185, 129)), (280, 95, (239, 68, 68)), (380, 150, (139, 92, 246)), (480, 75, (249, 115, 22))]
    for x, top_y, color in bars:
        draw.rectangle([x, top_y, x + 54, 270], fill=color)
    draw.line([(50, 270), (555, 270)], fill=(71, 85, 105), width=2)
    buf = io.BytesIO()
    chart.save(buf, format="PNG")
    chart_bytes = buf.getvalue()

    # Página 1 — Capa
    p1 = doc.new_page(width=595, height=842)
    p1.draw_rect(pymupdf.Rect(0, 0, 595, 240), color=None, fill=(0.07, 0.10, 0.16))
    p1.insert_text((56, 110), "FUNDAMENTOS DE METODOLOGIA", fontsize=24, color=(1, 1, 1))
    p1.insert_text((56, 145), "CIENTÍFICA E ANÁLISE DE DADOS", fontsize=22, color=(0.94, 0.27, 0.27))
    p1.insert_text((56, 195), "Caderno de Estudos — Edição Demonstrativa", fontsize=13, color=(0.75, 0.80, 0.88))
    p1.insert_text((56, 320), "Sumário", fontsize=16, color=(0.06, 0.09, 0.16))
    for idx, line in enumerate([
        "Capítulo 1 — Introdução e Objetivos ....................................... 2",
        "Capítulo 2 — Revisão de Literatura ........................................ 4",
        "Capítulo 3 — Resultados e Discussão ...................................... 7",
    ]):
        p1.insert_text((56, 360 + idx * 28), line, fontsize=12, color=(0.25, 0.30, 0.38))

    # Páginas 2-3 — Capítulo 1
    p2 = doc.new_page()
    p2.insert_text((56, 78), "Capítulo 1 — Introdução e Objetivos", fontsize=19, color=(0.06, 0.09, 0.16))
    p2.draw_line((56, 92), (539, 92), color=(0.94, 0.27, 0.27), width=2)
    p2.insert_textbox(
        pymupdf.Rect(56, 115, 539, 760),
        (
            "Este documento de demonstração ilustra como o Ginsu PDF identifica automaticamente "
            "capítulos, intervalos de páginas, figuras embutidas e páginas em branco separadoras.\n\n"
            "Em fluxos acadêmicos e administrativos, é comum lidar com apostilas extensas, livros "
            "digitalizados e relatórios compostos por múltiplas seções. A divisão precisa permite "
            "compartilhar apenas o trecho necessário com alunos e colegas.\n\n"
            "1.1 Contexto do Estudo\n"
            "Ferramentas locais e rápidas evitam o envio de documentos sensíveis para servidores "
            "externos, garantindo privacidade total e alto desempenho mesmo em arquivos grandes."
        ),
        fontsize=12,
        lineheight=1.5,
    )

    p3 = doc.new_page()
    p3.insert_text((56, 72), "1.2 Estrutura do Trabalho", fontsize=15)
    p3.insert_textbox(
        pymupdf.Rect(56, 105, 539, 760),
        "Continuação da seção introdutória com detalhamento dos objetivos específicos e da organização dos capítulos.",
        fontsize=12,
        lineheight=1.5,
    )

    # Página 4 — Capítulo 2 com figura
    p4 = doc.new_page()
    p4.insert_text((56, 78), "Capítulo 2 — Revisão de Literatura", fontsize=19, color=(0.06, 0.09, 0.16))
    p4.draw_line((56, 92), (539, 92), color=(0.23, 0.51, 0.96), width=2)
    p4.insert_textbox(
        pymupdf.Rect(56, 115, 539, 240),
        "A Figura 1 apresenta um comparativo ilustrativo de desempenho entre diferentes métodos de processamento de documentos.",
        fontsize=12,
        lineheight=1.5,
    )
    p4.insert_image(pymupdf.Rect(68, 220, 528, 465), stream=chart_bytes)
    p4.insert_text((175, 490), "Figura 1 — Comparativo ilustrativo de desempenho.", fontsize=10, color=(0.35, 0.40, 0.48))

    # Página 5 — Em branco (separador)
    doc.new_page()

    # Página 6 — Continuação
    p6 = doc.new_page()
    p6.insert_text((56, 72), "2.2 Síntese dos Achados", fontsize=15)
    p6.insert_textbox(
        pymupdf.Rect(56, 105, 539, 700),
        "Síntese dos principais estudos analisados e critérios metodológicos adotados.",
        fontsize=12,
        lineheight=1.5,
    )

    # Página 7-8 — Capítulo 3
    p7 = doc.new_page()
    p7.insert_text((56, 78), "Capítulo 3 — Resultados e Discussão", fontsize=19, color=(0.06, 0.09, 0.16))
    p7.draw_line((56, 92), (539, 92), color=(0.06, 0.73, 0.51), width=2)
    p7.insert_textbox(
        pymupdf.Rect(56, 115, 539, 720),
        "Os resultados demonstram ganho expressivo de produtividade ao combinar divisão inteligente, OCR multi-idioma e visualizador proporcional.",
        fontsize=12,
        lineheight=1.5,
    )

    p8 = doc.new_page()
    p8.insert_text((56, 72), "Considerações Finais", fontsize=16)
    p8.insert_textbox(
        pymupdf.Rect(56, 108, 539, 720),
        "Conclusões finais e recomendações para trabalhos futuros.",
        fontsize=12,
        lineheight=1.5,
    )

    doc.set_toc([
        [1, "Capítulo 1 — Introdução e Objetivos", 2],
        [1, "Capítulo 2 — Revisão de Literatura", 4],
        [1, "Capítulo 3 — Resultados e Discussão", 7],
    ])
    doc.save(str(dest))
    doc.close()
    return dest


def capture_all_screenshots(app: QApplication, demo_pdf: Path) -> dict[str, Path]:
    """Abre o Ginsu PDF real, popula com o PDF de demonstração e captura todas as telas."""
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    shots: dict[str, Path] = {}

    w = MainWindow()
    w.resize(1240, 800)
    w._apply_theme("dark", "#ef4444", persist=False)
    w.show()
    app.processEvents()

    def snap(key: str, filename: str, widget=None) -> None:
        app.processEvents()
        target = widget or w
        out_path = SHOTS_DIR / filename
        target.grab().save(str(out_path))
        shots[key] = out_path

    # 1. Dividir — Intervalos com miniaturas reais
    w._select_nav("split")
    w.split_view._on_file_loaded([str(demo_pdf)])
    w.split_view._range_rows[0].spin_start.setValue(1)
    w.split_view._range_rows[0].spin_end.setValue(3)
    w.split_view._range_rows[0].edit_name.setText("_cap01")
    w.split_view._range_rows[1].spin_start.setValue(4)
    w.split_view._range_rows[1].spin_end.setValue(6)
    w.split_view._range_rows[1].edit_name.setText("_cap02")
    w.split_view.tabs.setCurrentIndex(0)
    snap("split_intervals", "01-dividir-intervalos.png")

    # 2. Dividir — Capítulos (Bookmarks reais)
    w.split_view.tabs.setCurrentIndex(1)
    snap("split_chapters", "02-dividir-capitulos.png")

    # 3. Dividir — Palavras-chave com detecção real
    w.split_view.tabs.setCurrentIndex(3)
    hits = detect_keyword_pages(demo_pdf, ["Capítulo", "Chapter"], top_only=True)
    w.split_view._on_keywords_detected(hits)
    snap("split_keywords", "03-dividir-palavras-chave.png")

    # 4. Recortar Páginas (Crop) em Tema Claro + Esmeralda
    w._apply_theme("light", "#10b981", persist=False)
    w._select_nav("crop")
    w.crop_view._on_file_loaded([str(demo_pdf)])
    w.crop_view.spin_preview_page.setValue(4)
    w.crop_view._render_preview_page()
    snap("crop_light", "04-recortar-crop-claro.png")

    # Volta para Tema Escuro + Vermelho Ginsu
    w._apply_theme("dark", "#ef4444", persist=False)

    # 5. Extrair & Remover Páginas
    w._select_nav("extract_pages")
    w.pages_view._on_file_loaded([str(demo_pdf)])
    snap("pages", "05-extrair-remover.png")

    # 6. Juntar PDFs
    w._select_nav("merge_pdf")
    w.merge_view._add_pdfs([str(demo_pdf)])
    snap("merge", "06-juntar-pdfs.png")

    # 7. Converter & Extrair (PDF2IMG / PDF→Img / TXT-MD)
    w._select_nav("extract_img")
    w.convert_view._on_file_loaded([str(demo_pdf)])
    snap("convert", "07-converter-extrair.png")

    # 8. OCR / Comprimir / Achatar
    w._select_nav("ocr")
    w.optimize_view._on_file_loaded([str(demo_pdf)])
    snap("optimize", "08-ocr-comprimir-achatar.png")

    # 9. Scanner & Impressão
    w._select_nav("scanner")
    snap("scanner", "09-scanner-impressao.png")

    # 10. Configurações & Direitos Autorais
    w._select_nav("settings")
    snap("settings", "10-configuracoes.png")

    # 11. Visualizador Flutuante de PDF (com pesquisa destacada!)
    w._select_nav("split")
    w._open_pdf_viewer()
    app.processEvents()
    viewer = w._pdf_viewer
    assert viewer is not None
    viewer.resize(560, 820)
    viewer.edit_search.setText("Capítulo 2")
    viewer._find_next()
    app.processEvents()
    snap("viewer", "11-visualizador-flutuante.png", widget=viewer)
    viewer.close()

    w.close()
    return shots


def _img_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_cover_html(shots: dict[str, Path]) -> str:
    """Capa full-bleed (página 1) com design editorial profissional."""
    knife_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="54" height="54" viewBox="0 0 24 24" '
        'fill="none" stroke="#ef4444" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<g transform="translate(24,0) scale(-1,1)">'
        '<path d="M 3.8 2.8 L 15.0 14.0 L 11.4 17.8 C 5.0 13.8 2.4 8.0 3.8 2.8 Z"/>'
        '<path d="M 5.4 6.0 C 4.8 9.8 6.8 13.4 11.2 16.0" stroke-width="1.3"/>'
        '<path d="M 14.8 13.8 C 16.2 12.6 17.6 13.8 16.4 15.2"/>'
        '<path d="M 15.0 14.0 L 20.5 18.6 C 21.6 19.6 20.4 21.5 18.8 21.0 '
        'C 17.8 20.7 17.4 19.6 16.4 19.4 C 15.4 19.2 14.6 18.0 13.4 16.0"/>'
        '<circle cx="18.6" cy="19.3" r="0.65" fill="#ef4444" stroke="none"/>'
        "</g></svg>"
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; font-family: "Segoe UI", system-ui, sans-serif; }}
  .cover {{
    width: 210mm; height: 297mm;
    background: linear-gradient(155deg, #0b0f19 0%, #131a29 58%, #1e293b 100%);
    color: #f8fafc; padding: 26mm 22mm 22mm 22mm;
    display: flex; flex-direction: column; justify-content: space-between;
    position: relative; overflow: hidden;
  }}
  .cover-accent-bar {{
    position: absolute; top: 0; left: 0; right: 0; height: 6mm;
    background: linear-gradient(90deg, #ef4444 0%, #f97316 55%, #3b82f6 100%);
  }}
  .cover-badge {{
    display: inline-block; background: rgba(239, 68, 68, 0.16);
    border: 1px solid rgba(239, 68, 68, 0.45); color: #fca5a5;
    padding: 5px 14px; border-radius: 99px; font-size: 9.5pt;
    font-weight: 700; letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 14px;
  }}
  .cover-brand {{ display: flex; align-items: center; gap: 16px; margin-top: 8mm; }}
  .cover h1 {{ font-size: 38pt; line-height: 1.08; margin: 0; font-weight: 800; color: #ffffff; }}
  .cover-sub {{ font-size: 13.5pt; color: #cbd5e1; margin-top: 14px; max-width: 158mm; line-height: 1.45; }}
  .cover-preview {{
    margin: 10mm 0; border-radius: 10px; overflow: hidden;
    border: 1px solid rgba(148, 163, 184, 0.28); box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
  }}
  .cover-preview img {{ width: 100%; display: block; }}
  .cover-footer {{
    border-top: 1px solid rgba(148, 163, 184, 0.25); padding-top: 14px;
    display: flex; justify-content: space-between; align-items: flex-end;
    font-size: 9.6pt; color: #94a3b8;
  }}
  .cover-author {{ font-size: 12.5pt; font-weight: 700; color: #f8fafc; margin-bottom: 3px; }}
</style></head>
<body>
<section class="cover">
  <div class="cover-accent-bar"></div>
  <div>
    <div class="cover-badge">Manual Oficial do Usuário • Versão {APP_VERSION}</div>
    <div class="cover-brand">{knife_svg}<h1>{APP_NAME}</h1></div>
    <p class="cover-sub">
      Suíte desktop rápida, local e precisa para dividir, organizar, recortar, converter,
      aplicar OCR, comprimir, digitalizar e imprimir documentos PDF no Windows.
    </p>
  </div>
  <div class="cover-preview"><img src="{_img_data_uri(shots['split_intervals'])}" /></div>
  <div class="cover-footer">
    <div>
      <div class="cover-author">{APP_AUTHOR}</div>
      <div>{APP_COPYRIGHT}</div>
    </div>
    <div style="text-align:right;">
      <div>Python + PySide6 (Qt 6) • PyMuPDF • Tesseract OCR</div>
      <div>Processamento 100% local e seguro</div>
    </div>
  </div>
</section>
</body></html>"""


def build_manual_html(shots: dict[str, Path]) -> str:
    """Monta HTML/CSS editorial das páginas internas (renderizadas com margens A4 oficiais)."""
    def fig(key: str, num: int, caption: str, max_h: str = "135mm") -> str:
        uri = _img_data_uri(shots[key])
        return (
            f'<figure class="shot">'
            f'<img src="{uri}" style="max-height:{max_h}; width:auto; max-width:100%;" />'
            f'<figcaption><strong>Figura {num}</strong> — {caption}</figcaption>'
            f'</figure>'
        )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<title>Manual do Usuário — {APP_NAME}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #0f172a;
    line-height: 1.55;
    font-size: 10pt;
    margin: 0;
    padding: 0;
  }}

  /* CONTEÚDO INTERNO */
  h2 {{
    font-size: 15.5pt;
    color: #0f172a;
    border-bottom: 2px solid #ef4444;
    padding-bottom: 5px;
    margin: 6px 0 10px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 11.8pt;
    color: #1e293b;
    margin: 14px 0 6px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 8px 0; text-align: justify; }}
  ul, ol {{ margin: 4px 0 10px 0; padding-left: 20px; }}
  li {{ margin-bottom: 4px; }}
  code {{
    background: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    padding: 1px 5px;
    font-family: Consolas, monospace;
    font-size: 8.8pt;
    color: #b91c1c;
  }}

  .toc-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin: 12px 0 16px 0;
  }}
  .toc-card {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #ef4444;
    border-radius: 7px;
    padding: 9px 12px;
  }}
  .toc-card strong {{ display: block; color: #0f172a; font-size: 10pt; }}
  .toc-card span {{ font-size: 8.8pt; color: #475569; }}

  .callout {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #3b82f6;
    border-radius: 7px;
    padding: 10px 13px;
    margin: 10px 0 12px 0;
    break-inside: avoid;
  }}
  .callout.tip {{ border-left-color: #10b981; background: #f0fdf4; border-color: #bbf7d0; }}
  .callout strong {{ color: #0f172a; }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }}
  th {{
    background: #0f172a;
    color: #ffffff;
    text-align: left;
    padding: 7px 10px;
    font-weight: 600;
  }}
  td {{
    border: 1px solid #cbd5e1;
    padding: 6px 10px;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}

  figure.shot {{
    margin: 10px 0 14px 0;
    text-align: center;
    break-inside: avoid;
  }}
  figure.shot img {{
    border-radius: 8px;
    border: 1px solid #cbd5e1;
    box-shadow: 0 6px 16px rgba(15, 23, 42, 0.14);
  }}
  figure.shot figcaption {{
    margin-top: 5px;
    font-size: 8.6pt;
    color: #475569;
  }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<!-- ==================== 1. VISÃO GERAL & SUMÁRIO ==================== -->
<h2>1. Visão Geral do Ginsu PDF</h2>
<p>
  O <strong>{APP_NAME}</strong> foi projetado para oferecer desempenho nativo (motor C/C++ via PyMuPDF)
  aliado a uma interface limpa, personalizável e 100% local — seus documentos nunca são enviados para
  servidores externos, garantindo privacidade absoluta para materiais acadêmicos, administrativos e pessoais.
</p>

<div class="toc-grid">
  <div class="toc-card"><strong>2. Dividir PDF (6 Modos)</strong><span>Intervalos com miniaturas, capítulos, páginas em branco, palavras-chave, tamanho e quantidade.</span></div>
  <div class="toc-card"><strong>3. Visualizador Flutuante</strong><span>Janela proporcional, pesquisável (Ctrl+F) e disponível em todas as ferramentas.</span></div>
  <div class="toc-card"><strong>4. Recortar Páginas (Crop)</strong><span>Retângulo interativo com 8 alças, Auto-Crop, pares/ímpares e recorte definitivo.</span></div>
  <div class="toc-card"><strong>5. Extrair, Remover &amp; Juntar</strong><span>Extração flexível, remoção segura, união de PDFs e Imagens → PDF.</span></div>
  <div class="toc-card"><strong>6. Converter &amp; Extrair</strong><span>Extrair imagens (PDF2IMG), PDF → Imagens (DPI) e Exportar TXT / Markdown (PDF2MD).</span></div>
  <div class="toc-card"><strong>7. OCR, Otimização &amp; Hardware</strong><span>Tesseract multi-idioma, compressão, achatamento, Scanner WIA e impressão direta.</span></div>
</div>

<div class="callout tip">
  <strong>Segurança por padrão:</strong> o Ginsu PDF nunca sobrescreve o arquivo original. Todas as operações
  criam novos arquivos (com sufixos ou em subpastas organizadas) e exibem barra de progresso em segundo plano
  com opção de cancelamento e atalho direto para abrir a pasta de destino no Windows Explorer.
</div>

<!-- ==================== 2. DIVIDIR PDF ==================== -->
<h2 class="page-break">2. Dividir PDF (Ferramenta Principal)</h2>
<p>
  O módulo <strong>Dividir PDF</strong> reúne seis estratégias complementares de corte na mesma tela.
  Ao selecionar ou arrastar um arquivo PDF para a área superior, o aplicativo lê imediatamente o número
  de páginas, o tamanho do documento e a estrutura interna de marcadores (sumário).
</p>

<h3>2.1 Divisão por Intervalos com Miniaturas</h3>
<p>
  Adicione quantos intervalos desejar clicando em <strong>+ Adicionar intervalo</strong>. Cada cartão exibe
  em tempo real a <strong>miniatura da página inicial e da página final</strong>, a contagem de páginas e
  a prévia do nome do arquivo resultante. Você pode escolher entre:
</p>
<ul>
  <li><strong>Nome original + sufixo:</strong> mantém o nome do PDF original e acrescenta o sufixo desejado (ex.: <code>_cap01</code> → <code>apostila_cap01.pdf</code>).</li>
  <li><strong>Nome personalizado:</strong> define um nome livre para o arquivo de saída.</li>
</ul>
{fig("split_intervals", 1, "Tela Dividir PDF na aba Intervalos, exibindo miniaturas reais de início e fim para cada corte.")}

<h3>2.2 Divisão por Capítulos / Seções (Bookmarks)</h3>
<p>
  Se o PDF possuir marcadores internos (sumário), o Ginsu PDF lista automaticamente todos os capítulos
  filtráveis por nível hierárquico (<em>Nível 1</em>, <em>Nível 2</em> ou <em>Todos os níveis</em>).
  Marque apenas os pontos desejados e habilite a nomeação automática pelos títulos dos capítulos.
</p>
{fig("split_chapters", 2, "Divisão automática por capítulos detectados nos marcadores internos do documento.")}

<h3 class="page-break">2.3 Divisão por Páginas em Branco</h3>
<p>
  Ideal para lotes digitalizados que utilizam folhas em branco como separadores. O motor combina verificação
  de texto com análise de densidade de tinta, permitindo ajustar a <strong>tolerância de ruído</strong>
  (<code>0,00%</code> a <code>2,00%</code>), ignorar cabeçalhos/rodapés e optar por descartar ou manter as
  páginas em branco nos arquivos gerados.
</p>

<h3>2.4 Divisão Automática por Palavras-chave</h3>
<p>
  Localiza automaticamente inícios de capítulos procurando termos configuráveis como <code>Capítulo</code>,
  <code>Chapter</code>, <code>Parte</code> ou expressões regulares (<strong>Regex</strong>). A opção
  <strong>Buscar apenas no topo da página (28%)</strong> evita falsos positivos quando um capítulo é apenas
  citado no meio de um parágrafo. Antes de exportar, revise e desmarque eventuais ocorrências na lista.
</p>
{fig("split_keywords", 3, "Detecção automática por palavras-chave com pré-visualização e seleção de pontos de corte.")}

<h3>2.5 Divisão por Tamanho (MB) e por Quantidade de Páginas</h3>
<ul>
  <li><strong>Por Tamanho (MB):</strong> utiliza busca binária adaptativa para agrupar o máximo de páginas abaixo do limite definido (ex.: <code>5,0 MB</code> para envio por e-mail ou plataformas acadêmicas).</li>
  <li><strong>Por Quantidade:</strong> divide o documento <em>a cada N páginas</em> ou em <em>N partes iguais</em>.</li>
</ul>

<!-- ==================== 3. VISUALIZADOR FLUTUANTE ==================== -->
<h2 class="page-break">3. Visualizador Flutuante de PDF</h2>
<p>
  Disponível em <strong>todas as ferramentas</strong> pelo botão <strong>Visualizar PDF</strong> na barra
  superior, o visualizador abre uma janela flutuante independente para você conferir números de página,
  títulos de capítulos ou detalhes visuais sem sair da tela de trabalho.
</p>
<ul>
  <li><strong>Carregamento contextual:</strong> abre automaticamente o PDF ativo na ferramenta atual (também permite abrir ou arrastar qualquer outro arquivo).</li>
  <li><strong>Proporção exata travada:</strong> a janela ajusta-se automaticamente à proporção real de cada página (retrato ou paisagem); ao redimensionar a largura ou a altura, a outra dimensão acompanha proporcionalmente sem distorções.</li>
  <li><strong>Pesquisa integrada (<code>Ctrl+F</code>):</strong> localiza termos em todo o documento, salta entre resultados e destaca as ocorrências em amarelo diretamente sobre a página.</li>
  <li><strong>Navegação ágil:</strong> setas <code>←</code> / <code>→</code>, <code>PageUp</code> / <code>PageDown</code>, roda do mouse, campo numérico e menu suspenso de capítulos.</li>
</ul>
{fig("viewer", 4, "Visualizador flutuante de PDF com destaque de pesquisa em amarelo e seletor de capítulos.", max_h="142mm")}

<!-- ==================== 4. RECORTAR PÁGINAS (CROP) ==================== -->
<h2 class="page-break">4. Recortar Páginas (Crop)</h2>
<p>
  A ferramenta <strong>Recortar Páginas</strong> oferece controle visual e numérico simultâneos. Você pode
  <strong>mover</strong> o retângulo clicando em seu interior, <strong>redimensionar</strong> por qualquer uma
  das <strong>8 alças</strong> (4 cantos e 4 bordas) ou <strong>desenhar um novo retângulo</strong> na área
  escurecida externa.
</p>
<ul>
  <li><strong>Auto-Crop:</strong> detecta e remove automaticamente bordas brancas da página exibida.</li>
  <li><strong>Escopo flexível:</strong> aplique o recorte em <em>Todas as páginas</em>, <em>Apenas ímpares</em>, <em>Apenas pares</em> (essencial para livros escaneados com lombada alternada) ou <em>Intervalo específico</em>.</li>
  <li><strong>Recorte definitivo:</strong> além do recorte visual (<code>CropBox</code>), a opção de recorte definitivo apaga fisicamente o conteúdo fora da área para máxima privacidade.</li>
</ul>
{fig("crop_light", 5, "Tela Recortar Páginas exibida no Tema Claro com cor de destaque Esmeralda e retângulo de 8 alças.")}

<!-- ==================== 5. EXTRAIR, REMOVER E JUNTAR ==================== -->
<h2 class="page-break">5. Extrair, Remover Páginas, Juntar PDFs e Imagens → PDF</h2>

<h3>5.1 Extrair &amp; Remover Páginas</h3>
<p>
  Na aba <strong>Extrair Páginas</strong>, exporte todas as páginas individualmente, apenas ímpares, apenas
  pares ou uma seleção específica (ex.: <code>1, 3, 5-8, 12</code>), em arquivo único ou um PDF por página.
  Na aba <strong>Remover Páginas</strong>, exclua páginas indesejadas gerando um novo PDF limpo.
</p>
{fig("pages", 6, "Ferramenta Extrair & Remover Páginas com seleção por intervalo, pares e ímpares.")}

<h3>5.2 Juntar PDFs &amp; Imagens → PDF</h3>
<p>
  Reúna múltiplos PDFs reordenando-os livremente por arraste ou pelos botões <em>Subir/Descer</em> (preservando
  automaticamente o sumário de cada arquivo). Na aba <strong>Imagens → PDF</strong>, combine imagens
  <code>PNG</code>, <code>JPEG</code>, <code>WebP</code>, <code>TIFF</code> e <code>BMP</code> com ajuste
  de tamanho de página (Original, A4 Retrato/Paisagem, Carta) e margens em milímetros.
</p>
{fig("merge", 7, "Tela de união de múltiplos arquivos PDF com reordenação interativa.")}

<!-- ==================== 6. CONVERTER & EXTRAIR ==================== -->
<h2 class="page-break">6. Converter &amp; Extrair Conteúdo</h2>
<p>
  Inspirado nas ferramentas dedicadas <em>PDF2IMG</em> e <em>PDF2MD</em>, este módulo reúne três conversões essenciais:
</p>
<table>
  <thead>
    <tr><th>Aba</th><th>Função</th><th>Opções Principais</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Extrair Imagens (PDF2IMG)</strong></td><td>Extrai fotos e figuras embutidas originais</td><td>Formato original, PNG, JPEG ou WebP; filtro de tamanho mínimo (px) e deduplicação automática.</td></tr>
    <tr><td><strong>PDF → Imagens</strong></td><td>Renderiza cada página completa como imagem</td><td>Formatos PNG, JPEG, WebP, TIFF (LZW) e BMP em 150, 200, 300 ou 600 DPI.</td></tr>
    <tr><td><strong>Exportar TXT / MD (PDF2MD)</strong></td><td>Converte o texto para Markdown ou TXT</td><td>Markdown estruturado com imagens vinculadas, texto puro ou ambos, com separadores de página.</td></tr>
  </tbody>
</table>
{fig("convert", 8, "Módulo Converter & Extrair com as abas Extrair Imagens, PDF → Imagens e Exportar TXT / MD.")}

<!-- ==================== 7. OCR, COMPRIMIR, ACHATAR & HARDWARE ==================== -->
<h2 class="page-break">7. OCR, Comprimir, Achatar, Scanner e Impressão</h2>

<h3>7.1 OCR (Tesseract), Comprimir e Achatar PDF</h3>
<ul>
  <li><strong>OCR (Tesseract):</strong> detecta automaticamente o Tesseract instalado no Windows, permite combinar múltiplos idiomas (ex.: <code>por+eng</code> ou qualquer idioma adicional instalado), pula páginas que já possuem texto pesquisável e salva o arquivo com o sufixo configurável (padrão <code>_ocr</code>).</li>
  <li><strong>Comprimir PDF:</strong> otimiza imagens e streams nos perfis <em>Web</em>, <em>E-book</em> ou <em>Impressão</em>, preservando texto vetorial e exibindo o percentual real de redução.</li>
  <li><strong>Achatar PDF (Flatten):</strong> achata formulários, assinaturas e anotações (mantendo texto selecionável) ou rasteriza todas as páginas em imagem para proteção máxima contra edição.</li>
</ul>
{fig("optimize", 9, "Tela de OCR (Tesseract), Compressão e Achatamento de PDF.")}

<h3 class="page-break">7.2 Scanner WIA → PDF e Impressão Direta</h3>
<p>
  Digitalize páginas avulsas ou lotes pelo alimentador automático (<strong>ADF</strong> / frente e verso)
  usando a interface nativa <strong>Windows WIA</strong>. O botão <strong>Configurar scanner...</strong> abre
  as propriedades avançadas do driver do equipamento. Ao finalizar, clique em <strong>Salvar PDF Digitalizado</strong>
  ou diretamente em <strong>Salvar e Enviar para OCR</strong> para tornar o documento pesquisável em seguida.
</p>
<p>
  Na aba <strong>Imprimir PDF</strong>, selecione qualquer impressora instalada no Windows e controle cópias,
  intervalo de páginas, frente e verso e ajuste automático à área imprimível.
</p>
{fig("scanner", 10, "Tela Scanner & Impressão com detecção WIA, propriedades do scanner e envio direto para OCR.")}

<!-- ==================== 8. PERSONALIZAÇÃO & CONFIGURAÇÕES ==================== -->
<h2 class="page-break">8. Personalização Visual e Configurações</h2>
<p>
  No canto superior direito da barra do aplicativo, o controle de aparência permite alternar instantaneamente
  entre <strong>Tema Escuro</strong> e <strong>Tema Claro</strong> (ícone Sol/Lua) e escolher a
  <strong>cor de destaque dos botões</strong> (ícone Paleta) entre 8 presets harmônicos ou qualquer cor
  personalizada, com ajuste automático de contraste para legibilidade.
</p>
<p>
  Na tela <strong>Configurações</strong>, você personaliza a lista padrão de palavras-chave para divisão
  automática, o sufixo padrão do OCR, a pasta padrão de exportação e a política de proteção contra sobrescrita.
</p>
{fig("settings", 11, "Tela de Configurações globais e informações de autoria e direitos autorais.")}

<div class="callout">
  <strong>Direitos Autorais e Créditos:</strong><br />
  {APP_NAME} — Versão {APP_VERSION}<br />
  Autor: <strong>{APP_AUTHOR}</strong><br />
  {APP_COPYRIGHT}
</div>

</body>
</html>
"""


def _print_html_part(app: QApplication, html_str: str, out_pdf: Path, margins_mm: tuple[float, float, float, float]) -> None:
    tmp_html = out_pdf.with_suffix(".html")
    tmp_html.write_text(html_str, encoding="utf-8")

    view = QWebEngineView()
    loop = QEventLoop()
    pdf_done = QEventLoop()
    view.loadFinished.connect(lambda _ok: loop.quit())
    view.page().pdfPrintingFinished.connect(lambda _p, _ok: pdf_done.quit())
    view.load(QUrl.fromLocalFile(str(tmp_html.resolve())))
    loop.exec()
    QTimer.singleShot(350, loop.quit)
    loop.exec()

    l, t, r, b = margins_mm
    layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(l, t, r, b),
        QPageLayout.Unit.Millimeter,
    )
    view.page().printToPdf(str(out_pdf), layout)
    pdf_done.exec()
    view.close()
    try:
        tmp_html.unlink()
    except OSError:
        pass


def render_html_to_pdf(app: QApplication, cover_html: str, body_html: str, pdf_path: Path) -> None:
    """Renderiza capa full-bleed e miolo com margens A4 oficiais, unindo e paginando via PyMuPDF."""
    cover_pdf = DOCS_DIR / "_cover_raw.pdf"
    body_pdf = DOCS_DIR / "_body_raw.pdf"

    _print_html_part(app, cover_html, cover_pdf, (0, 0, 0, 0))
    _print_html_part(app, body_html, body_pdf, (16, 20, 16, 20))

    final_doc = pymupdf.open()
    try:
        with pymupdf.open(str(cover_pdf)) as cdoc:
            final_doc.insert_pdf(cdoc, from_page=0, to_page=0)
        with pymupdf.open(str(body_pdf)) as bdoc:
            final_doc.insert_pdf(bdoc)

        total = len(final_doc)
        for idx in range(1, total):
            page = final_doc[idx]
            w, h = page.rect.width, page.rect.height
            # Cabeçalho limpo dentro da margem superior (20mm ≈ 56.7pt)
            page.draw_line((45, 38), (w - 45, 38), color=(0.82, 0.85, 0.90), width=0.6)
            page.insert_text((45, 31), f"{APP_NAME} — Manual Oficial do Usuário", fontsize=8.5, color=(0.40, 0.45, 0.55))
            page.insert_text((w - 102, 31), f"Versão {APP_VERSION}", fontsize=8.5, color=(0.40, 0.45, 0.55))

            # Rodapé limpo dentro da margem inferior (20mm ≈ 56.7pt)
            page.draw_line((45, h - 38), (w - 45, h - 38), color=(0.82, 0.85, 0.90), width=0.6)
            page.insert_text((45, h - 24), APP_COPYRIGHT, fontsize=8.2, color=(0.40, 0.45, 0.55))
            page.insert_text((w - 108, h - 24), f"Página {idx + 1} de {total}", fontsize=8.2, color=(0.40, 0.45, 0.55))

        final_doc.save(str(pdf_path), garbage=3, deflate=True)
    finally:
        final_doc.close()

    for f in (cover_pdf, body_pdf):
        if f.exists():
            try:
                f.unlink()
            except OSError:
                pass


def write_markdown_manual() -> None:
    """Gera também a versão em Markdown em docs/MANUAL.md referenciando as screenshots."""
    md = f"""# {APP_NAME} — Manual Oficial do Usuário (v{APP_VERSION})

**Autor:** {APP_AUTHOR}  
{APP_COPYRIGHT}

> A versão diagramada e pronta para impressão está disponível em [`Manual-Ginsu-PDF.pdf`](Manual-Ginsu-PDF.pdf).

---

## 1. Visão Geral

O **Ginsu PDF** é uma suíte desktop rápida, local e segura (Python + PySide6 / Qt 6 + PyMuPDF + Tesseract OCR) projetada para dividir, organizar, recortar, converter, otimizar, digitalizar e imprimir documentos PDF no Windows.

---

## 2. Dividir PDF (6 Modos)

![Dividir PDF — Intervalos](screenshots/01-dividir-intervalos.png)

1. **Intervalos com Miniaturas:** adicione múltiplos intervalos com visualização em tempo real da página inicial e final, escolhendo entre `Nome original + sufixo` (ex.: `_cap01`) ou `Nome personalizado`.
2. **Capítulos / Seções (Bookmarks):** lê os marcadores internos do PDF por nível hierárquico e nomeia os arquivos automaticamente pelos títulos dos capítulos.
   ![Dividir por Capítulos](screenshots/02-dividir-capitulos.png)
3. **Páginas em Branco:** detecta folhas em branco separadoras com sensibilidade configurável e opção de ignorar cabeçalhos/rodapés.
4. **Palavras-chave (Automático):** detecta termos configuráveis (ex.: `Capítulo`, `Chapter`, ou Regex), com busca restrita ao topo da página (28%) e pré-visualização antes de exportar.
   ![Dividir por Palavras-chave](screenshots/03-dividir-palavras-chave.png)
5. **Por Tamanho (MB):** divide respeitando o limite máximo em MB por arquivo.
6. **Por Quantidade de Páginas:** divide a cada N páginas ou em N partes iguais.

---

## 3. Visualizador Flutuante de PDF

Acessível em **todas as ferramentas** pelo botão **Visualizar PDF** na barra superior. Abre o PDF ativo em uma janela flutuante com **trava nativa de proporção exata**, busca de texto (`Ctrl+F`) com destaque em amarelo e navegação por páginas/capítulos.

![Visualizador Flutuante](screenshots/11-visualizador-flutuante.png)

---

## 4. Recortar Páginas (Crop)

Retângulo interativo móvel e redimensionável pelas 8 alças, sincronizado com os campos numéricos, **Auto-Crop**, escopo por páginas (todas, ímpares, pares ou intervalo) e opção de recorte definitivo.

![Recortar Páginas](screenshots/04-recortar-crop-claro.png)

---

## 5. Extrair, Remover, Juntar PDFs e Imagens → PDF

- **Extrair & Remover Páginas:** extração individual, específica, pares ou ímpares; remoção segura preservando o original.
  ![Extrair e Remover Páginas](screenshots/05-extrair-remover.png)
- **Juntar PDFs & Imagens → PDF:** união reordenável de PDFs (preservando marcadores) e conversão de `PNG`, `JPEG`, `WebP`, `TIFF` e `BMP` em PDF.
  ![Juntar PDFs](screenshots/06-juntar-pdfs.png)

---

## 6. Converter & Extrair Conteúdo

- **Extrair Imagens (PDF2IMG):** figuras embutidas originais com filtro de tamanho mínimo e deduplicação.
- **PDF → Imagens:** renderização em `PNG`, `JPEG`, `WebP`, `TIFF` e `BMP` (150–600 DPI).
- **Exportar TXT / MD (PDF2MD):** Markdown estruturado e/ou texto puro.

![Converter e Extrair](screenshots/07-converter-extrair.png)

---

## 7. OCR, Comprimir, Achatar, Scanner e Impressão

- **OCR (Tesseract):** multi-idioma com sufixo configurável (`_ocr`) e opção de pular páginas que já contêm texto.
- **Comprimir PDF:** perfis Web, E-book e Impressão com comparativo Antes → Depois.
- **Achatar PDF:** formulários/anotações (preservando texto) ou rasterização completa.
  ![OCR, Comprimir e Achatar](screenshots/08-ocr-comprimir-achatar.png)
- **Scanner WIA → PDF & Impressão:** detecção de scanners Windows WIA, acesso às propriedades do scanner, envio direto para OCR e impressão nativa.
  ![Scanner e Impressão](screenshots/09-scanner-impressao.png)

---

## 8. Personalização e Configurações

Tema **Claro / Escuro**, seletor de cor dos botões (8 presets + cor personalizada), palavras-chave padrão, sufixo OCR e proteção contra sobrescrita.

![Configurações](screenshots/10-configuracoes.png)
"""
    MD_OUT.write_text(md, encoding="utf-8")


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    with tempfile.TemporaryDirectory() as tmp:
        demo_pdf = build_demo_pdf(Path(tmp) / "Metodologia_Cientifica.pdf")
        shots = capture_all_screenshots(app, demo_pdf)

    cover_html = build_cover_html(shots)
    body_html = build_manual_html(shots)
    render_html_to_pdf(app, cover_html, body_html, PDF_OUT)
    write_markdown_manual()
    print(f"MANUAL_GENERATED_OK: {PDF_OUT} ({PDF_OUT.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
