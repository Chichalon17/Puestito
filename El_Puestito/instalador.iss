; Instalador de El Puestito (Inno Setup 6)
; Lo ejecuta compilar.bat automáticamente, o ábrelo con Inno Setup y pulsa Compile.

#define AppName "El Puestito"
#define AppVersion "1.0.0"
#define AppExe "El Puestito.exe"

[Setup]
AppId={{5A0B72F2-5AC9-4ED9-AE62-D7BE393B65B7}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=El Puestito
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=ElPuestito_Setup
SetupIconFile=Assets\logo.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "dist\El Puestito\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; Abre el puerto 5000 en el firewall (red privada) para la app de meseros y el KDS
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""El Puestito Server"" dir=in action=allow protocol=TCP localport=5000 profile=private"; Flags: runhidden; StatusMsg: "Configurando firewall..."
Filename: "{app}\{#AppExe}"; Description: "Abrir {#AppName}"; Flags: postinstall nowait skipifsilent shellexec

[UninstallRun]
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""El Puestito Server"""; Flags: runhidden; RunOnceId: "QuitarFirewall"

; Nota: los datos (base de datos, config, logs) viven en %APPDATA%\ElPuestito
; y NO se borran al desinstalar, para no perder ventas ni configuración.
