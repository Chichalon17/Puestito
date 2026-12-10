import sys
import os
import traceback
import ctypes
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

def check_firewall_rule():
    comando = 'netsh advfirewall firewall show rule name="El Puestito Server"'
    resultado = subprocess.run(comando, shell=True, capture_output=True, text=True)
    return "El Puestito Server" in resultado.stdout

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def setup_firewall():
    if check_firewall_rule():
        return

    if is_admin():
        comando = 'netsh advfirewall firewall add rule name="El Puestito Server" dir=in action=allow protocol=TCP localport=5000 profile=private'
        subprocess.run(comando, shell=True, capture_output=True)
    else:
        # En el .exe, sys.argv[0] es el propio ejecutable: no hay que pasarlo como argumento.
        args = sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv
        params = " ".join(f'"{a}"' for a in args)
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        sys.exit()

try:
    setup_firewall()
    
    from PyQt6.QtWidgets import QApplication
    from path_manager import get_asset_path
    from PyQt6.QtGui import QIcon
    from main_window import MainWindow

    if __name__ == "__main__":
        app = QApplication(sys.argv)
        icono_path = get_asset_path("logo.ico")
        app.setWindowIcon(QIcon(icono_path))
        window = MainWindow()
        window.show()
        sys.exit(app.exec())

except Exception:
    # Como administrador, la carpeta actual puede ser C:\Windows\System32 (sin permiso de escritura).
    # Guardamos el error en %APPDATA%\ElPuestito para poder encontrarlo siempre.
    error_dir = os.path.join(os.getenv('APPDATA') or os.path.expanduser('~'), 'ElPuestito')
    try:
        os.makedirs(error_dir, exist_ok=True)
    except Exception:
        error_dir = os.path.expanduser('~')
    error_path = os.path.join(error_dir, "ERROR_CRITICO.txt")
    with open(error_path, "w", encoding="utf-8") as f:
        traceback.print_exc(file=f)
    try:
        ctypes.windll.user32.MessageBoxW(
            None,
            f"El Puestito no pudo iniciar.\n\nEl detalle del error se guardó en:\n{error_path}",
            "El Puestito - Error", 0x10)
    except Exception:
        pass