; Instal·lador per a Windows. El crea `fes.py`. S'instal·la només per a l'usuari, sense permisos d'administrador.
Unicode true
SetCompressor /SOLID lzma
!include MUI2.nsh
!include x64.nsh
!define CLAU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Horaria"
Name "Horaria"
OutFile "${SORTIDA}"
InstallDir "$LOCALAPPDATA\Programs\Horaria"
RequestExecutionLevel user
!define MUI_ICON "${ORIGEN}/horaria.ico"
!define MUI_UNICON "${ORIGEN}/horaria.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\python\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS '$\"$INSTDIR\horaria.pyw$\"'
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
; Surt en l'idioma del Windows; si no és cap d'aquests, en el primer.
!insertmacro MUI_LANGUAGE "Catalan"
!insertmacro MUI_LANGUAGE "Spanish"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "French"

LangString OBERT ${LANG_CATALAN} "Horaria està obert. Tanca'l amb el botó «Tanca Horaria» i torna-ho a provar."
LangString OBERT ${LANG_SPANISH} "Horaria está abierto. Ciérralo con el botón «Cierra Horaria» y vuelve a probarlo."
LangString OBERT ${LANG_ENGLISH} "Horaria is open. Close it with the “Close Horaria” button and try again."
LangString OBERT ${LANG_FRENCH} "Horaria est ouvert. Fermez-le avec le bouton « Fermer Horaria » et réessayez."
LangString BITS ${LANG_CATALAN} "Horaria necessita un Windows de 64 bits."
LangString BITS ${LANG_SPANISH} "Horaria necesita un Windows de 64 bits."
LangString BITS ${LANG_ENGLISH} "Horaria needs a 64-bit version of Windows."
LangString BITS ${LANG_FRENCH} "Horaria nécessite un Windows 64 bits."

; Amb Horaria obert no es poden canviar els seus fitxers.
!macro COMPROVA_TANCAT
  torna:
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 tancat
  ClearErrors
  FileOpen $0 "$INSTDIR\python\pythonw.exe" a
  IfErrors 0 lliure
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(OBERT)" /SD IDCANCEL IDRETRY torna
  Abort
  lliure:
  FileClose $0
  tancat:
!macroend

!macro TREU_PROGRAMA
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\biblioteques"
  RMDir /r "$INSTDIR\fet"
  RMDir /r "$INSTDIR\python"
!macroend

Section
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "$(BITS)" /SD IDOK
    Abort
  ${EndIf}
  !insertmacro COMPROVA_TANCAT
  !insertmacro TREU_PROGRAMA
  SetOutPath "$INSTDIR"
  File /r "${ORIGEN}/*"
  CreateShortcut "$SMPROGRAMS\Horaria.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\horaria.pyw"' "$INSTDIR\horaria.ico"
  CreateShortcut "$DESKTOP\Horaria.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\horaria.pyw"' "$INSTDIR\horaria.ico"
  WriteUninstaller "$INSTDIR\Desinstalla.exe"
  WriteRegStr HKCU "${CLAU}" "DisplayName" "Horaria"
  WriteRegStr HKCU "${CLAU}" "DisplayVersion" "${VERSIO}"
  WriteRegStr HKCU "${CLAU}" "DisplayIcon" "$INSTDIR\horaria.ico"
  WriteRegStr HKCU "${CLAU}" "UninstallString" '"$INSTDIR\Desinstalla.exe"'
  WriteRegDWORD HKCU "${CLAU}" "NoModify" 1
  WriteRegDWORD HKCU "${CLAU}" "NoRepair" 1
SectionEnd

; Els horaris ($LOCALAPPDATA\Horaria) no s'esborren mai.
Section Uninstall
  !insertmacro COMPROVA_TANCAT
  !insertmacro TREU_PROGRAMA
  Delete "$INSTDIR\horaria.pyw"
  Delete "$INSTDIR\horaria.ico"
  Delete "$INSTDIR\LLICENCIES.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\Desinstalla.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Horaria.lnk"
  Delete "$DESKTOP\Horaria.lnk"
  DeleteRegKey HKCU "${CLAU}"
SectionEnd
