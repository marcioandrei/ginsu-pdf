; Instalador Windows oficial do Ginsu PDF (NSIS Modern UI 2 - Português BR)
Unicode true

!include "MUI2.nsh"

!define APP_NAME "Ginsu PDF"
!define APP_VERSION "0.1.0"
!define APP_PUBLISHER "Prof. Dr Márcio A. Guimarães"
!define APP_EXE "Ginsu PDF ${APP_VERSION}.exe"
!define APP_URL "https://github.com/marcioandrei/ginsu-pdf"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\GinsuPDF"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "..\release\Ginsu PDF Setup ${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Ginsu PDF"
InstallDirRegKey HKCU "${UNINST_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma

; Ícones do instalador e desinstalador
!define MUI_ICON "..\assets\ginsu_pdf.ico"
!define MUI_UNICON "..\assets\ginsu_pdf.ico"
!define MUI_ABORTWARNING

; Executar o app ao concluir a instalação
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Executar o ${APP_NAME} agora"

; Páginas do assistente
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

; Páginas do desinstalador
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

; Idioma Português (Brasil)
!insertmacro MUI_LANGUAGE "PortugueseBR"

Section "Instalar ${APP_NAME}" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"

  ; Copia o executável principal, ícone e manual oficial
  File "..\release\${APP_EXE}"
  File "..\assets\ginsu_pdf.ico"
  File "..\docs\Manual-Ginsu-PDF.pdf"

  ; Gera o desinstalador
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; Atalhos no Menu Iniciar
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\ginsu_pdf.ico"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Manual do Usuário (PDF).lnk" "$INSTDIR\Manual-Ginsu-PDF.pdf"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Desinstalar ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"

  ; Atalho na Área de Trabalho
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\ginsu_pdf.ico"

  ; Registro em Aplicativos Instalados (HKCU - sem exigir Admin)
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "URLInfoAbout" "${APP_URL}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\ginsu_pdf.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Manual do Usuário (PDF).lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Desinstalar ${APP_NAME}.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"

  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\ginsu_pdf.ico"
  Delete "$INSTDIR\Manual-Ginsu-PDF.pdf"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"

  DeleteRegKey HKCU "${UNINST_KEY}"
SectionEnd
