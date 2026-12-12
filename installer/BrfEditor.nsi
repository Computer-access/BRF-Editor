; NSIS 3 script for BRF Editor. Made by installer.cmd:
;   makensis /DAPP_VERSION=1.0.0 installer\BrfEditor.nsi
; Input: dist\BrfEditor (PyInstaller folder with data\liblouis). Output: dist\BrfEditor-<version>-setup.exe
;
; Installs for the current user (no administrator rights needed) or, if you choose, for everyone.
; Every page is a plain Windows dialog with buttons, radio buttons and check boxes, so screen readers
; read it. Silent install:  BrfEditor-<version>-setup.exe /S [/CurrentUser | /AllUsers] [/D=folder]
;   extra switches for a silent install: /NOCONTEXTMENU /NOSENDTO /OPENBRF /DESKTOP

Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma

!ifndef APP_VERSION
  !define APP_VERSION "0.0.0"
!endif
!define APP_NAME "BRF Editor"
!define APP_EXE "BrfEditor.exe"
!define PUBLISHER "Computer-access"
!define VERB "BrfEditor.Convert"
!define CONVERT_LABEL "Convert to BRF with BRF Editor"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\BrfEditor"
!define APP_KEY "Software\Computer-access\BRF Editor"
!define INNO_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\{6C1F0E52-7B3A-4C8E-9A41-2D5B8F0B7E10}_is1"
!define SRC "..\dist\BrfEditor"

Name "${APP_NAME}"
OutFile "..\dist\BrfEditor-${APP_VERSION}-setup.exe"
BrandingText "${APP_NAME} ${APP_VERSION}"

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "FileDescription" "${APP_NAME} setup"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "LegalCopyright" "${PUBLISHER}"

; ---------------------------------------------------------------- for one user or for everyone
!define MULTIUSER_EXECUTIONLEVEL Highest
!define MULTIUSER_MUI
!define MULTIUSER_INSTALLMODE_COMMANDLINE
!define MULTIUSER_USE_PROGRAMFILES64
!define MULTIUSER_INSTALLMODE_DEFAULT_CURRENTUSER
!define MULTIUSER_INSTALLMODE_INSTDIR "${APP_NAME}"
!define MULTIUSER_INSTALLMODE_INSTDIR_REGISTRY_KEY "${APP_KEY}"
!define MULTIUSER_INSTALLMODE_INSTDIR_REGISTRY_VALUENAME "InstallDir"
!define MULTIUSER_INSTALLMODE_DEFAULT_REGISTRY_KEY "${APP_KEY}"
!define MULTIUSER_INSTALLMODE_DEFAULT_REGISTRY_VALUENAME "InstallDir"
!include MultiUser.nsh
!include MUI2.nsh
!include nsDialogs.nsh
!include LogicLib.nsh
!include FileFunc.nsh
!include x64.nsh

!define MUI_ABORTWARNING
!define MUI_ICON "${NSISDIR}\Contrib\Graphics\Icons\modern-install.ico"
!define MUI_UNICON "${NSISDIR}\Contrib\Graphics\Icons\modern-uninstall.ico"

; ---------------------------------------------------------------- pages
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MULTIUSER_PAGE_INSTALLMODE
!insertmacro MUI_PAGE_DIRECTORY
Page custom OptionsPage OptionsLeave
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Start ${APP_NAME} now"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\_internal\docs\user-guide.html"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Open the user guide"
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

; ---------------------------------------------------------------- options (plain check boxes)
Var OptContextMenu
Var OptSendTo
Var OptOpenBrf
Var OptDesktop
Var hContextMenu
Var hSendTo
Var hOpenBrf
Var hDesktop

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP|MB_OK "${APP_NAME} needs 64-bit Windows."
    Abort
  ${EndIf}
  SetRegView 64
  StrCpy $R9 $INSTDIR                 ; a folder given with /D= (MULTIUSER_INIT would replace it)
  !insertmacro MULTIUSER_INIT
  ${If} $R9 != ""
    StrCpy $INSTDIR $R9
  ${EndIf}
  StrCpy $OptContextMenu ${BST_CHECKED}
  StrCpy $OptSendTo ${BST_CHECKED}
  StrCpy $OptOpenBrf ${BST_UNCHECKED}
  StrCpy $OptDesktop ${BST_UNCHECKED}
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/NOCONTEXTMENU" $R1
  ${IfNot} ${Errors}
    StrCpy $OptContextMenu ${BST_UNCHECKED}
  ${EndIf}
  ClearErrors
  ${GetOptions} $R0 "/NOSENDTO" $R1
  ${IfNot} ${Errors}
    StrCpy $OptSendTo ${BST_UNCHECKED}
  ${EndIf}
  ClearErrors
  ${GetOptions} $R0 "/OPENBRF" $R1
  ${IfNot} ${Errors}
    StrCpy $OptOpenBrf ${BST_CHECKED}
  ${EndIf}
  ClearErrors
  ${GetOptions} $R0 "/DESKTOP" $R1
  ${IfNot} ${Errors}
    StrCpy $OptDesktop ${BST_CHECKED}
  ${EndIf}
FunctionEnd

Function un.onInit
  SetRegView 64
  !insertmacro MULTIUSER_UNINIT
FunctionEnd

Function OptionsPage
  !insertmacro MUI_HEADER_TEXT "Options" "Choose what else the setup does. Tab moves between the check boxes."
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}
  ${NSD_CreateCheckbox} 0 0u 100% 12u '&Add "${CONVERT_LABEL}" to the Explorer right-click menu of documents and folders'
  Pop $hContextMenu
  ${NSD_SetState} $hContextMenu $OptContextMenu
  ${NSD_CreateCheckbox} 0 18u 100% 12u 'Add BRF Editor to the Explorer "&Send to" menu'
  Pop $hSendTo
  ${NSD_SetState} $hSendTo $OptSendTo
  ${If} $MultiUser.InstallMode == "AllUsers"
    ${NSD_SetState} $hSendTo ${BST_UNCHECKED}
    EnableWindow $hSendTo 0             ; Send to belongs to one user
  ${EndIf}
  ${NSD_CreateCheckbox} 0 36u 100% 12u "&Open .brf and .brl files with BRF Editor when you press Enter on them"
  Pop $hOpenBrf
  ${NSD_SetState} $hOpenBrf $OptOpenBrf
  ${NSD_CreateCheckbox} 0 54u 100% 12u "Create a &desktop shortcut"
  Pop $hDesktop
  ${NSD_SetState} $hDesktop $OptDesktop
  ${NSD_SetFocus} $hContextMenu
  nsDialogs::Show
FunctionEnd

Function OptionsLeave
  ${NSD_GetState} $hContextMenu $OptContextMenu
  ${NSD_GetState} $hSendTo $OptSendTo
  ${NSD_GetState} $hOpenBrf $OptOpenBrf
  ${NSD_GetState} $hDesktop $OptDesktop
FunctionEnd

; ---------------------------------------------------------------- helpers
!macro ConvertVerb EXT
  WriteRegStr SHCTX "Software\Classes\SystemFileAssociations\${EXT}\shell\${VERB}" "" "${CONVERT_LABEL}"
  WriteRegStr SHCTX "Software\Classes\SystemFileAssociations\${EXT}\shell\${VERB}" "MultiSelectModel" "Player"
  WriteRegStr SHCTX "Software\Classes\SystemFileAssociations\${EXT}\shell\${VERB}\command" "" '"$INSTDIR\${APP_EXE}" --convert "%1"'
!macroend

!macro OpenVerb EXT
  WriteRegStr SHCTX "Software\Classes\SystemFileAssociations\${EXT}\shell\BrfEditor.Open" "" "Open with ${APP_NAME}"
  WriteRegStr SHCTX "Software\Classes\SystemFileAssociations\${EXT}\shell\BrfEditor.Open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'
  WriteRegStr SHCTX "Software\Classes\${EXT}\OpenWithProgids" "BrfEditor.brf" ""
!macroend

!macro RemoveVerbs ROOT
  !insertmacro RemoveVerbsFor ${ROOT} .txt
  !insertmacro RemoveVerbsFor ${ROOT} .md
  !insertmacro RemoveVerbsFor ${ROOT} .markdown
  !insertmacro RemoveVerbsFor ${ROOT} .rtf
  !insertmacro RemoveVerbsFor ${ROOT} .docx
  !insertmacro RemoveVerbsFor ${ROOT} .odt
  !insertmacro RemoveVerbsFor ${ROOT} .html
  !insertmacro RemoveVerbsFor ${ROOT} .htm
  !insertmacro RemoveVerbsFor ${ROOT} .xhtml
  !insertmacro RemoveVerbsFor ${ROOT} .epub
  DeleteRegKey ${ROOT} "Software\Classes\Directory\shell\${VERB}"
  DeleteRegKey ${ROOT} "Software\Classes\SystemFileAssociations\.brf\shell\BrfEditor.Open"
  DeleteRegKey ${ROOT} "Software\Classes\SystemFileAssociations\.brl\shell\BrfEditor.Open"
!macroend

!macro RemoveVerbsFor ROOT EXT
  DeleteRegKey ${ROOT} "Software\Classes\SystemFileAssociations\${EXT}\shell\${VERB}"
!macroend

; the default program for .brf / .brl is taken back only if it is still BRF Editor
!macro ForgetDefault ROOT EXT
  ReadRegStr $1 ${ROOT} "Software\Classes\${EXT}" ""
  ${If} $1 == "BrfEditor.brf"
    DeleteRegValue ${ROOT} "Software\Classes\${EXT}" ""
  ${EndIf}
  DeleteRegValue ${ROOT} "Software\Classes\${EXT}\OpenWithProgids" "BrfEditor.brf"
  DeleteRegKey /ifempty ${ROOT} "Software\Classes\${EXT}\OpenWithProgids"
!macroend

!macro WaitForClose
  ; BRF Editor must not be running while its files are replaced or removed
  ${Do}
    nsExec::ExecToStack 'tasklist /FI "IMAGENAME eq ${APP_EXE}" /NH'
    Pop $0
    Pop $1
    ${StrStrBrf} $2 $1 "${APP_EXE}"
    ${If} $2 == ""
      ${Break}
    ${EndIf}
    ${If} ${Silent}
      nsExec::Exec 'taskkill /F /IM ${APP_EXE}'
      Sleep 2000
    ${Else}
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${APP_NAME} is running. Close it, then choose Retry." IDRETRY +2
      Abort
    ${EndIf}
  ${Loop}
!macroend

; a small case-insensitive "contains" for the check above
!macro StrStrBrf OUT HAYSTACK NEEDLE
  Push `${HAYSTACK}`
  Push `${NEEDLE}`
  Call ${UNPREFIX}StrContains
  Pop `${OUT}`
!macroend
!define StrStrBrf '!insertmacro StrStrBrf'

!macro StrContainsFunc UN
Function ${UN}StrContains
  Exch $R1        ; needle
  Exch
  Exch $R2        ; haystack
  Push $R3
  Push $R4
  Push $R5
  StrLen $R3 $R1
  StrCpy $R4 0
  StrCpy $R5 ""
  ${Do}
    StrCpy $0 $R2 $R3 $R4
    ${If} $0 == ""
      ${Break}
    ${EndIf}
    ${If} $0 == $R1
      StrCpy $R5 $R1
      ${Break}
    ${EndIf}
    IntOp $R4 $R4 + 1
  ${Loop}
  StrCpy $R1 $R5
  Pop $R5
  Pop $R4
  Pop $R3
  Pop $R2
  Exch $R1
FunctionEnd
!macroend
!insertmacro StrContainsFunc ""
!insertmacro StrContainsFunc "un."

; ---------------------------------------------------------------- install
Section "BRF Editor" SecMain
  SectionIn RO
  !define UNPREFIX ""
  !insertmacro WaitForClose
  !undef UNPREFIX

  ; an earlier Inno Setup install of BRF Editor is removed first, so Windows lists the program once
  ${If} $MultiUser.InstallMode == "AllUsers"
    ReadRegStr $0 HKLM "${INNO_KEY}" "UninstallString"
  ${Else}
    ReadRegStr $0 HKCU "${INNO_KEY}" "UninstallString"
  ${EndIf}
  ${If} $0 != ""
    DetailPrint "Removing the earlier BRF Editor (Inno Setup)"
    ExecWait '$0 /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
    ; Inno's uninstaller may go on in a copy of itself: wait until it has finished (at most a minute)
    StrCpy $3 0
    ${Do}
      ${If} $MultiUser.InstallMode == "AllUsers"
        ReadRegStr $0 HKLM "${INNO_KEY}" "UninstallString"
      ${Else}
        ReadRegStr $0 HKCU "${INNO_KEY}" "UninstallString"
      ${EndIf}
      ${If} $0 == ""
      ${OrIf} $3 >= 60
        ${Break}
      ${EndIf}
      Sleep 1000
      IntOp $3 $3 + 1
    ${Loop}
    Sleep 1000
  ${EndIf}

  SetOutPath "$INSTDIR"
  ; files of an earlier version are replaced as a whole
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\data"
  File /r "${SRC}\*"
  File "/oname=LICENSE.txt" "..\LICENSE"
  File "..\README.md"
  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; Start menu
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME} user guide.lnk" "$INSTDIR\_internal\docs\user-guide.html"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME} user guide in Kannada.lnk" "$INSTDIR\_internal\docs\user-guide-kn.html"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\uninstall.exe" "/$MultiUser.InstallMode"
  ${If} $OptDesktop == ${BST_CHECKED}
    CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  ${EndIf}
  ${If} $OptSendTo == ${BST_CHECKED}
  ${AndIf} $MultiUser.InstallMode == "CurrentUser"
    CreateShortcut "$SENDTO\${APP_NAME} (convert to BRF).lnk" "$INSTDIR\${APP_EXE}" "--convert"
  ${EndIf}

  ; Explorer: "Convert to BRF" on documents (one BrfEditor.exe per file; the first collects them all)
  ${If} $OptContextMenu == ${BST_CHECKED}
    !insertmacro ConvertVerb .txt
    !insertmacro ConvertVerb .md
    !insertmacro ConvertVerb .markdown
    !insertmacro ConvertVerb .rtf
    !insertmacro ConvertVerb .docx
    !insertmacro ConvertVerb .odt
    !insertmacro ConvertVerb .html
    !insertmacro ConvertVerb .htm
    !insertmacro ConvertVerb .xhtml
    !insertmacro ConvertVerb .epub
    WriteRegStr SHCTX "Software\Classes\Directory\shell\${VERB}" "" "Convert documents in this folder to BRF with ${APP_NAME}"
    WriteRegStr SHCTX "Software\Classes\Directory\shell\${VERB}\command" "" '"$INSTDIR\${APP_EXE}" --convert "%1"'
  ${EndIf}

  ; "Open with BRF Editor" on .brf and .brl (always), the program as a handler, optionally the default
  WriteRegStr SHCTX "Software\Classes\BrfEditor.brf" "" "Braille file (BRF)"
  WriteRegStr SHCTX "Software\Classes\BrfEditor.brf\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
  WriteRegStr SHCTX "Software\Classes\BrfEditor.brf\shell\open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'
  !insertmacro OpenVerb .brf
  !insertmacro OpenVerb .brl
  ${If} $OptOpenBrf == ${BST_CHECKED}
    WriteRegStr SHCTX "Software\Classes\.brf" "" "BrfEditor.brf"
    WriteRegStr SHCTX "Software\Classes\.brl" "" "BrfEditor.brf"
  ${EndIf}

  ; Apps and features
  WriteRegStr SHCTX "${APP_KEY}" "InstallDir" "$INSTDIR"
  WriteRegStr SHCTX "${UNINST_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr SHCTX "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr SHCTX "${UNINST_KEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr SHCTX "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr SHCTX "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr SHCTX "${UNINST_KEY}" "UninstallString" '"$INSTDIR\uninstall.exe" /$MultiUser.InstallMode'
  WriteRegStr SHCTX "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /$MultiUser.InstallMode /S'
  WriteRegDWORD SHCTX "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD SHCTX "${UNINST_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD SHCTX "${UNINST_KEY}" "EstimatedSize" "$0"

  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'   ; Explorer reads the new menus
SectionEnd

; ---------------------------------------------------------------- uninstall
Section "Uninstall"
  !define UNPREFIX "un."
  !insertmacro WaitForClose
  !undef UNPREFIX

  Delete "$SMPROGRAMS\${APP_NAME}\*.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SENDTO\${APP_NAME} (convert to BRF).lnk"

  !insertmacro RemoveVerbs SHCTX
  !insertmacro RemoveVerbs HKCU              ; also what Tools, "Add to the Explorer context menu" made
  !insertmacro ForgetDefault SHCTX .brf
  !insertmacro ForgetDefault SHCTX .brl
  DeleteRegKey SHCTX "Software\Classes\BrfEditor.brf"
  DeleteRegKey SHCTX "${UNINST_KEY}"
  DeleteRegKey SHCTX "${APP_KEY}"
  DeleteRegKey /ifempty SHCTX "Software\Computer-access"

  ; only the program's own files: your settings and BRF files are kept
  Delete "$INSTDIR\${APP_EXE}"
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\data"
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd
