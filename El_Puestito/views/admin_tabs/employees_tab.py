import os
import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QHeaderView, QTableWidgetItem, QDialog, QMessageBox, QLineEdit,
    QFormLayout, QComboBox, QProgressBar, QLabel
)
from PyQt6.QtCore import Qt, QTimer
from logger_setup import setup_logger

logger = setup_logger()
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class EmployeeFormDialog(QDialog):
    def __init__(self, parent=None, employee_data=None, available_roles=None, api_key=None, server_url=None):
        super().__init__(parent)
        self.setWindowTitle("Empleado")
        self.setModal(True)
        self.setMinimumWidth(350)
        self.available_roles = available_roles if available_roles else []
        self.employee_data = employee_data
        self.api_key = api_key
        self.server_url = server_url
        self.setup_ui()
        self.populate_data()
        self.validate_form()

    def setup_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #1e1e24; color: white; }
            QLabel { color: white; font-weight: bold; }
            QLineEdit, QComboBox { 
                padding: 6px; border-radius: 4px; background: #2b2b2b; color: white; border: 1px solid #555;
            }
            QPushButton {
                background-color: #ff9500; color: white; border-radius: 4px; padding: 6px; font-weight: bold;
            }
            QPushButton:hover { background-color: #e68a00; }
        """)
        
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.id_input = QLineEdit()
        self.id_input.textChanged.connect(self.validate_form)

        self.nombre_input = QLineEdit()
        self.nombre_input.textChanged.connect(self.validate_form)

        self.rol_combo = QComboBox()
        self.rol_combo.addItems(self.available_roles)

        self.fingerprint_input = QLineEdit()
        self.fingerprint_input.setPlaceholderText("Opcional")

        form_layout.addRow("ID:", self.id_input)
        form_layout.addRow("Nombre Completo:", self.nombre_input)
        form_layout.addRow("Rol:", self.rol_combo)
        form_layout.addRow("ID Huella:", self.fingerprint_input)

        # PIN personal para la app de meseros (4 digitos). Vacio = no puede usar la app.
        from PyQt6.QtGui import QRegularExpressionValidator
        from PyQt6.QtCore import QRegularExpression
        self.pin_mesero_input = QLineEdit()
        self.pin_mesero_input.setPlaceholderText("Opcional · 4 dígitos (app de meseros y asistencia)")
        self.pin_mesero_input.setMaxLength(4)
        self.pin_mesero_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_mesero_input.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,4}"), self))
        self.pin_mesero_input.textChanged.connect(self.validate_form)
        self.pin_mesero_input.setToolTip(
            "Con este PIN entra a la app y marca asistencia.\n"
            "El puesto decide qué se le abre: Michelero → barra, Cocina → cocina, los demás → mesas.")
        form_layout.addRow("PIN personal:", self.pin_mesero_input)
        ayuda_pin = QLabel("El puesto decide su área en la app: Michelero → barra · Cocina → cocina · los demás → mesas")
        ayuda_pin.setWordWrap(True)
        ayuda_pin.setStyleSheet("color: #9ca3af; font-size: 11px;")
        form_layout.addRow("", ayuda_pin)

        layout.addLayout(form_layout)

        self.warning_label = QLabel("Los campos ID y Nombre son obligatorios.")
        self.warning_label.setStyleSheet("color: #ff4c4c; font-size: 11px;")
        layout.addWidget(self.warning_label)

        buttons_layout = QHBoxLayout()
        self.btn_save = QPushButton("Guardar")
        self.btn_save.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setStyleSheet("background-color: #444; color: white;")
        self.btn_cancel.clicked.connect(self.reject)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.btn_save)
        buttons_layout.addWidget(self.btn_cancel)

        layout.addLayout(buttons_layout)

    def populate_data(self):
        if self.employee_data:
            self.id_input.setText(str(self.employee_data.get("id_empleado", "")))
            self.nombre_input.setText(str(self.employee_data.get("nombre", "")))
            rol = self.employee_data.get("rol", "")
            if rol in self.available_roles:
                self.rol_combo.setCurrentText(rol)
            huella = self.employee_data.get("fingerprint_id")
            self.fingerprint_input.setText("" if huella is None else str(huella))
            self.pin_mesero_input.setText(str(self.employee_data.get("pin_mesero") or ""))

    def validate_form(self):
        id_text = self.id_input.text().strip()
        nombre_text = self.nombre_input.text().strip()
        pin_text = self.pin_mesero_input.text().strip() if hasattr(self, "pin_mesero_input") else ""
        pin_ok = (pin_text == "" or len(pin_text) == 4)
        is_valid = bool(id_text) and bool(nombre_text) and pin_ok
        if hasattr(self, "pin_mesero_input"):
            self.pin_mesero_input.setStyleSheet(
                "padding: 6px; border-radius: 4px; background: #2b2b2b; color: white; border: 1px solid "
                + ("#555;" if pin_ok else "#ff4c4c;"))
        
        error_style = "padding: 6px; border-radius: 4px; background: #2b2b2b; color: white; border: 1px solid #ff4c4c;"
        normal_style = "padding: 6px; border-radius: 4px; background: #2b2b2b; color: white; border: 1px solid #555;"

        if not id_text:
            self.id_input.setStyleSheet(error_style)
        else:
            self.id_input.setStyleSheet(normal_style)

        if not nombre_text:
            self.nombre_input.setStyleSheet(error_style)
        else:
            self.nombre_input.setStyleSheet(normal_style)

        self.btn_save.setEnabled(is_valid)
        self.warning_label.setVisible(not is_valid)

    def get_data(self):
        return {
            "id": self.id_input.text().strip(),
            "nombre": self.nombre_input.text().strip(),
            "rol": self.rol_combo.currentText(),
            "fingerprint_id": self.fingerprint_input.text().strip() or None,
            "pin_mesero": self.pin_mesero_input.text().strip()
        }

class EmployeesTab(QWidget):
    def __init__(self, app_controller, config, parent=None):
        super().__init__(parent)
        self.app_controller = app_controller
        self.config = config
        self.employees_data = []
        
        self.setup_ui()
        self.refresh_employee_table()

    def _get_current_roles(self):
        roles = list(self.config.get("roles_pago", {}).keys())
        if not roles:
            roles = ["Mesero", "Cajera", "Jefe de Cocina", "Michelero"]
        return roles

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)

        controls_layout = QHBoxLayout()
        self.btn_add = QPushButton("Añadir Empleado")
        self.btn_add.setStyleSheet("background-color: #2e7d32; color: white; padding: 8px; border-radius: 4px; font-weight: bold;")
        
        self.btn_edit = QPushButton("Editar Empleado")
        self.btn_edit.setStyleSheet("background-color: #1976d2; color: white; padding: 8px; border-radius: 4px; font-weight: bold;")
        
        self.btn_delete = QPushButton("Eliminar Empleado")
        self.btn_delete.setStyleSheet("background-color: #c62828; color: white; padding: 8px; border-radius: 4px; font-weight: bold;")
        
        self.btn_format_sensor = QPushButton("Formatear Sensor")
        self.btn_format_sensor.setStyleSheet("background-color: #b71c1c; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
        self.btn_format_sensor.setFixedWidth(150)

        controls_layout.addWidget(self.btn_add)
        controls_layout.addWidget(self.btn_edit)
        controls_layout.addWidget(self.btn_delete)
        controls_layout.addStretch()
        controls_layout.addWidget(self.btn_format_sensor)
        layout.addLayout(controls_layout)

        self.employee_table = QTableWidget()
        self.employee_table.setColumnCount(3) 
        self.employee_table.setHorizontalHeaderLabels(["ID", "Nombre Completo", "Rol"]) 
        header = self.employee_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.employee_table.setColumnWidth(0, 150)
        self.employee_table.setColumnWidth(2, 200)
        
        self.employee_table.setAlternatingRowColors(True)
        self.employee_table.verticalHeader().setVisible(False)
        self.employee_table.setShowGrid(False)
        self.employee_table.setStyleSheet("""
            QTableWidget { background: #1e1e24; alternate-background-color: #2a2a33; color: white; border-radius: 5px; border: 1px solid #444; selection-background-color: #1976d2; selection-color: white; }
            QHeaderView::section { background-color: #2b2b2b; color: white; padding: 5px; border: none; font-weight: bold; }
            QTableWidget::item { padding: 5px; }
        """)
        layout.addWidget(self.employee_table)

        self.btn_add.clicked.connect(self.add_employee)
        self.btn_edit.clicked.connect(self.edit_employee)
        self.btn_delete.clicked.connect(self.delete_employee)
        self.btn_format_sensor.clicked.connect(self.formatear_sensor)

    def refresh_employee_table(self):
        self.employees_data = self.app_controller.get_todos_los_empleados()
        self.employee_table.setRowCount(0)
        self.employee_table.setRowCount(len(self.employees_data))
        for row, employee in enumerate(self.employees_data):
            id_item = QTableWidgetItem(employee.get("id_empleado"))
            name_item = QTableWidgetItem(employee.get("nombre"))
            rol_item = QTableWidgetItem(employee.get("rol", "No asignado"))
            
            id_item.setFlags(id_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            rol_item.setFlags(rol_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.employee_table.setItem(row, 0, id_item)
            self.employee_table.setItem(row, 1, name_item)
            self.employee_table.setItem(row, 2, rol_item)

    def add_employee(self):
        current_roles = self._get_current_roles()
        dialog = EmployeeFormDialog(self, available_roles=current_roles, api_key=self.app_controller.API_KEY, server_url=self.app_controller.SERVER_URL)
        if dialog.exec():
            data = dialog.get_data()
            if not data['id'] or not data['nombre']: return 
            
            if self.app_controller.data_manager.get_employee_by_id(data['id']):
                QMessageBox.warning(self, "Error", f"El ID '{data['id']}' ya existe.")
                return

            result = self.app_controller.agregar_empleado(data['id'], data['nombre'], data['rol'], data['fingerprint_id'])
            if result:
                self._guardar_pin_mesero(data['id'], data['pin_mesero'])
                self.refresh_employee_table()
            else:
                QMessageBox.critical(self, "Error", "No se pudo añadir el empleado.")

    def edit_employee(self):
        current_row = self.employee_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Selección", "Seleccione un empleado.")
            return
        
        original_id = self.employee_table.item(current_row, 0).text()
        original_employee = self.app_controller.data_manager.get_employee_by_id(original_id)
        current_roles = self._get_current_roles()
        
        dialog = EmployeeFormDialog(self, employee_data=original_employee, available_roles=current_roles, api_key=self.app_controller.API_KEY, server_url=self.app_controller.SERVER_URL)
        if dialog.exec():
            data = dialog.get_data()
            if data['id'] != original_id and self.app_controller.data_manager.get_employee_by_id(data['id']):
                QMessageBox.warning(self, "Error", f"El ID '{data['id']}' ya existe.")
                return

            self.app_controller.editar_empleado(original_id, data['id'], data['nombre'], data['rol'], data['fingerprint_id'])
            self._guardar_pin_mesero(data['id'], data['pin_mesero'])
            self.refresh_employee_table()

    def _guardar_pin_mesero(self, employee_id, pin):
        pin = (pin or "").strip()
        if pin:
            pines_kds = {}
            try:
                pines_kds = {str(v).strip(): k for k, v in
                             (self.app_controller.config.get("seguridad", {}).get("pines_acceso", {}) or {}).items()}
            except Exception:
                pass
            if pin in pines_kds:
                QMessageBox.warning(self, "PIN personal",
                                    f"El PIN {pin} ya es el PIN de {pines_kds[pin]}.\n"
                                    "El empleado se guardó, pero sin PIN. Edítalo y ponle otro.")
                return
            otro = self.app_controller.employee_repo.pin_en_uso(pin, excluir_id=employee_id)
            if otro:
                QMessageBox.warning(self, "PIN personal",
                                    f"Ese PIN ya lo tiene {otro}. Cada empleado necesita un PIN distinto.\n"
                                    "El empleado se guardó, pero sin cambiar el PIN. Edítalo y ponle otro.")
                return
        try:
            self.app_controller.employee_repo.set_pin_mesero(employee_id, pin)
        except Exception as e:
            logger.error(f"No se pudo guardar el PIN de mesero de {employee_id}: {e}")
            QMessageBox.warning(self, "PIN de mesero", f"El empleado se guardó, pero no su PIN de mesero:\n{e}")

    def delete_employee(self):
        current_row = self.employee_table.currentRow()
        if current_row < 0: return

        employee_id = self.employee_table.item(current_row, 0).text()
        employee_name = self.employee_table.item(current_row, 1).text()
        
        confirm = QMessageBox.question(self, "Confirmar", f"¿Eliminar a '{employee_name}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm != QMessageBox.StandardButton.Yes:
            return

        borrar_historial = False
        try:
            registros = self.app_controller.employee_repo.count_attendance_records(employee_id)
        except Exception as e:
            logger.warning(f"No se pudo contar el historial de {employee_id}: {e}")
            registros = 0
        if registros > 0:
            confirm2 = QMessageBox.warning(
                self, "Empleado con historial",
                f"'{employee_name}' tiene {registros} registros de asistencia.\n\n"
                "Para eliminarlo también se borrará ese historial y ya no aparecerá en la nómina "
                "de periodos anteriores. Esta acción no se puede deshacer.\n\n"
                "¿Eliminar al empleado y su historial?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if confirm2 != QMessageBox.StandardButton.Yes:
                return
            borrar_historial = True

        result = self.app_controller.eliminar_empleado(employee_id, borrar_historial)
        if not result:
            motivo = getattr(self.app_controller.employee_repo, "last_error", None) or "Error desconocido."
            QMessageBox.critical(self, "Error", f"No se pudo eliminar a '{employee_name}'.\n\nMotivo: {motivo}")
            return
        self.refresh_employee_table()

    def formatear_sensor(self):
        confirm = QMessageBox.warning(self, "PELIGRO", "¿Formatear sensor biométrico?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm == QMessageBox.StandardButton.Yes:
            self.app_controller.formatear_sensor_biometrico()
            QMessageBox.information(self, "Enviado", "La orden de formateo ha sido enviada al servidor de forma asíncrona.")