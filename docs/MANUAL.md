# Ginsu PDF — Manual Oficial do Usuário (v0.1.0)

**Autor:** Prof. Dr Márcio A. Guimarães  
© 2026 Prof. Dr Márcio A. Guimarães. Todos os direitos reservados.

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
