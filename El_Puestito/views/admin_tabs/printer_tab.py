import os
import sys
import ctypes
import datetime
import usb.core
import usb.backend.libusb1
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QTextEdit, QCheckBox, QPushButton, QMessageBox, 
    QGroupBox, QFormLayout, QTabWidget, QSpinBox, QComboBox, QLineEdit, QStackedWidget
)
from PyQt6.QtCore import Qt
from logger_setup import setup_logger

logger = setup_logger()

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
            return usb.backend.libusb1.get_backend(find_library=lambda x: dll_path)
        except Exception as e:
            logger.error(str(e))
    return None

class PrinterTab(QWidget):
    def __init__(self, app_controller, config, parent=None):
        super().__init__(parent)
        self.app_controller = app_controller
        self.config = config
        self.custom_backend = (
            getattr(self.app_controller.printer_service, 'custom_backend', None) 
            or _load_local_libusb()
        )
        self.setup_ui()
        self.load_settings()
        self.update_preview()

    def setup_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(20)
        
        settings_group = QGroupBox("Configuracion de Impresion")
        settings_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #3d3d3d; border-radius: 8px; margin-top: 10px; padding: 15px; } QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }")
        
        settings_layout = QFormLayout()
        settings_layout.setSpacing(15)
        
        self.combo_interface = QComboBox()
        self.combo_interface.addItems([
            "WINDOWS (Impresora instalada - recomendado)",
            "USB (Directo, requiere controlador WinUSB)",
            "WIFI (Red)",
            "DUMMY (Sin impresora)",
        ])
        self.combo_interface.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        self.combo_interface.currentTextChanged.connect(self.toggle_interface_settings)

        self.usb_widget = QWidget()
        usb_layout = QHBoxLayout(self.usb_widget)
        usb_layout.setContentsMargins(0, 0, 0, 0)
        
        self.combo_usb_printers = QComboBox()
        self.combo_usb_printers.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        self.combo_usb_printers.setMinimumWidth(200)
        
        self.btn_scan = QPushButton("Escanear")
        self.btn_scan.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold; padding: 5px 10px; border-radius: 4px;")
        self.btn_scan.clicked.connect(self.scan_usb_printers)
        
        usb_layout.addWidget(self.combo_usb_printers, 1)
        usb_layout.addWidget(self.btn_scan)

        # Impresoras instaladas en Windows (no requiere Zadig ni programas extra)
        self.windows_widget = QWidget()
        win_layout = QHBoxLayout(self.windows_widget)
        win_layout.setContentsMargins(0, 0, 0, 0)
        self.combo_windows_printers = QComboBox()
        self.combo_windows_printers.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        self.combo_windows_printers.setMinimumWidth(200)
        self.btn_scan_windows = QPushButton("Actualizar")
        self.btn_scan_windows.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold; padding: 5px 10px; border-radius: 4px;")
        self.btn_scan_windows.clicked.connect(lambda: self.cargar_impresoras_windows())
        win_layout.addWidget(self.combo_windows_printers, 1)
        win_layout.addWidget(self.btn_scan_windows)

        self.wifi_widget = QWidget()
        wifi_layout = QHBoxLayout(self.wifi_widget)
        wifi_layout.setContentsMargins(0, 0, 0, 0)
        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText("Ej. 192.168.1.100")
        self.ip_input.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        wifi_layout.addWidget(self.ip_input)

        self.interface_stack = QStackedWidget()
        self.interface_stack.addWidget(self.usb_widget)
        self.interface_stack.addWidget(self.wifi_widget)
        self.interface_stack.addWidget(QWidget())
        self.interface_stack.addWidget(self.windows_widget)

        lbl_interface = QLabel("Tipo de Conexión:")
        lbl_interface.setStyleSheet("font-weight: bold;")
        lbl_device = QLabel("Dispositivo/IP:")
        lbl_device.setStyleSheet("font-weight: bold;")

        settings_layout.addRow(lbl_interface, self.combo_interface)
        settings_layout.addRow(lbl_device, self.interface_stack)

        self.combo_ancho = QComboBox()
        self.combo_ancho.addItem("58 mm (32 caracteres)", 32)
        self.combo_ancho.addItem("80 mm (48 caracteres)", 48)
        self.combo_ancho.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        self.combo_ancho.currentIndexChanged.connect(lambda *_: self.update_preview())
        lbl_ancho = QLabel("Ancho de papel:")
        lbl_ancho.setStyleSheet("font-weight: bold;")
        settings_layout.addRow(lbl_ancho, self.combo_ancho)

        self.spin_margen = QSpinBox()
        self.spin_margen.setRange(0, 20)
        self.spin_margen.setSuffix(" espacios")
        self.spin_margen.setToolTip("Si el ticket sale cortado del lado izquierdo, sube este numero hasta que se vea completo.")
        self.spin_margen.setStyleSheet("padding: 5px; background-color: #2b2b2b; color: white; border-radius: 4px;")
        lbl_margen = QLabel("Margen izquierdo:")
        lbl_margen.setStyleSheet("font-weight: bold;")
        settings_layout.addRow(lbl_margen, self.spin_margen)
        
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: #555;")
        settings_layout.addRow(line)

        self.header_input = QTextEdit()
        self.header_input.setFixedHeight(70)
        self.header_input.setStyleSheet("background-color: #2b2b2b; color: white; border: 1px solid #555; border-radius: 5px; padding: 5px;")
        self.header_input.textChanged.connect(self.update_preview)
        
        self.footer_input = QTextEdit()
        self.footer_input.setFixedHeight(70)
        self.footer_input.setStyleSheet("background-color: #2b2b2b; color: white; border: 1px solid #555; border-radius: 5px; padding: 5px;")
        self.footer_input.textChanged.connect(self.update_preview)
        
        self.chk_proforma = QCheckBox("Habilitar impresion de Proforma (Pre-cuenta)")
        self.chk_proforma.setStyleSheet("font-size: 13px;")
        self.chk_proforma.stateChanged.connect(self.update_preview)

        lbl_header = QLabel("Encabezado del Ticket:")
        lbl_header.setStyleSheet("font-weight: bold;")
        lbl_footer = QLabel("Pie de pagina:")
        lbl_footer.setStyleSheet("font-weight: bold;")

        settings_layout.addRow(lbl_header, self.header_input)
        settings_layout.addRow(lbl_footer, self.footer_input)
        settings_layout.addRow("", self.chk_proforma)
        
        self.chk_tip1 = QCheckBox("Sugerencia Propina 1")
        self.spin_tip1 = QSpinBox()
        self.spin_tip1.setRange(0, 100)
        self.spin_tip1.setSuffix("%")
        self.spin_tip1.setFixedWidth(70)
        self.chk_tip1.stateChanged.connect(self.update_preview)
        self.spin_tip1.valueChanged.connect(self.update_preview)
        
        self.chk_tip2 = QCheckBox("Sugerencia Propina 2")
        self.spin_tip2 = QSpinBox()
        self.spin_tip2.setRange(0, 100)
        self.spin_tip2.setSuffix("%")
        self.spin_tip2.setFixedWidth(70)
        self.chk_tip2.stateChanged.connect(self.update_preview)
        self.spin_tip2.valueChanged.connect(self.update_preview)

        self.chk_tip3 = QCheckBox("Sugerencia Propina 3")
        self.spin_tip3 = QSpinBox()
        self.spin_tip3.setRange(0, 100)
        self.spin_tip3.setSuffix("%")
        self.spin_tip3.setFixedWidth(70)
        self.chk_tip3.stateChanged.connect(self.update_preview)
        self.spin_tip3.valueChanged.connect(self.update_preview)

        tip1_layout = QHBoxLayout()
        tip1_layout.addWidget(self.chk_tip1)
        tip1_layout.addWidget(self.spin_tip1)
        tip1_layout.addStretch()

        tip2_layout = QHBoxLayout()
        tip2_layout.addWidget(self.chk_tip2)
        tip2_layout.addWidget(self.spin_tip2)
        tip2_layout.addStretch()

        tip3_layout = QHBoxLayout()
        tip3_layout.addWidget(self.chk_tip3)
        tip3_layout.addWidget(self.spin_tip3)
        tip3_layout.addStretch()

        lbl_propinas = QLabel("Opciones de Propina:")
        lbl_propinas.setStyleSheet("font-weight: bold;")

        settings_layout.addRow(lbl_propinas, tip1_layout)
        settings_layout.addRow("", tip2_layout)
        settings_layout.addRow("", tip3_layout)
        
        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton("Guardar Configuracion")
        self.btn_save.setFixedHeight(45)
        self.btn_save.setStyleSheet("QPushButton { background-color: #f76606; color: white; font-weight: bold; font-size: 14px; border-radius: 8px; } QPushButton:hover { background-color: #ff7b24; } QPushButton:pressed { background-color: #d65500; }")
        self.btn_save.clicked.connect(lambda: self.save_settings())

        self.btn_test = QPushButton("Imprimir Prueba")
        self.btn_test.setFixedHeight(45)
        self.btn_test.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-weight: bold; font-size: 14px; border-radius: 8px; } QPushButton:hover { background-color: #45a049; }")
        self.btn_test.clicked.connect(self.print_test_ticket)

        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_test)
        
        layout_v_settings = QVBoxLayout()
        layout_v_settings.addLayout(settings_layout)
        layout_v_settings.addStretch()
        layout_v_settings.addLayout(btn_layout)
        settings_group.setLayout(layout_v_settings)
        
        preview_group = QGroupBox("Visor de Tickets")
        preview_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #3d3d3d; border-radius: 8px; margin-top: 10px; padding: 15px; } QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }")
        preview_layout = QVBoxLayout(preview_group)
        
        self.preview_tabs = QTabWidget()
        self.preview_tabs.setStyleSheet("QTabWidget::pane { border: 1px solid #3d3d3d; border-radius: 5px; background-color: #1e1e24; } QTabBar::tab { background: #2b2b2b; color: #aaa; padding: 8px 20px; border-top-left-radius: 4px; border-top-right-radius: 4px; } QTabBar::tab:selected { background: #3d3d3d; color: white; font-weight: bold; }")
        
        proforma_tab = QWidget()
        proforma_layout = QVBoxLayout(proforma_tab)
        proforma_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_proforma = QTextEdit()
        self.preview_proforma.setReadOnly(True)
        self.preview_proforma.setFixedSize(320, 450)
        self.preview_proforma.setStyleSheet("background-color: #ffffff; color: #000000; font-family: 'Courier New', Courier, monospace; font-size: 13px; padding: 15px; border: none; border-radius: 0px;")
        proforma_layout.addWidget(self.preview_proforma)
        
        final_tab = QWidget()
        final_layout = QVBoxLayout(final_tab)
        final_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_final = QTextEdit()
        self.preview_final.setReadOnly(True)
        self.preview_final.setFixedSize(320, 450)
        self.preview_final.setStyleSheet("background-color: #ffffff; color: #000000; font-family: 'Courier New', Courier, monospace; font-size: 13px; padding: 15px; border: none; border-radius: 0px;")
        final_layout.addWidget(self.preview_final)
        
        self.preview_tabs.addTab(proforma_tab, "Proforma (Pre-cuenta)")
        self.preview_tabs.addTab(final_tab, "Ticket Final (Pagado)")
        
        preview_layout.addWidget(self.preview_tabs)
        
        main_layout.addWidget(settings_group, 45)
        main_layout.addWidget(preview_group, 55)

    def cargar_impresoras_windows(self, seleccionar=None):
        from src.services.printer_service import impresoras_windows
        actual = seleccionar if seleccionar is not None else self.combo_windows_printers.currentData()
        self.combo_windows_printers.clear()
        nombres, predeterminada = impresoras_windows()
        if not nombres:
            self.combo_windows_printers.addItem("No se encontraron impresoras instaladas", "")
            return
        for nombre in nombres:
            etiqueta = f"{nombre}  (predeterminada)" if nombre == predeterminada else nombre
            self.combo_windows_printers.addItem(etiqueta, nombre)
        objetivo = actual or predeterminada
        idx = self.combo_windows_printers.findData(objetivo)
        if idx >= 0:
            self.combo_windows_printers.setCurrentIndex(idx)

    def toggle_interface_settings(self, interface_type):
        interface_type = (interface_type or "").split()[0] if interface_type else ""
        if interface_type == "WINDOWS":
            self.interface_stack.setCurrentIndex(3)
            if self.combo_windows_printers.count() == 0:
                self.cargar_impresoras_windows()
            return
        if interface_type == "USB":
            self.interface_stack.setCurrentIndex(0)
        elif interface_type == "WIFI":
            self.interface_stack.setCurrentIndex(1)
        else:
            self.interface_stack.setCurrentIndex(2)

    def scan_usb_printers(self):
        self.combo_usb_printers.clear()
        self.btn_scan.setText("Buscando...")
        self.btn_scan.setEnabled(False)
        
        try:
            devices = list(usb.core.find(find_all=True, backend=self.custom_backend))
            found_count = 0
            
            for dev in devices:
                es_impresora = False
                if dev.bDeviceClass == 7:
                    es_impresora = True
                else:
                    try:
                        for cfg in dev:
                            for intf in cfg:
                                if intf.bInterfaceClass == 7:
                                    es_impresora = True
                                    break
                            if es_impresora: break
                    except: pass
                
                if es_impresora:
                    vid_hex = hex(dev.idVendor)
                    pid_hex = hex(dev.idProduct)
                    self.combo_usb_printers.addItem(f"Impresora USB (VID:{vid_hex} PID:{pid_hex})", (vid_hex, pid_hex))
                    found_count += 1
                    
            if found_count == 0:
                self.combo_usb_printers.addItem("Ninguna impresora detectada", None)
        except Exception as e:
            logger.error(str(e))
            self.combo_usb_printers.addItem("Error al escanear puertos", None)
            
        self.btn_scan.setText("Escanear")
        self.btn_scan.setEnabled(True)

    def load_settings(self):
        printer_conf = self.config.get("printer_settings", {})
        
        interface = str(printer_conf.get("printer_interface", "WINDOWS")).upper()
        for i in range(self.combo_interface.count()):
            if self.combo_interface.itemText(i).split()[0] == interface:
                self.combo_interface.setCurrentIndex(i)
                break
        self.cargar_impresoras_windows(printer_conf.get("windows_printer_name", ""))
        self.toggle_interface_settings(self.combo_interface.currentText())
        
        vid = printer_conf.get("usb_vendor_id", "0x04b8")
        pid = printer_conf.get("usb_product_id", "0x0202")
        self.combo_usb_printers.addItem(f"Impresora Guardada (VID:{vid} PID:{pid})", (vid, pid))
        
        self.ip_input.setText(printer_conf.get("printer_ip", "192.168.1.100"))
        
        from src.services.ticket_layout import encabezado, pie
        self.header_input.setText(encabezado(printer_conf))
        self.footer_input.setText(pie(printer_conf))
        idx = self.combo_ancho.findData(48 if int(printer_conf.get("ancho_papel", 32) or 32) >= 48 else 32)
        self.combo_ancho.setCurrentIndex(max(0, idx))
        try:
            self.spin_margen.setValue(int(printer_conf.get("margen_izquierdo", 0) or 0))
        except (TypeError, ValueError):
            self.spin_margen.setValue(0)
        self.chk_proforma.setChecked(printer_conf.get("enable_proforma", True))
        
        self.chk_tip1.setChecked(printer_conf.get("tip1_enabled", True))
        self.spin_tip1.setValue(printer_conf.get("tip1_percent", 10))
        
        self.chk_tip2.setChecked(printer_conf.get("tip2_enabled", True))
        self.spin_tip2.setValue(printer_conf.get("tip2_percent", 15))
        
        self.chk_tip3.setChecked(printer_conf.get("tip3_enabled", False))
        self.spin_tip3.setValue(printer_conf.get("tip3_percent", 20))

    def _align_line(self, left_str, right_str, total_length=32):
        spaces = total_length - len(left_str) - len(right_str)
        if spaces < 1:
            spaces = 1
        return f"{left_str}{' ' * spaces}{right_str}"

    def _ajustes_actuales(self):
        return {
            "header": self.header_input.toPlainText(),
            "footer": self.footer_input.toPlainText(),
            "ancho_papel": self.combo_ancho.currentData() if hasattr(self, "combo_ancho") else 32,
            "tip1_enabled": self.chk_tip1.isChecked(), "tip1_percent": self.spin_tip1.value(),
            "tip2_enabled": self.chk_tip2.isChecked(), "tip2_percent": self.spin_tip2.value(),
            "tip3_enabled": self.chk_tip3.isChecked(), "tip3_percent": self.spin_tip3.value(),
        }

    def _html_ticket(self, lineas, ancho):
        import html
        partes = []
        for l in lineas:
            if "barcode" in l:
                partes.append("<div style='text-align:center; font-size:22px; letter-spacing:-2px;'>"
                              "▌▌ ▌▌▌ ▌ ▌▌▌▌ ▌▌ ▌▌▌ ▌ ▌▌</div>")
                partes.append(f"<div style='text-align:center;'>{html.escape(l['barcode'])}</div>")
                continue
            alinear = {"center": "center", "right": "right"}.get(l.get("a"), "left")
            estilo = f"text-align:{alinear}; white-space:pre;"
            if l.get("b"):
                estilo += " font-weight:bold;"
            if l.get("g"):
                estilo += " font-size:19px;"
            texto = html.escape(l["t"]) if l["t"] else "&nbsp;"
            partes.append(f"<div style='{estilo}'>{texto}</div>")
        return ("<div style=\"font-family:'Courier New',monospace; font-size:12px; color:#000;\">"
                + "".join(partes) + "</div>")

    def update_preview(self):
        if not hasattr(self, "preview_final"):
            return
        from src.services.ticket_layout import construir_ticket
        ajustes = self._ajustes_actuales()
        ancho = 48 if ajustes["ancho_papel"] == 48 else 32
        ejemplo = {
            "id_venta": 9436, "mesa_key": "4", "meseros": ["Rossmery J"], "total": 1125.0,
            "metodo_pago": "efectivo", "recibido": 1200.0,
            "items": [
                {"nombre": "Nacho pijudo", "cantidad": 1, "precio_unitario": 210.0},
                {"nombre": "Salchipapa con flow", "cantidad": 1, "precio_unitario": 200.0},
                {"nombre": "Alitas de 16", "cantidad": 1, "precio_unitario": 715.0},
            ],
        }
        ancho_px = 330 if ancho == 32 else 450
        for vista, proforma in ((self.preview_proforma, True), (self.preview_final, False)):
            vista.setFixedSize(ancho_px, 560)
            vista.setHtml(self._html_ticket(construir_ticket(ejemplo, ajustes, proforma), ancho))

    def save_settings(self, mostrar_mensaje=True):
        if "printer_settings" not in self.config:
            self.config["printer_settings"] = {}
            
        interface = self.combo_interface.currentText().split()[0]
        self.config["printer_settings"]["printer_interface"] = interface
        
        if interface == "USB":
            data = self.combo_usb_printers.currentData()
            if data:
                self.config["printer_settings"]["usb_vendor_id"] = data[0]
                self.config["printer_settings"]["usb_product_id"] = data[1]
                
        elif interface == "WIFI":
            self.config["printer_settings"]["printer_ip"] = self.ip_input.text()

        elif interface == "WINDOWS":
            self.config["printer_settings"]["windows_printer_name"] = self.combo_windows_printers.currentData() or ""
            
        self.config["printer_settings"]["header"] = self.header_input.toPlainText()
        self.config["printer_settings"]["ancho_papel"] = self.combo_ancho.currentData()
        self.config["printer_settings"]["margen_izquierdo"] = self.spin_margen.value()
        self.config["printer_settings"]["footer"] = self.footer_input.toPlainText()
        self.config["printer_settings"]["enable_proforma"] = self.chk_proforma.isChecked()
        
        self.config["printer_settings"]["tip1_enabled"] = self.chk_tip1.isChecked()
        self.config["printer_settings"]["tip1_percent"] = self.spin_tip1.value()
        
        self.config["printer_settings"]["tip2_enabled"] = self.chk_tip2.isChecked()
        self.config["printer_settings"]["tip2_percent"] = self.spin_tip2.value()
        
        self.config["printer_settings"]["tip3_enabled"] = self.chk_tip3.isChecked()
        self.config["printer_settings"]["tip3_percent"] = self.spin_tip3.value()
        
        self.app_controller.save_config_to_file(self.config)
        # Que la proxima impresion use la configuracion nueva
        try:
            self.app_controller.printer_service.invalidate_cache()
        except Exception:
            pass
        if mostrar_mensaje:
            QMessageBox.information(self, "Exito", "Configuracion de impresora guardada correctamente.")

    def print_test_ticket(self):
        self.save_settings(mostrar_mensaje=False)
        
        test_order = {
            "mesa_key": "Prueba",
            "total": 340.00,
            "items": [
                {"nombre": "Hamb. Sencilla", "cantidad": 1, "precio_unitario": 150.0},
                {"nombre": "Michelada", "nombre_cerveza": "Corona", "cantidad": 1, "precio_unitario": 190.0}
            ]
        }
        
        success = self.app_controller.printer_service.print_receipt(test_order, is_proforma=False)
        
        if success:
            QMessageBox.information(self, "Exito", "El ticket de prueba se envió correctamente a la impresora.")
        else:
            motivo = getattr(self.app_controller.printer_service, "last_error", None) or "Sin detalle"
            interfaz = self.combo_interface.currentText().split()[0]
            consejo = ("Revisa que la impresora esté encendida, conectada y que aparezca en "
                       "Windows → Configuración → Impresoras y escáneres." if interfaz == "WINDOWS" else
                       "Prueba el tipo de conexión WINDOWS (impresora instalada): no requiere programas extra.")
            QMessageBox.warning(self, "Error",
                                f"No se pudo imprimir el ticket.\n\nMotivo: {motivo}\n\n{consejo}")