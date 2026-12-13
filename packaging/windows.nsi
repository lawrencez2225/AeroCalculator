Unicode True
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AeroCalculator"
!define MUI_ICON "..\build\AeroCalculator.ico"
!define MUI_UNICON "..\build\AeroCalculator.ico"
!define MUI_ABORTWARNING
Name "AeroCalculator"
OutFile "..\release\AeroCalculator-Windows-x64-Setup.exe"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\AeroCalculator"
SetCompressor /SOLID lzma
ShowInstDetails show
VIProductVersion "0.1.0.2"
VIAddVersionKey "ProductName" "AeroCalculator"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "AeroCalculator Windows x64"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "2026 AeroCalculator contributors"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "AeroCalculator requires Windows x64." /SD IDOK
    Abort
  ${EndIf}
  SetRegView 64
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  ${If} $0 != ""
    StrCpy $INSTDIR $0
  ${EndIf}
  IfSilent done
  !insertmacro MUI_LANGDLL_DISPLAY
  done:
FunctionEnd

Section "AeroCalculator"
  SetShellVarContext current
  SetRegView 64
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  StrCmp $INSTDIR $0 check_existing check_empty
  check_existing:
    IfFileExists "$INSTDIR\AeroCalculator.install-id" ready check_empty
  check_empty:
    FindFirst $1 $2 "$INSTDIR\*"
    loop:
      StrCmp $2 "" finished
      StrCmp $2 "." next
      StrCmp $2 ".." next
      FindClose $1
      MessageBox MB_ICONSTOP "Please choose an empty folder for AeroCalculator." /SD IDOK
      Abort
    next:
      FindNext $1 $2
      Goto loop
    finished:
      FindClose $1
  ready:
  SetOutPath "$INSTDIR"
  File /r "..\dist\AeroCalculator\*"
  FileOpen $1 "$INSTDIR\AeroCalculator.install-id" w
  FileWrite $1 "AeroCalculator Windows x64"
  FileClose $1
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\AeroCalculator.lnk" "$INSTDIR\AeroCalculator.exe"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "AeroCalculator"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\AeroCalculator.exe"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  StrCmp $0 $INSTDIR 0 refused
  IfFileExists "$INSTDIR\AeroCalculator.install-id" 0 refused
  !include "..\build\remove.nsh"
  Delete "$SMPROGRAMS\AeroCalculator.lnk"
  DeleteRegKey HKCU "${UNKEY}"
  Delete "$INSTDIR\AeroCalculator.install-id"
  Delete "$INSTDIR\Uninstall.exe"
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
  Goto done
  refused:
    MessageBox MB_ICONSTOP "AeroCalculator installation identity mismatch." /SD IDOK
    Abort
  done:
SectionEnd
