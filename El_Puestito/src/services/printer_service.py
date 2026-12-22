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
            
        config = self.config_manager.get_config()
        printer_settings = config.get("printer_settings", {})
        header_text = printer_settings.get("header", "EL PUESTITO\nTicket de Venta")
        footer_text = printer_settings.get("footer", "Gracias por su compra!")
            
        try:
            self.printer.set(align='center', bold=True)
            for line in header_text.split('\n'):
                if line.strip():
                    self.printer.text(line.strip()[:32].center(32) + "\n")
            
            self.printer.set(align='center', bold=False)
            self.printer.text("-" * 32 + "\n")
            
            if is_proforma:
                self.printer.text("PROFORMA / PRE-CUENTA".center(32) + "\n")
            else:
                self.printer.text("TICKET DE VENTA PAGADO".center(32) + "\n")
                
            self.printer.text("-" * 32 + "\n")
            
            self.printer.set(align='left', bold=False)
            now = datetime.datetime.now()
            date_str = now.strftime("%d/%m/%Y %H:%M")
            self.printer.text(self._align_line("Fecha:", date_str) + "\n")
            self.printer.text("-" * 32 + "\n")
            
            mesa_key = str(order_data.get('mesa_key', ''))
            if mesa_key:
                self.printer.set(align='left', bold=True)
                if '-' in mesa_key:
                    parts = mesa_key.split('-')
                    mesa_base = parts[0]
                    nombre_subcuenta = "-".join(parts[1:])
                    self.printer.text(f"Mesa: {mesa_base}\n")
                    self.printer.text(f"Sub-cuenta: {nombre_subcuenta}\n")
                elif '+' in mesa_key:
                    self.printer.text(f"Mesa(s): {mesa_key}\n")
                    self.printer.text("Cuenta Principal\n")
                else:
                    self.printer.text(f"Mesa: {mesa_key}\n")
                    self.printer.text("Cuenta Principal\n")

                meseros = order_data.get('meseros') or []
                if meseros:
                    self.printer.set(align='left', bold=False)
                    self.printer.text(f"Atendio: {', '.join(meseros)}"[:64] + "\n")
                
                self.printer.text("-" * 32 + "\n")
                self.printer.set(align='left', bold=False)
            
            self.printer.set(align='left', bold=False)
            total = float(order_data.get('total', 0))
            
            for item in order_data.get("items", []):
                qty = item.get('qty', item.get('cantidad', 1))
                name_base = item.get('name', item.get('nombre', ''))
                
                if item.get('nombre_cerveza'):
                    name_base = f"{name_base} ({item['nombre_cerveza']})"
                
                name = name_base[:20]
                price = float(item.get('price', item.get('precio_unitario', 0)))
                subtotal_item = qty * price
                
                left_part = f"{qty}x {name}"
                right_part = f"C$ {subtotal_item:.2f}"
                self.printer.text(self._align_line(left_part, right_part) + "\n")
            
            self.printer.text("-" * 32 + "\n")
            
            if is_proforma:
                self.printer.text(self._align_line("SUBTOTAL:", f"C$ {total:.2f}") + "\n")
                
                tips_active = []
                if printer_settings.get("tip1_enabled", True): 
                    tips_active.append(printer_settings.get("tip1_percent", 10))
                if printer_settings.get("tip2_enabled", True): 
                    tips_active.append(printer_settings.get("tip2_percent", 15))
                if printer_settings.get("tip3_enabled", False): 
                    tips_active.append(printer_settings.get("tip3_percent", 20))
                
                if tips_active:
                    self.printer.text("\n")
                
                for tip_percent in tips_active:
                    tip_amt = total * (tip_percent / 100.0)
                    total_with_tip = total + tip_amt
                    self.printer.text(self._align_line(f"PROPINA SUGERIDA ({tip_percent}%):", f"C$ {tip_amt:.2f}") + "\n")
                    self.printer.text(self._align_line(f"TOTAL CON {tip_percent}%:", f"C$ {total_with_tip:.2f}") + "\n")
                    self.printer.text("\n")
                    
                self.printer.text(self._align_line("TOTAL A PAGAR:", f"C$ {total:.2f}") + "\n")
            else:
                self.printer.text(self._align_line("TOTAL:", f"C$ {total:.2f}") + "\n")
                metodo = order_data.get('metodo_pago')
                if metodo:
                    self.printer.set(align='left', bold=False)
                    forma = "Tarjeta" if metodo == "tarjeta" else "Efectivo"
                    banco = order_data.get('banco')
                    if metodo == "tarjeta" and banco:
                        forma = f"Tarjeta - {banco}"
                    self.printer.text(f"Pago: {forma}"[:32] + "\n")
            
            self.printer.set(align='center', bold=False)
            self.printer.text("-" * 32 + "\n")
            for line in footer_text.split('\n'):
                if line.strip():
                    self.printer.text(line.strip()[:32].center(32) + "\n")
            
            self.printer.cut()
            self._terminar_trabajo()
            return True
        except Exception as e:
            logger.error("Fallo al imprimir ticket: %s", str(e))
            self.last_error = str(e) or type(e).__name__
            self._cerrar()
            return False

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
