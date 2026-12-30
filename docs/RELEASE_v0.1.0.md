# Ginsu PDF v0.1.0 — Lançamento Inicial

**Autor:** Prof. Dr Márcio A. Guimarães  
**Plataforma:** Windows 10 / 11 (64-bit)  
**Execução:** 100% local e offline (sem envio de documentos para servidores externos)

---

## Destaques desta Versão

O **Ginsu PDF v0.1.0** reúne em um único aplicativo desktop rápido (motor C/C++ via PyMuPDF + interface Qt 6) todas as ferramentas essenciais para trabalhar com PDFs no dia a dia acadêmico e profissional:

### 🔪 Dividir PDF (6 modos inteligentes)
- **Intervalos com miniaturas:** adicione quantos intervalos desejar com prévia em tempo real da página inicial e final, escolhendo entre `Nome original + sufixo` (ex.: `_cap01`) ou `Nome personalizado`.
- **Capítulos / Seções:** leitura automática de marcadores internos (*bookmarks*) com filtro por nível hierárquico.
- **Páginas em branco:** detecção híbrida (texto + densidade de tinta) com tolerância configurável e descarte opcional de separadores.
- **Palavras-chave (automático):** identifica inícios de capítulos por termos configuráveis (`Capítulo`, `Chapter`, Regex), com busca restrita ao topo da página e revisão antes de exportar.
- **Por tamanho (MB):** busca binária adaptativa para respeitar um limite máximo em MB por arquivo.
- **Por quantidade de páginas:** divide a cada *N* páginas ou em *N* partes iguais.

### 👁️ Visualizador Flutuante de PDF (em todas as ferramentas)
- Disponível a qualquer momento pelo botão **Visualizar PDF** na barra superior, carregando automaticamente o PDF da ferramenta ativa.
- **Trava nativa de proporção exata (`WM_SIZING`):** abre na proporção exata da página e mantém a proporção ao redimensionar a largura ou a altura.
- **Pesquisa integrada (`Ctrl+F`)** com destaque em amarelo diretamente sobre a página e menu suspenso de capítulos.

### ✂️ Organizar & Editar
- **Recortar Páginas (Crop):** retângulo interativo móvel e redimensionável pelas **8 alças**, sincronizado com campos numéricos (até 90%), **Auto-Crop**, escopo (*Todas*, *Ímpares*, *Pares* ou *Intervalo*) e recorte visual ou definitivo.
- **Extrair Páginas** (todas individualmente, específicas, ímpares, pares) e **Remover Páginas**.
- **Juntar PDFs** (reordenável, preservando sumário) e **Imagens → PDF** (`PNG`, `JPEG`, `WebP`, `TIFF`, `BMP`).

### 🔄 Converter & Extrair
- **Extrair Imagens Embutidas (PDF2IMG):** filtro de tamanho mínimo e deduplicação automática.
- **PDF → Imagens:** exportação em `PNG`, `JPEG`, `WebP`, `TIFF` (LZW) e `BMP` (150–600 DPI).
- **Exportar TXT / Markdown (PDF2MD):** Markdown estruturado com imagens vinculadas e/ou texto puro.

### ⚡ Otimizar & Hardware
- **OCR (Tesseract multi-idioma):** gera PDF pesquisável com sufixo configurável (`_ocr`) e pula páginas que já possuem texto.
- **Comprimir PDF:** perfis *Web*, *E-book* e *Impressão* com comparativo Antes → Depois.
- **Achatar PDF:** formulários/anotações (mantendo texto) ou rasterização completa.
- **Scanner WIA → PDF:** detecção nativa no Windows, acesso às propriedades do driver do scanner, suporte a ADF/frente e verso e botão **Salvar e Enviar para OCR**.
- **Imprimir PDF:** impressão direta com escolha de impressora, cópias, intervalo, frente/verso e ajuste à página.

### 🎨 Personalização, Produtividade & Segurança
- **Tema Claro e Escuro** + seletor de **cor de destaque dos botões** (8 presets + cor personalizada).
- **Drag & Drop global:** arraste e solte PDFs ou imagens em qualquer área da janela principal.
- **Memória inteligente de pastas:** lembra automaticamente a última pasta de abertura de arquivos e a última pasta de saída, além de permitir fixar uma **pasta de saída padrão** em *Configurações*.
- **Proteção de arquivos:** nunca sobrescreve o PDF original por padrão; processamento em segundo plano com barra de progresso, cancelamento e atalho para abrir a pasta de destino.

---

## Downloads e Documentação

- **Instalador Windows (recomendado — cria atalhos no Menu Iniciar, Área de Trabalho e inclui o Manual PDF):** `Ginsu PDF Setup 0.1.0.exe`
- **Executável Windows portátil (não requer instalação nem Python):** `Ginsu PDF 0.1.0.exe`
- **Manual Oficial do Usuário (PDF diagramado com capturas reais):** [`docs/Manual-Ginsu-PDF.pdf`](https://github.com/marcioandrei/ginsu-pdf/blob/main/docs/Manual-Ginsu-PDF.pdf)

### Requisitos Opcionais
- Para utilizar a aba **OCR (Tesseract)**, é necessário ter o [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) instalado no Windows (detectado automaticamente em `C:\Program Files\Tesseract-OCR\tesseract.exe` ou no `PATH`).

---

© 2026 **Prof. Dr Márcio A. Guimarães**. Todos os direitos reservados.
