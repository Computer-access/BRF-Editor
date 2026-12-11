; Inno Setup 6 script for BRF Editor. Made by installer.cmd:
;   ISCC /DAppVersion=1.0.0 installer\BrfEditor.iss
; Input: dist\BrfEditor (PyInstaller folder with data\liblouis). Output: dist\BrfEditor-<version>-setup.exe
; Installs for the current user without administrator rights; the first page lets you choose all users.

#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#define AppName "BRF Editor"
#define AppExe "BrfEditor.exe"
#define Verb "BrfEditor.Convert"
#define ConvertLabel "Convert to BRF with BRF Editor"

[Setup]
AppId={{6C1F0E52-7B3A-4C8E-9A41-2D5B8F0B7E10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Computer-access
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=BrfEditor-{#AppVersion}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
ChangesAssociations=yes
CloseApplications=yes
VersionInfoVersion={#AppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "contextmenu"; Description: "Add ""{#ConvertLabel}"" to the Explorer right-click menu of documents and folders"
Name: "sendto"; Description: "Add BRF Editor to the Explorer ""Send to"" menu"; Check: not IsAdminInstallMode
Name: "openbrf"; Description: "Open .brf and .brl files with BRF Editor when you press Enter on them"; Flags: unchecked
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\BrfEditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{#AppName} user guide"; Filename: "{app}\_internal\docs\user-guide.html"
Name: "{group}\{#AppName} user guide in Kannada"; Filename: "{app}\_internal\docs\user-guide-kn.html"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{usersendto}\{#AppName} (convert to BRF)"; Filename: "{app}\{#AppExe}"; Parameters: "--convert"; Tasks: sendto

[Registry]
; "Convert to BRF" on documents: Explorer starts one BrfEditor.exe per file, and the first one collects them all.
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.txt\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.md\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.md\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.md\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.markdown\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.markdown\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.markdown\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.rtf\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.docx\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.odt\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.html\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.html\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.html\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.htm\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.htm\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.htm\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xhtml\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xhtml\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.xhtml\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.epub\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "{#ConvertLabel}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.epub\shell\{#Verb}"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.epub\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
; on a folder: converts every document in it
Root: HKA; Subkey: "Software\Classes\Directory\shell\{#Verb}"; ValueType: string; ValueName: ""; ValueData: "Convert documents in this folder to BRF with {#AppName}"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Directory\shell\{#Verb}\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" --convert ""%1"""; Tasks: contextmenu
; "Open with BRF Editor" on .brf and .brl (always)
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.brf\shell\BrfEditor.Open"; ValueType: string; ValueName: ""; ValueData: "Open with {#AppName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.brf\shell\BrfEditor.Open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.brl\shell\BrfEditor.Open"; ValueType: string; ValueName: ""; ValueData: "Open with {#AppName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.brl\shell\BrfEditor.Open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
; the program as a handler, and optionally the default for .brf / .brl
Root: HKA; Subkey: "Software\Classes\BrfEditor.brf"; ValueType: string; ValueName: ""; ValueData: "Braille file (BRF)"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\BrfEditor.brf\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
Root: HKA; Subkey: "Software\Classes\.brf\OpenWithProgids"; ValueType: string; ValueName: "BrfEditor.brf"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.brl\OpenWithProgids"; ValueType: string; ValueName: "BrfEditor.brf"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.brf"; ValueType: string; ValueName: ""; ValueData: "BrfEditor.brf"; Tasks: openbrf; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.brl"; ValueType: string; ValueName: ""; ValueData: "BrfEditor.brf"; Tasks: openbrf; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
