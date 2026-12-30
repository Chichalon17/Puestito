# -*- mode: python ; coding: utf-8 -*-
# Spec de PyInstaller para El Puestito.
# Uso (desde la carpeta El_Puestito):  python -m PyInstaller "El Puestito.spec" --noconfirm
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# La carpeta real se llama "Assets" (con mayúscula); el código usa get_asset_path -> "Assets".
datas = [
    ('Assets', 'Assets'),
    ('server/templates', 'server/templates'),
    ('server/static', 'server/static'),
]
datas += collect_data_files('escpos')

# Credenciales de Firebase (opcional). Si el archivo existe al compilar, se incluye.
# Si no, la app también lo busca junto al .exe y en %APPDATA%\ElPuestito.
if os.path.exists('firebase_credentials.json'):
    datas.append(('firebase_credentials.json', '.'))

hiddenimports = [
    'widgets.splash_intro',
    'engineio.async_drivers.threading',
    'usb.core',
    'usb.backend.libusb1',
    'firebase_admin',
    'google.auth',
    'simple_websocket',
    # Impresion por el controlador de Windows (sin Zadig)
    'win32print',
    'pywintypes',
]
hiddenimports += collect_submodules('engineio.async_drivers')
hiddenimports += collect_submodules('escpos')

a = Analysis(
    ['app.py'],
    pathex=['.', 'src', 'views', 'widgets'],
    binaries=[('libusb-1.0.dll', '.')],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Herramientas de pruebas: no hacen falta en el ejecutable y lo hacen más pesado.
    excludes=['pytest', 'pytest_flask', 'pytestqt', '_pytest', 'tests', 'tkinter'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='El Puestito',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX suele dañar las DLL de Qt y dispara antivirus
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,     # necesario para crear la regla de firewall del puerto 5000
    icon=['Assets\\logo.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='El Puestito',
)
