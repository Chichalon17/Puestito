import logging
import datetime
import os
import sys
import ctypes

logger = logging.getLogger(__name__)

def _load_local_libusb():
    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        try:
            from path_manager import get_base_dir
            base_path = get_base_dir()
        except Exception:
            base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    
    possible_paths = [
        os.path.join(base_path, "libusb-1.0.dll"),
        os.path.join(os.getcwd(), "libusb-1.0.dll"),
    ]
    
    dll_path = None
    for p in possible_paths:
        if os.path.exists(p):
            dll_path = p
            break
            
    if dll_path:
        try:
            dll_dir = os.path.dirname(dll_path)
            if os.name == 'nt' and sys.version_info >= (3, 8):
                os.add_dll_directory(dll_dir)
            ctypes.CDLL(dll_path)
            import usb.backend.libusb1
            return usb.backend.libusb1.get_backend(find_library=lambda x: dll_path)
        except Exception as e:
            logger.error(f"Error cargando libusb: {e}")
    return None

class PrinterService:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.printer = None
        self.last_error = None
        self._backend = None
        self._backend_cargado = False

    @property
    def custom_backend(self):
        # libusb se carga la primera vez que se usa la impresora, no al abrir el programa
        if not self._backend_cargado:
            self._backend = _load_local_libusb()
            self._backend_cargado = True
        return self._backend

    def _cerrar(self):
        """Libera la impresora. Antes la conexion USB quedaba abierta despues del primer
        ticket y los siguientes fallaban con 'Access denied' (la impresora seguia ocupada)."""
        if self.printer is not None:
            try:
                self.printer.close()
            except Exception as e:
                logger.warning(f"No se pudo cerrar la conexion con la impresora: {e}")
        self.printer = None

    def invalidate_cache(self):
        logger.info("Invalidando conexion activa con la impresora por cambio de configuracion")
        self._cerrar()

    def _ajustes(self):
        """Ajustes de la impresora. Antes se leian del nivel principal de config.json, pero la
        pantalla de Impresora los guarda dentro de 'printer_settings': por eso siempre se
        intentaba conectar a una impresora USB fija y nunca a la elegida."""
        config = self.config_manager.get_config() or {}
        ajustes = dict(config)  # compatibilidad con configuraciones viejas
        ajustes.update(config.get("printer_settings", {}) or {})
        return ajustes

    def _interfaz(self):
        return str(self._ajustes().get("printer_interface", "WINDOWS")).upper()

    def _terminar_trabajo(self):
        """Se cierra la conexion despues de cada ticket o apertura de cajon:
        - Windows: el ticket se envia a la impresora al cerrar el trabajo.
        - USB / red: libera la impresora para el siguiente ticket."""
        self._cerrar()

    def connect(self):
        config = self._ajustes()
        interface_type = str(config.get("printer_interface", "WINDOWS")).upper()
        self.last_error = None
        
        try:
            from escpos.printer import Usb, Network, Dummy  # carga diferida (acelera el arranque)
            if interface_type == "WINDOWS":
                # Imprime con el controlador de Windows (Impresoras y escaneres): no necesita
                # Zadig ni ningun programa extra. Se envian los mismos comandos ESC/POS en modo RAW.
                from escpos.printer import Win32Raw
                nombre = (config.get("windows_printer_name") or "").strip()
                self.printer = Win32Raw(nombre)
                self.printer.open(job_name="El Puestito")
            elif interface_type == "USB":
                vendor_id = int(config.get("usb_vendor_id", "0x04b8"), 16)
                product_id = int(config.get("usb_product_id", "0x0202"), 16)
                
                if self.custom_backend:
                    self.printer = Usb(vendor_id, product_id, usb_args={'backend': self.custom_backend})
                else:
                    self.printer = Usb(vendor_id, product_id)
            elif interface_type == "WIFI":
                ip_address = config.get("printer_ip", "192.168.1.100")
                self.printer = Network(ip_address)
            elif interface_type == "DUMMY":
                self.printer = Dummy()
            return True
        except Exception as e:
            logger.error("Fallo al conectar con impresora: %s", str(e))
            self.last_error = str(e) or type(e).__name__
            self.printer = None
            return False

    def _align_line(self, left_str, right_str, total_length=32):
        spaces = total_length - len(left_str) - len(right_str)
        if spaces < 1:
            spaces = 1
        return f"{left_str}{' ' * spaces}{right_str}"

    def print_receipt(self, order_data, is_proforma=False):
        if not self.printer and not self.connect():
            return False

        from src.services.ticket_layout import construir_ticket
        from src.services.ticket_layout import ancho_papel, margen_izquierdo
        ajustes = self._ajustes()
        W = ancho_papel(ajustes)
        margen = margen_izquierdo(ajustes)
        try:
            for linea in construir_ticket(order_data, ajustes, is_proforma):
                if "barcode" in linea:
                    self._imprimir_codigo(linea["barcode"])
                    continue
                grande = bool(linea.get("g"))
                texto = linea["t"]
                align = linea.get("a", "left")
                if margen > 0:
                    # La alineacion se hace aqui con espacios para correr todo el ticket a la derecha
                    ancho = W // 2 if grande else W
                    if align == "center":
                        texto = texto.center(ancho).rstrip()
                    elif align == "right":
                        texto = texto.rjust(ancho)
                    texto = " " * (margen // 2 if grande else margen) + texto
                    align = "left"
                self.printer.set(align=align, bold=bool(linea.get("b")),
                                 double_width=grande, double_height=grande, normal_textsize=not grande)
                self.printer.text(texto + "\n")
            self.printer.set(align="left", bold=False, normal_textsize=True)
            self.printer.text("\n")
            self.printer.cut()
            self._terminar_trabajo()
            return True
        except Exception as e:
            logger.error("Fallo al imprimir ticket: %s", str(e))
            self.last_error = str(e) or type(e).__name__
            self._cerrar()
            return False

    def _imprimir_codigo(self, codigo):
        """Codigo de barras con el ID de venta; si la impresora no lo soporta, solo el texto."""
        self.printer.set(align="center", bold=False, normal_textsize=True)
        self.printer.text("\n")
        try:
            self.printer.barcode(codigo.upper(), "CODE39", height=60, width=2, pos="BELOW",
                                 align_ct=True, check=False)
        except Exception as e:
            logger.warning(f"La impresora no imprimio el codigo de barras: {e}")
            self.printer.text(codigo + "\n")

    def open_cash_drawer(self):
        if not self.printer and not self.connect():
            return False
            
        try:
            self.printer.cashdraw(2)
            self._terminar_trabajo()
            return True
        except Exception as e:
            logger.error("Fallo al abrir cajon: %s", str(e))
            self.last_error = str(e) or type(e).__name__
            self._cerrar()
            return False


def impresoras_windows():
    """Nombres de las impresoras instaladas en Windows y la predeterminada."""
    try:
        import win32print
        nombres = [p[2] for p in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
        try:
            predeterminada = win32print.GetDefaultPrinter()
        except Exception:
            predeterminada = ""
        return nombres, predeterminada
    except Exception as e:
        logger.warning(f"No se pudieron listar las impresoras de Windows: {e}")
        return [], ""
