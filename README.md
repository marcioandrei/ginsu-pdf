# Ginsu PDF

> Suíte desktop rápida, local e precisa para dividir, organizar, recortar, converter, aplicar OCR, comprimir, achatar, digitalizar e imprimir documentos PDF no Windows.

**Autor:** Prof. Dr Márcio A. Guimarães  
**Licença / Direitos Autorais:** © 2026 Prof. Dr Márcio A. Guimarães. Todos os direitos reservados.

![Ginsu PDF — Dividir por Intervalos](docs/screenshots/01-dividir-intervalos.png)

---

## Principais Funcionalidades

### Dividir PDF (6 modos)
- **Intervalos com miniaturas:** adicione quantos intervalos quiser com prévia em tempo real da página inicial e final, escolhendo entre `Nome original + sufixo` (ex.: `_cap01`) ou `Nome personalizado`.
- **Capítulos / Seções:** leitura automática de marcadores internos (*bookmarks*) com seleção por nível hierárquico.
- **Páginas em branco:** detecção híbrida (texto + densidade de tinta) com sensibilidade ajustável e opção de descartar separadores.
- **Palavras-chave (automático):** busca termos configuráveis (`Capítulo`, `Chapter`, Regex) com opção de restringir ao topo da página e revisão antes de exportar.
- **Por tamanho (MB):** busca binária adaptativa para respeitar um limite máximo em MB por arquivo.
- **Por quantidade de páginas:** a cada *N* páginas ou em *N* partes iguais.

### Organizar & Editar
- **Extrair páginas:** todas individualmente, específicas (`1, 3, 5-8`), ímpares ou pares.
- **Remover páginas:** exclui páginas selecionadas preservando o arquivo original.
- **Recortar páginas (Crop):** retângulo interativo móvel e redimensionável pelas 8 alças, margens numéricas sincronizadas, **Auto-Crop**, escopo (todas, ímpares, pares ou intervalo) e modo visual ou definitivo.
- **Juntar PDFs:** união reordenável preservando marcadores.
- **Imagens → PDF:** reúne `PNG`, `JPEG`, `WebP`, `TIFF` e `BMP` com ajuste de página e margens.

### Converter & Extrair
- **Extrair imagens embutidas (PDF2IMG):** figuras originais com filtro de tamanho mínimo e deduplicação automática.
- **PDF → Imagens:** renderização em `PNG`, `JPEG`, `WebP`, `TIFF` e `BMP` (150–600 DPI).
- **Exportar TXT / Markdown (PDF2MD):** Markdown estruturado com imagens vinculadas e/ou texto puro.

### Otimizar & Hardware
- **OCR (Tesseract multi-idioma):** gera PDF pesquisável com sufixo configurável (`_ocr`) e opção de pular páginas que já possuem texto.
- **Comprimir PDF:** perfis *Web*, *E-book* e *Impressão* com comparativo Antes → Depois.
- **Achatar PDF:** formulários/anotações (mantendo texto) ou rasterização completa.
- **Scanner WIA → PDF:** detecção nativa no Windows, acesso às propriedades do scanner, suporte a ADF/frente e verso e envio direto para OCR.
- **Imprimir PDF:** impressão nativa com escolha de impressora, cópias, intervalo, frente/verso e ajuste à página.

### Visualizador Flutuante & Personalização
- **Visualizador de PDF flutuante** acessível em todas as ferramentas, com trava nativa de proporção exata (`WM_SIZING`), pesquisa (`Ctrl+F`) com destaque amarelo e navegação por capítulos.
- **Tema Claro / Escuro** + seletor de **cor de destaque dos botões** (8 presets + cor personalizada).

---

## Manual Oficial do Usuário

- **Manual diagramado em PDF (com capturas reais):** [`docs/Manual-Ginsu-PDF.pdf`](docs/Manual-Ginsu-PDF.pdf)
- **Manual em Markdown:** [`docs/MANUAL.md`](docs/MANUAL.md)

---

## Como Executar (Windows)

### Requisitos
- Python 3.12+ (recomendado 3.13)
- (Opcional, para OCR) [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) instalado no Windows

### Instalação e execução

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Ou simplesmente execute `executar_ginsu_pdf.bat`.

---

## Direitos Autorais

© 2026 **Prof. Dr Márcio A. Guimarães**. Todos os direitos reservados.
