import sys
import os
import traceback
import ctypes
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

def _marca_firewall():
    base = os.path.join(os.getenv('APPDATA') or os.path.expanduser('~'), 'ElPuestito')
    return os.path.join(base, 'firewall_ok')

def _netsh(args):
    # Sin consola visible y sin pasar por cmd.exe (mas rapido)
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    return subprocess.run(['netsh', 'advfirewall', 'firewall'] + args,
                          capture_output=True, text=True, creationflags=flags)

def check_firewall_rule():
    resultado = _netsh(['show', 'rule', 'name=El Puestito Server'])
    return "El Puestito Server" in (resultado.stdout or "")

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def setup_firewall():
    # La regla del puerto 5000 solo hay que comprobarla una vez (el instalador ya la crea).
    # Antes se ejecutaba netsh en CADA arranque, lo que hacia lento abrir el programa.
    marca = _marca_firewall()
    if os.path.exists(marca):
        return

    if not check_firewall_rule():
        if is_admin():
            _netsh(['add', 'rule', 'name=El Puestito Server', 'dir=in', 'action=allow',
                    'protocol=TCP', 'localport=5000', 'profile=private'])
        else:
            # En el .exe, sys.argv[0] es el propio ejecutable: no hay que pasarlo como argumento.
            args = sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv
            params = " ".join(f'"{a}"' for a in args)
            ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
            sys.exit()

    if check_firewall_rule():
        try:
            os.makedirs(os.path.dirname(marca), exist_ok=True)
            with open(marca, 'w') as f:
                f.write('ok')
        except Exception:
            pass

try:
    setup_firewall()
    
    from PyQt6.QtWidgets import QApplication
    from path_manager import get_asset_path
    from PyQt6.QtGui import QIcon
    from main_window import MainWindow

    if __name__ == "__main__":
        app = QApplication(sys.argv)

        # Si algun boton falla, se muestra el error y el programa sigue abierto
        # (sin esto PyQt cierra todo el programa de golpe).
        def _error_no_controlado(tipo, valor, tb):
            import traceback
            texto = "".join(traceback.format_exception(tipo, valor, tb))
            try:
                from logger_setup import setup_logger
                setup_logger().error("Error no controlado:\n" + texto)
            except Exception:
                pass
            try:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.warning(None, "El Puestito",
                                    f"Ocurrió un error, pero el programa sigue abierto.\n\n{valor}")
            except Exception:
                pass

        sys.excepthook = _error_no_controlado
        icono_path = get_asset_path("logo.ico")
        app.setWindowIcon(QIcon(icono_path))
        ventanas = {}

        def abrir_principal():
            try:
                ventanas["main"] = MainWindow()
                ventanas["main"].show()
                ventanas["main"].raise_()
                ventanas["main"].activateWindow()
            finally:
                if ventanas.get("splash"):
                    ventanas["splash"].desvanecer()

        # Animacion del logo al abrir (como en CR TECH). Si falta, abre directo.
        try:
            from widgets.splash_intro import SplashIntro
            splash = SplashIntro(get_asset_path("intro"))
            usar_intro = splash.disponible and os.environ.get("PUESTITO_SIN_INTRO") != "1"
        except Exception:
            usar_intro = False
        if usar_intro:
            ventanas["splash"] = splash
            splash.terminado.connect(abrir_principal)
            splash.iniciar()
        else:
            abrir_principal()
        codigo = app.exec()
        # Cierre inmediato: el servidor web corre en un hilo que no se puede detener
        # desde aqui y antes hacia esperar al cerrar. Los datos ya se guardaron en closeEvent.
        try:
            import logging
            logging.shutdown()
        except Exception:
            pass
        os._exit(codigo)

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