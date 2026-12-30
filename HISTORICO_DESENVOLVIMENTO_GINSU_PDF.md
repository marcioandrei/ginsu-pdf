# Histórico Completo de Elaboração — Ginsu PDF (v0.1.0)

**Projeto:** Ginsu PDF — Suíte Desktop para Manipulação Profissional de PDFs  
**Autor e Direitos Autorais:** Prof. Dr Márcio A. Guimarães  
**Repositório GitHub:** https://github.com/marcioandrei/ginsu-pdf  
**Tag / Release:** `v0.1.0`  
**Stack Consolidada:** Python 3.13 • PySide6 (Qt 6) • PyMuPDF (`pymupdf` / `pymupdf4llm`) • NumPy • Pillow • `pywin32` (Windows WIA) • Tesseract OCR • PyInstaller

---

## Sumário das Etapas

| Etapa | Fase | Síntese |
| :---: | :--- | :--- |
| **1** | Análise de Viabilidade e Arquitetura | Leitura de `plano_ginsu_pdf.md`, avaliação técnica e proposição de melhorias e stack. |
| **2** | Protótipo Completo da Interface | Definição de Python + PySide6, inspeção do `YouCourse` como referência visual e construção de todas as 15 telas + temas/cores. |
| **3** | Refinamento dos Intervalos | Troca de "range" por "intervalo", modo `Nome original + sufixo` e correção da digitação em `QSpinBox`. |
| **4** | Motor da Ferramenta Dividir PDF | Implementação dos 6 modos de corte em PyMuPDF + NumPy com worker assíncrono, progresso e cancelamento. |
| **5** | Bloco A — Organizar & Editar | Motores e integração de Extrair Páginas, Remover Páginas, Crop + Auto-Crop, Juntar PDFs e Imagens → PDF. |
| **6** | Melhoria Interativa do Crop | Retângulo móvel e redimensionável pelas 8 alças, cursores contextuais e margens até 90%. |
| **7** | Bloco B — Converter & Extrair | Extrair Imagens (PDF2IMG), PDF → Imagens (DPI) e Exportar TXT / Markdown (PDF2MD). |
| **8** | Bloco C — Otimizar & Hardware | Tesseract OCR (161 idiomas detectados), Compressão, Achatamento, Scanner WIA e Impressão nativa. |
| **9** | Identidade, Explorer, Scanner e Visualizador Flutuante | Ícone da faca diagonal, correção do abrir pasta, propriedades WIA do scanner e Visualizador Flutuante proporcional/pesquisável. |
| **10** | Shape da Faca Chef e Fluxo Scanner → OCR | Redesenho fiel do ícone a partir da imagem de referência e integração direta de envio do PDF digitalizado para o OCR. |
| **11** | Correção Nativa do Redimensionamento Proporcional | Interceptação da mensagem Win32 `WM_SIZING` (`nativeEvent`) eliminando tremulação no visualizador. |
| **12** | Manual Editorial em PDF e Publicação no GitHub | Captura automatizada de 11 screenshots reais, compilação de `Manual-Ginsu-PDF.pdf` (13 págs.), `README.md`, `LICENSE` e `git push`. |
| **13** | Executável Windows (`.exe`) e Release `v0.1.0` | Geração do ícone `.ico`, empacotamento `Ginsu PDF 0.1.0.exe` via PyInstaller, validação e publicação das notas/tag `v0.1.0`. |

---

## Registro Detalhado por Etapa

### Etapa 1 — Leitura do Plano Inicial, Viabilidade e Proposta de Melhorias

#### Solicitação / Prompt do Usuário
> *"Na pasta do projeto há o documento 'plano_ginsu_pdf.md'. Faça a leitura e avalie a viabilidade e sugira melhorias e modificações."*

**Resumo do conteúdo de `plano_ginsu_pdf.md`:**
- Criar o software **Ginsu PDF** com 14 funções principais: dividir PDF (ferramenta prioritária com 6 modos: ranges com miniaturas da página inicial e final, capítulo/seção, páginas em branco, palavras-chave configuráveis como "capítulo"/"chapter", tamanho do PDF e quantidade de páginas), extrair imagens embutidas (estilo PDF2IMG), extrair páginas (todas, específicas, ímpares, pares), recortar páginas (crop visual + numérico), exportar TXT e MD (estilo PDF2MD), juntar PDFs, juntar imagens em PDF, remover páginas, converter PDF para imagens, scanner → PDF, imprimir PDF, OCR com Tesseract multi-idioma e sufixo configurável (`_ocr`), comprimir PDF e achatar PDF.
- Requisitos adicionais: linguagem rápida e eficiente, tema claro e escuro, seletor de cores dos botões (como no *YouCourse*), direitos autorais e barra superior com `"Prof. Dr Márcio A. Guimarães"`, começar pela interface, manual detalhado com imagens reais e envio final para o GitHub.

#### Solução e Recomendações Apontadas
- **Avaliação de viabilidade:** classificada como **altamente viável**, mapeando 4 pontos técnicos críticos (Scanner via Windows **WIA** em vez de TWAIN; OCR via Tesseract local; separação clara de compressão preservando texto vs. dois modos de achatamento; divisão por tamanho em MB via ajuste iterativo/busca binária).
- **Recomendação de stack:** comparação entre **Python + PySide6 (Qt 6) + PyMuPDF (C/C++)** (recomendada pela velocidade nativa do motor C/C++, ecossistema completo para PDF2MD/OCR/WIA e agilidade) e Tauri (Rust + Web).
- **Melhorias propostas por módulo:**
  - *Dividir:* validação de intervalos, nomeação por faixa, nível hierárquico de bookmarks, tolerância de tinta e ignorar cabeçalho/rodapé em páginas em branco, busca restrita ao topo da página + Regex + pré-visualização (*dry-run*) em palavras-chave, e opção *"em N partes iguais"*.
  - *Crop:* aplicação em pares/ímpares (livros digitalizados), Auto-Crop e modo visual vs. definitivo.
  - *Arquitetura/UX:* layout de 3 áreas, workers assíncronos para nunca travar a UI, cálculo de contraste WCAG para o texto dos botões e política de **nunca sobrescrever o arquivo original**.

---

### Etapa 2 — Escolha da Stack, Referência Visual do YouCourse e Construção da Interface

#### Solicitação / Prompt do Usuário
> *"1. Python + PySide6 (Qt 6)*  
> *2. sim, interface primeiro*  
> *3. YouCourse, Z:\GD\VibeCoding\Antigravity\YouCourse"*

#### Diagnóstico e Inspeção da Referência Visual
- Foram inspecionados os arquivos `ThemeControl.tsx`, `theme.ts`, `index.css` e as capturas `04-admin-config.png` e `07-tema-claro.png` do projeto **YouCourse**.
- Extraída a paleta exata de tokens (Dark: `#0b0f19` / `#131a29` / `#1b2438`; Light: `#f1f5f9` / `#ffffff` / `#e2e8f0`) e os **8 presets de cor** (Azul `#3b82f6`, Índigo `#6366f1`, Roxo `#8b5cf6`, Esmeralda `#10b981`, Rosa `#ec4899`, Laranja `#f97316`, Vermelho `#ef4444`, Ciano `#06b6d4`) + seletor de cor personalizada.

#### Solução Implementada
- **Ambiente virtual:** criado `.venv` com Python 3.13 via `uv` e instalados `PySide6` e `pymupdf` (incluindo `pymupdf4llm`).
- **Sistema de temas e persistência (`ginsu_pdf/theme.py` e `ginsu_pdf/ui/theme_popover.py`):**
  - Controle discreto na barra superior (botão Sol/Lua + botão Paleta que abre popover flutuante com toggle Escuro/Claro, 8 bolinhas preset e `QColorDialog` para cor personalizada).
  - Cálculo automático de contraste WCAG (`contrast_text`) para manter o texto dos botões sempre legível.
  - Persistência das preferências em `%USERPROFILE%\.ginsu_pdf\settings.json`.
- **Ícones vetoriais SVG (`ginsu_pdf/icons.py`):** biblioteca própria estilo Lucide renderizada via `QSvgRenderer` com colorização dinâmica pelo tema.
- **Identidade e autoria (`ginsu_pdf/app_info.py`):** `Ginsu PDF — Prof. Dr Márcio A. Guimarães` na barra de título, barra superior, rodapé e cartão *Sobre*.
- **Estrutura completa de navegação e telas (`ginsu_pdf/ui/main_window.py`, `widgets.py` e `views/`):**
  - Sidebar categorizada (*Organizar & Editar*, *Converter & Extrair*, *Otimizar & OCR*, *Entrada & Saída* e *Configurações*).
  - `split_view.py` (6 abas + miniaturas reais via PyMuPDF ao abrir um PDF), `crop_view.py` (canvas visual + margens numéricas), `pages_view.py`, `merge_view.py`, `convert_view.py`, `optimize_view.py`, `io_view.py`, `settings_view.py` e atalho `executar_ginsu_pdf.bat`.
- **Validação:** teste automatizado percorrendo todas as 15 navegações + capturas de inspeção visual (ajuste de largura das 6 abas do módulo Dividir para caberem sem rolagem horizontal).

---

### Etapa 3 — Ajustes de Terminologia, Nomeação com Sufixo e Correção da Digitação nos Intervalos

#### Solicitação / Prompt do Usuário
> *"Ficou muito bonito e organizado.*  
> *1. substitua ranges por intervalos e range por intervalo;*  
> *2. A aba 'Ranges' além da opção do nome de arquivo, coloque uma opção para manter o nome do arquivo + sufixo (por exmplo nomeoriginal + _cap01).*  
> *3. Na aba range, consigo digitar a página inicial e final no primeiro intervalo, no segundo e etrceiro, há um problema, pois não é possível editar o valor. Também parece que o app não está reconhecendo alguns caracteres do teclado, por exemplo, gigito 1, mas aparece 8 na tela."*  
> *(Anexada captura de tela da aba Ranges.)*

#### Diagnóstico do Bug de Digitação
- O `QSpinBox` do Qt possui `keyboardTracking = True` por padrão, disparando `valueChanged` a cada tecla digitada.
- Quando o usuário tentava digitar `15` no campo *Página final* (com *Página inicial* = `8`), ao pressionar o primeiro dígito `1`, o handler `_on_range_changed` detectava `1 < 8` e forçava imediatamente `spin_end.setValue(8)`, substituindo o `1` por `8` durante a digitação.

#### Solução Implementada (`ginsu_pdf/ui/views/split_view.py`)
1. **Terminologia em português:** aba `Intervalos`, botão `+ Adicionar intervalo`, cartões `Intervalo #1, #2, ...` e tooltip `Remover este intervalo`.
2. **Seletor de modo de nomeação por intervalo:** `QComboBox` com `Nome original + sufixo` (ex.: `_cap01` → `documento_cap01.pdf`) e `Nome personalizado`, acompanhado de prévia em tempo real do nome final no cabeçalho do cartão.
3. **Correção definitiva da digitação:**
   - Ativado `setKeyboardTracking(False)` em `spin_start` e `spin_end`.
   - Normalização de limites movida exclusivamente para `editingFinished` (após `Enter` ou saída do campo).
   - Adicionado `QTimer` de *debounce* (260 ms) apenas para atualizar as miniaturas sem nunca interferir no texto digitado.
- **Validação:** teste automatizado com `QTest.keyClicks` digitando `1` e `5` no 2º e 3º intervalos, validando a permanência exata de `'1'` e `'15'`, além da prévia de nomeação.

---

### Etapa 4 — Motor Completo da Ferramenta Dividir PDF (6 Modos)

#### Solicitação / Prompt do Usuário
> *"funcionou, vamos para a próxima etapa"*

#### Solução Implementada
- **Motor de divisão (`ginsu_pdf/core/splitter.py`)** usando `pymupdf` e `numpy`:
  1. **Intervalos (`export_parts`):** exporta cada `SplitPart` com `garbage=3, deflate=True`, sanitização de nomes para Windows e `resolve_output_path` garantindo política *nunca sobrescrever*.
  2. **Capítulos / Seções (`get_bookmarks` + `build_bookmark_parts`):** filtra TOC por nível hierárquico, preserva páginas iniciais pré-capítulo e nomeia pelos títulos sanitizados.
  3. **Páginas em branco (`detect_blank_pages` + `build_blank_split_parts`):** detecção híbrida (descarta páginas com texto real na área útil + analisa densidade de pixels escuros `< 235` em tons de cinza a ~36 DPI ignorando 7% das margens superior/inferior; slider calibrado de `0,00%` a `2,00%`).
  4. **Palavras-chave (`detect_keyword_pages` + `build_keyword_split_parts`):** busca por termos ou Regex, opção de restringir aos primeiros 28% do topo da página (`clip`), retornando `KeywordHit` para revisão em lista com checkboxes antes de exportar.
  5. **Por Tamanho (`split_by_size`):** algoritmo de **busca binária adaptativa** sobre `tobytes(garbage=3, deflate=True)` para encaixar o máximo de páginas abaixo do limite em MB, com aviso automático se uma página isolada ultrapassar o teto.
  6. **Por Quantidade (`build_page_count_parts`):** suporta *a cada N páginas* e *em N partes iguais*.
- **Worker assíncrono (`ginsu_pdf/ui/workers.py`):** classe reutilizável `FunctionWorker(QThread)` com sinais `progress`, `succeeded`, `failed`, `cancelled` e cancelamento cooperativo.
- **Integração em `split_view.py`:** barra de progresso, botão **Cancelar** e diálogo de conclusão com atalho **"Abrir pasta de destino"**.
- **Validação:** teste completo com PDF sintético de 12 páginas (capa, 3 capítulos com bookmarks, 2 páginas em branco e menção de falso positivo no meio da página 7). Também migrado `import fitz` para `import pymupdf` para eliminar `FutureWarning` do PyMuPDF 2.3.

---

### Etapa 5 — Bloco A: Organizar & Editar

#### Solicitação / Prompt do Usuário
> *"Ficou bom. Vamos para a próxima etapa"*

#### Solução Implementada
- Instalado `pillow` (`requirements.txt` atualizado) para suporte completo a `PNG`, `JPEG`, `WebP`, `TIFF` e `BMP`.
- Criados `ProgressBarRow` e `show_output_success_dialog` reutilizáveis em `ginsu_pdf/ui/widgets.py`.
- **Motor (`ginsu_pdf/core/organizer.py`):**
  1. **Extrair Páginas (`extract_pages`):** todas individualmente, específicas (`parse_page_spec`), ímpares ou pares, em PDF único ou arquivos separados.
  2. **Remover Páginas (`remove_pages`):** gera novo PDF excluindo as páginas escolhidas.
  3. **Recortar Páginas (`detect_autocrop_margins` + `crop_pdf`):** Auto-Crop real por análise de pixels não-brancos, escopo (todas, ímpares, pares, intervalo), recorte visual (`set_cropbox`) e recorte definitivo (`add_redact_annot` + `apply_redactions` removendo fisicamente conteúdo externo).
  4. **Juntar PDFs (`merge_pdfs`):** une arquivos na ordem da lista ajustando e preservando marcadores (TOC).
  5. **Imagens → PDF (`images_to_pdf`):** corrige rotação EXIF (`ImageOps.exif_transpose`), trata transparência RGBA sobre fundo branco e ajusta para Original, A4 Retrato/Paisagem ou Carta com margens em mm.
- **Integração:** conectadas `pages_view.py`, `crop_view.py` (incluindo navegador de página no preview) e `merge_view.py`.
- **Validação:** teste automatizado cobrindo todas as 5 ferramentas (`BLOCK_A_ALL_TESTS_PASSED`).

---

### Etapa 6 — Melhoria Interativa do Retângulo de Recorte (Crop)

#### Solicitação / Prompt do Usuário
> *"A ferramenta de crop não está boa. Uma vez desenhado o retángulo vermelho, não é possivel redimensionar ou mover. Seria bom se isso fosse possível."*

#### Solução Implementada (`ginsu_pdf/ui/views/crop_view.py`)
- Reescrito `CropPreviewCanvas` com `setMouseTracking(True)` e detecção de zonas (`_hit_test`):
  - **Mover:** clicar e arrastar no interior do retângulo desloca a seleção dentro dos limites da página (`SizeAllCursor`).
  - **Redimensionar pelas 8 alças:** 4 cantos (`tl`, `tr`, `bl`, `br`) + 4 centros das bordas (`t`, `b`, `l`, `r`) com mudança dinâmica de cursor (`SizeFDiagCursor`, `SizeBDiagCursor`, `SizeVerCursor`, `SizeHorCursor`).
  - **Redesenhar:** clicar e arrastar na área escurecida externa cria um novo retângulo (`CrossCursor`).
  - **Limites ampliados:** margens liberadas de 45% para até **90%** (garantindo mínimo de 5% de área útil), permitindo recortar figuras ou tabelas pequenas em qualquer canto.
- **Validação:** teste automatizado de eventos de mouse (`CROP_CANVAS_INTERACTION_OK`).

---

### Etapa 7 — Bloco B: Converter & Extrair

#### Solicitação / Prompt do Usuário
> *"Funcionou, vamos para a próxima etapa"*

#### Solução Implementada
- **Motor (`ginsu_pdf/core/converter.py`):**
  1. **Extrair Imagens Embutidas (`extract_embedded_images` — estilo PDF2IMG):** extrai objetos originais via `get_images(full=True)` + `extract_image(xref)`, com filtro de dimensão mínima (`min_px`), deduplicação por `xref` e hash **MD5** (evitando logotipos repetidos) e exportação no formato original ou convertido para `PNG`/`JPEG`/`WebP`.
  2. **PDF → Imagens (`pdf_to_images`):** renderiza cada página em `PNG`, `JPEG`, `WebP`, `TIFF` (LZW) ou `BMP` em 150, 200, 300 ou 600 DPI.
  3. **Exportar TXT / Markdown (`export_text_and_markdown` — estilo PDF2MD):** utiliza `pymupdf4llm.to_markdown` para Markdown estruturado (com opção de salvar imagens vinculadas e separadores de página) e `page.get_text("text", sort=True)` para texto puro `.txt` (ou ambos simultaneamente).
- **Integração:** conectada `convert_view.py` com pasta de saída comum, `ProgressBarRow` e `FunctionWorker`.
- **Validação:** teste automatizado com PDF contendo texto formatado, imagem repetida em 2 páginas e ícone pequeno (`BLOCK_B_ALL_TESTS_PASSED`).

---

### Etapa 8 — Bloco C: Otimizar & Hardware (OCR, Comprimir, Achatar, Scanner WIA e Impressão)

#### Solicitação / Prompt do Usuário
> *"Vamos para a próxima etapa"*

#### Diagnóstico de Ambiente
- Detectado `C:\Program Files\Tesseract-OCR\tesseract.exe` instalado no sistema com **161 idiomas** disponíveis.
- Instalado `pywin32` (`requirements.txt` atualizado) para acesso COM ao **Windows Image Acquisition (WIA)**.

#### Solução Implementada
- **Motor de Otimização (`ginsu_pdf/core/optimizer.py`):**
  1. **OCR (`run_ocr_pdf`):** localiza automaticamente `tesseract.exe`, lista idiomas instalados, aplica OCR página a página via subprocesso oculto (`CREATE_NO_WINDOW`) gerando PDF pesquisável, pula páginas que já possuem texto (`>= 20` caracteres) e salva com o sufixo configurável (`_ocr`).
  2. **Comprimir PDF (`compress_pdf`):** reamostra imagens embutidas conforme perfil (*Web*, *E-book*, *Impressão*) preservando texto vetorial, remove metadados opcionais, salva com `garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True` e retorna `CompressResult` com comparativo Antes → Depois (%).
  3. **Achatar PDF (`flatten_pdf`):** modo *formulários/anotações* (`doc.bake(annots=True, widgets=True)` mantendo texto) ou modo *rasterização completa* (150/200/300 DPI).
- **Motor de Hardware (`ginsu_pdf/core/io_tools.py`):**
  4. **Scanner WIA (`list_wia_scanners`, `scan_wia_pages`):** conecta via `WIA.DeviceManager`, configura modo de cor, DPI, alimentador automático (ADF) e frente/verso, limpando referências COM antes de `CoUninitialize()`.
  5. **Impressão nativa (`list_system_printers`, `print_pdf_document`):** usa `PySide6.QtPrintSupport` (`QPrinter`, `QPrinterInfo`, `QPainter`) + PyMuPDF para listar impressoras reais do Windows e imprimir com cópias, intervalo, duplex e ajuste à página.
- **Integração:** conectadas `optimize_view.py` (com badge de status do Tesseract e campo de idiomas extras) e `io_view.py`.
- **Validação:** teste real de OCR em PDF somente-imagem (texto reconhecido com precisão), compressão (99,6% em imagem de teste), achatamento e detecção de 7 impressoras no Windows (`BLOCK_C_ALL_TESTS_PASSED`).

---

### Etapa 9 — Ícone da Faca, Correção do Explorer, Configuração do Scanner e Visualizador Flutuante

#### Solicitação / Prompt do Usuário
> *"1. Troque o ícone da tesoura pelo de uma faca na diagonal com a ponta apontando para cima direita. Mantenha cor do ícone.*  
> *2. Após digitalizar o arquivo e salvar como pdf, não abre a pasta de destino ao clicar no respectivo botão.*  
> *3. Seria interessante poder acessar a configuração do scaner, como uma opção.*  
> *4. Outra funcionalidade útil, seria ter um visualizador de pdf disponível em todas as ferramentas. Assim, se o usuário precisar conferir o pdf, clicaria nesse botão e poderia conferir nomero de página, capítulo, etc. Esse visualizador poderia ser uma janela flutuante, redimensionável, pesquisável e com avanço de páginas. A janela sempre abre na proporção exata do pdf, se ajustando a cada um deles. Ao redimensionar a largura, por exemplo, a altura muda na mesma porporção."*

#### Solução Implementada
1. **Ícone da faca (`ginsu_pdf/icons.py`, `main_window.py`, `split_view.py`):** criado ícone vetorial `"knife"` na diagonal apontando para cima-direita, acompanhando a cor do tema.
2. **Abertura confiável da pasta (`ginsu_pdf/ui/widgets.py`):** criada `open_folder_in_explorer(target_dir, select_file)` usando `Path.resolve()`, `os.path.normpath` e `subprocess.Popen(["explorer", "/select,", ...])` (com fallback `QDesktopServices.openUrl`), resolvendo falhas em caminhos relativos e unidades montadas como Google Drive (`Z:\`).
3. **Configuração nativa do scanner (`ginsu_pdf/core/io_tools.py` + `io_view.py`):** adicionada `open_scanner_properties_dialog` via `WIA.CommonDialog.ShowDeviceProperties` (fallback `ShowItemProperties`) e botão **"Configurar scanner..."**.
4. **Visualizador Flutuante de PDF (`ginsu_pdf/ui/pdf_viewer.py` + `main_window.py`):**
   - Botão global **"Visualizar PDF"** na barra superior, carregando automaticamente o PDF ativo na ferramenta aberta (ou permitindo abrir/arrastar qualquer PDF).
   - Janela não-modal com navegação (`◀`/`▶`, spinbox, teclado, roda do mouse), seletor de **Capítulos / Sumário** e pesquisa **`Ctrl+F`** com destaque amarelo sobre a página (`page.search_for`).
   - Ajuste automático à proporção real de cada página (retrato ou paisagem) e fechamento seguro do handle do arquivo em `closeEvent` (evitando bloqueio no Windows).

---

### Etapa 10 — Shape da Faca Chef e Envio do PDF Digitalizado para OCR

#### Solicitação / Prompt do Usuário
> *"1. gostaria que o ícone tivesse esse shape de faca anexada.*  
> *2. Aopos scanear, seria interessante enviar o pdf para o ocr. é possível?"*  
> *(Anexada imagem de referência de uma faca chef com lâmina larga curva, linha do fio, guarda superior e cabo anatômico com pino.)*

#### Solução Implementada
1. **Redesenho fiel do SVG (`ginsu_pdf/icons.py`):** redesenhado `"knife"` com dorso reto, barriga curva da lâmina, linha interna do fio, guarda superior, cabo anatômico ondulado e pino/rebite, espelhado horizontalmente (`translate(24,0) scale(-1,1)`) para apontar para cima-direita na diagonal. Validado visualmente em 128 px e na barra superior.
2. **Fluxo integrado Scanner → OCR (`ginsu_pdf/ui/views/io_view.py` + `main_window.py`):**
   - Adicionado sinal `send_pdf_to_ocr(str)` na `IoView`.
   - Criado botão direto **"Salvar e Enviar para OCR"** e também opção **"Enviar para OCR"** no diálogo pós-salvamento.
   - A `MainWindow` recebe o sinal, alterna automaticamente para a tela **OCR (Tesseract)** e já carrega o PDF recém-digitalizado pronto para execução.

---

### Etapa 11 — Correção da Tremulação ao Redimensionar o Visualizador Flutuante

#### Solicitação / Prompt do Usuário
> *"Ao acionar o visualizar pdf, a janela abre como planejado, mas ao tentar redimensioná-la, ela treme e volta para a dimensão original"*

#### Diagnóstico
- No Windows, chamar `self.resize()` dentro de `resizeEvent()` durante o arraste da borda conflita com o loop modal `WM_SIZING` do gerenciador de janelas Win32, fazendo a janela tremer e retornar ao tamanho anterior.

#### Solução Implementada (`ginsu_pdf/ui/pdf_viewer.py`)
- Removido o `self.resize()` recursivo do `resizeEvent`.
- Implementada a interceptação nativa da mensagem **`WM_SIZING` (`0x0214`)** via `nativeEvent` usando `ctypes` + `wintypes.MSG` / `wintypes.RECT`:
  - Considera a escala HiDPI (`devicePixelRatioF()`), moldura externa do Windows e altura das duas barras internas (`_chrome_height()`).
  - Ajusta diretamente o `RECT` antes de o Windows redesenhar a janela, respeitando qual borda ou canto está sendo puxado (`wParam` 1 a 8).
- **Validação:** teste unitário simulando mensagem Win32 `WM_SIZING` na borda direita (`WM_SIZING_OK: 700x1109`).

---

### Etapa 12 — Manual Editorial em PDF e Publicação no GitHub

#### Solicitação / Prompt do Usuário
> *"vamos para a próxima etapa"*  
> *(Seguido pelo envio da URL do repositório: `https://github.com/marcioandrei/ginsu-pdf.git`)*

#### Solução Implementada
- **Gerador automatizado de screenshots e Manual PDF (`scripts/generate_manual.py`):**
  - Cria um PDF acadêmico fictício bem diagramado (`Metodologia_Cientifica.pdf`, com capa, 3 capítulos, bookmarks, gráfico colorido e página em branco) para exibir dados reais e bonitos em todas as capturas.
  - Captura automaticamente **11 screenshots reais** em `docs/screenshots/` cobrindo todas as ferramentas, tema escuro + vermelho, tema claro + esmeralda e o visualizador flutuante com busca destacada.
  - Renderiza **Capa full-bleed** (margem 0) e **Miolo editorial** (margens A4 16/20 mm) separadamente via `QWebEngineView.page().printToPdf()`, unindo e adicionando cabeçalho/rodapé paginados (`Página X de 13`) com PyMuPDF — após inspeção visual que detectou e corrigiu a sobreposição inicial de margens.
  - Gera também a versão Markdown em `docs/MANUAL.md`.
- **Documentação de repositório:** criados `README.md` completo e `LICENSE` com os direitos autorais de **Prof. Dr Márcio A. Guimarães**.
- **Publicação no GitHub:** `git init -b main`, commit inicial (`5ab7e5f`, 46 arquivos), adição de `origin` e `git push -u origin main`.

---

### Etapa 13 — Executável Portátil Windows (`.exe`) e Release `v0.1.0`

#### Solicitação / Prompt do Usuário
> *"Não gerou o executável? Vamos fazer então. faça também o texto da release."*

#### Solução Implementada
- **Ícone `.ico` e Build Automatizado (`scripts/build_exe.py`):**
  - Gera `assets/ginsu_pdf.ico` multi-resolução (16 a 256 px) com a faca Ginsu vermelha sobre fundo escuro arredondado.
  - Compila via **PyInstaller** (`--onefile --windowed`) excluindo módulos Qt pesados não usados no app (`QtWebEngine*`, `Qt3D*`, `QtQuick*`, `QtQml*`, `QtMultimedia*`, etc.) para manter o binário enxuto e rápido.
  - Gerado `release/Ginsu PDF 0.1.0.exe` (`139,8 MB`, adicionado `release/` ao `.gitignore` para não sobrecarregar o Git).
- **Notas oficiais da Release (`docs/RELEASE_v0.1.0.md`):** documento completo pronto para colar na página de Release do GitHub.
- **Validação e Tag:** testado o executável real no Windows (`EXE_RUNNING_OK: True`), feito commit (`ab124c9`) e enviada a tag **`v0.1.0`** ao GitHub (`git push origin main --tags`).

---

## Arquitetura Final do Projeto

```text
Ginsu PDF/
├── main.py                                 # Ponto de entrada da aplicação Qt 6
├── executar_ginsu_pdf.bat                  # Atalho de execução rápida no Windows
├── requirements.txt                        # Dependências Python
├── README.md                               # Documentação principal do repositório
├── LICENSE                                 # Direitos autorais (Prof. Dr Márcio A. Guimarães)
├── plano_ginsu_pdf.md                      # Plano original de requisitos
├── HISTORICO_DESENVOLVIMENTO_GINSU_PDF.md  # Este documento de histórico completo
├── assets/
│   └── ginsu_pdf.ico                       # Ícone oficial multi-resolução da faca Ginsu
├── docs/
│   ├── Manual-Ginsu-PDF.pdf                # Manual Oficial do Usuário (13 págs., diagramado)
│   ├── MANUAL.md                           # Versão Markdown do manual
│   ├── RELEASE_v0.1.0.md                   # Texto oficial da Release v0.1.0
│   └── screenshots/                        # 11 capturas reais em alta resolução
├── scripts/
│   ├── generate_manual.py                  # Captura de screenshots e compilação do Manual PDF
│   └── build_exe.py                        # Geração do .ico e compilação do .exe via PyInstaller
├── release/                                # (ignorado no Git) Binário compilado Ginsu PDF 0.1.0.exe
└── ginsu_pdf/
    ├── app_info.py                         # Nome, versão, autoria e copyright
    ├── theme.py                            # Temas Claro/Escuro, contraste WCAG, QSS e persistência
    ├── icons.py                            # Ícones SVG dinâmicos (incluindo faca chef Ginsu)
    ├── core/
    │   ├── splitter.py                     # 6 modos de divisão (PyMuPDF + NumPy)
    │   ├── organizer.py                    # Extrair, Remover, Crop/Auto-Crop, Juntar PDFs, Imagens→PDF
    │   ├── converter.py                    # PDF2IMG, PDF→Imagens, Exportar TXT/Markdown (PDF2MD)
    │   ├── optimizer.py                    # Tesseract OCR, Comprimir PDF, Achatar PDF
    │   └── io_tools.py                     # Scanner Windows WIA (incl. propriedades) e Impressão nativa
    └── ui/
        ├── main_window.py                  # Janela principal, barra superior, sidebar e navegação
        ├── theme_popover.py                # Controle Sol/Lua + Popover de cores (estilo YouCourse)
        ├── pdf_viewer.py                   # Visualizador flutuante proporcional (WM_SIZING) e pesquisável
        ├── widgets.py                      # DropZone, miniaturas, ProgressBarRow, Explorer helper
        ├── workers.py                      # FunctionWorker (QThread) com progresso e cancelamento
        └── views/
            ├── split_view.py               # Tela Dividir PDF (6 abas + miniaturas de intervalos)
            ├── crop_view.py                # Tela Recortar Páginas (8 alças + Auto-Crop)
            ├── pages_view.py               # Tela Extrair & Remover Páginas
            ├── merge_view.py               # Tela Juntar PDFs & Imagens → PDF
            ├── convert_view.py             # Tela Converter & Extrair
            ├── optimize_view.py            # Tela OCR, Comprimir & Achatar
            ├── io_view.py                  # Tela Scanner WIA (com envio para OCR) & Impressão
            └── settings_view.py            # Tela Configurações & Direitos Autorais
```

---

## Principais Lições de Engenharia Aplicadas

1. **Validação durante digitação (`QSpinBox`):** desativar `keyboardTracking` e adiar normalização para `editingFinished` evita conflito com dígitos intermediários em números de 2 ou mais algarismos.
2. **Detecção de páginas em branco:** combinar verificação de texto extraível + limiar fino de pixels escuros (`0,00%–2,00%`) evita falsos positivos em páginas minimalistas como capas e divisórias.
3. **Proporção travada em janelas no Windows:** interceptar `WM_SIZING` no `nativeEvent` (em vez de chamar `resize()` dentro de `resizeEvent()`) elimina totalmente a tremulação de redimensionamento.
4. **Abertura de pastas em unidades montadas (`Z:\`):** usar `Path.resolve()` + `explorer /select,` garante abertura confiável no Windows Explorer mesmo em drives do Google Drive.
5. **Empacotamento enxuto de apps PySide6:** excluir explicitamente submódulos Qt não utilizados no PyInstaller (`QtWebEngine*`, `Qt3D*`, `QtQuick*`, `QtMultimedia*`) reduz centenas de megabytes no executável final.
6. **Inspeção visual automatizada:** capturar screenshots reais da interface e das páginas renderizadas do Manual PDF permitiu identificar e corrigir detalhes de layout (largura das abas, formato do ícone e margens A4 do manual) antes da entrega final.

---

*© 2026 Prof. Dr Márcio A. Guimarães. Todos os direitos reservados.*
