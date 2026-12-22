from src.database.connection import db_manager
import sqlite3
from logger_setup import setup_logger

logger = setup_logger()

class EmployeeRepository:
    def get_employees(self):
        return db_manager.fetchall("SELECT * FROM empleados ORDER BY nombre;")

    def get_employee_by_id(self, employee_id):
        return db_manager.fetchone("SELECT * FROM empleados WHERE id_empleado = ?;", (employee_id,))

    def get_employee_by_device(self, device_id):
        return db_manager.fetchone("SELECT * FROM empleados WHERE deviceId = ?;", (device_id,))
        
    def add_employee(self, id, nombre, rol, fingerprint_id=None):
        return db_manager.execute(
            "INSERT INTO empleados (id_empleado, nombre, rol, fingerprint_id) VALUES (?, ?, ?, ?);", 
            (id, nombre, rol, fingerprint_id)
        )

    def update_employee(self, id_original, new_id, new_name, new_rol, fingerprint_id=None):
        return db_manager.execute(
            "UPDATE empleados SET id_empleado = ?, nombre = ?, rol = ?, fingerprint_id = ? WHERE id_empleado = ?;", 
            (new_id, new_name, new_rol, fingerprint_id, id_original)
        )
        
    def _tablas_dependientes(self):
        """Todas las tablas de la BD que apuntan a empleados (incluye tablas de versiones anteriores)."""
        deps = []
        tablas = db_manager.fetchall("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        for t in tablas:
            nombre = t['name']
            if nombre == 'empleados':
                continue
            for fk in db_manager.fetchall(f'PRAGMA foreign_key_list("{nombre}");'):
                if str(fk.get('table', '')).lower() == 'empleados':
                    deps.append((nombre, fk['from']))
        return deps

    def count_attendance_records(self, employee_id):
        """Cuenta todos los registros (asistencias y otros) que dependen del empleado."""
        total = 0
        for tabla, col in self._tablas_dependientes():
            row = db_manager.fetchone(f'SELECT COUNT(*) AS n FROM "{tabla}" WHERE "{col}" = ?;', (employee_id,))
            total += row['n'] if row else 0
        return total

    def delete_employee(self, employee_id, borrar_historial=False):
        """Borra al empleado. Si tiene registros dependientes, solo lo borra si borrar_historial=True
        (se eliminan esos registros en la misma transaccion). Si falla, el motivo queda en self.last_error."""
        self.last_error = None
        conn = db_manager.get_conn()
        try:
            cursor = conn.cursor()
            if borrar_historial:
                for tabla, col in self._tablas_dependientes():
                    cursor.execute(f'DELETE FROM "{tabla}" WHERE "{col}" = ?;', (employee_id,))
            cursor.execute("DELETE FROM empleados WHERE id_empleado = ?;", (employee_id,))
            borrados = cursor.rowcount
            conn.commit()
            if not borrados:
                self.last_error = f"No existe un empleado con ID '{employee_id}' en la base de datos."
                logger.warning(self.last_error)
                return None
            logger.info(f"Empleado {employee_id} eliminado (historial borrado: {borrar_historial}).")
            return borrados
        except sqlite3.IntegrityError as e:
            conn.rollback()
            self.last_error = f"El empleado tiene registros asociados que impiden borrarlo ({e})."
            logger.warning(f"No se puede borrar empleado {employee_id}: {e}")
            return None
        except Exception as e:
            conn.rollback()
            self.last_error = str(e)
            logger.error(f"Error eliminando empleado {employee_id}: {e}")
            return None

    def set_pin_mesero(self, employee_id, pin):
        """Guarda (o borra, con pin vacio) el PIN personal para la app de meseros."""
        pin = (pin or "").strip() or None
        return db_manager.execute("UPDATE empleados SET pin_mesero = ? WHERE id_empleado = ?;", (pin, employee_id))

    def verificar_pin_mesero(self, employee_id, pin):
        """Devuelve el empleado si el PIN coincide; None si no."""
        emp = self.get_employee_by_id(employee_id)
        if not emp or not emp.get('pin_mesero'):
            return None
        return emp if str(emp['pin_mesero']).strip() == str(pin or "").strip() else None

    def buscar_por_pin(self, pin):
        """Empleados que tienen ese PIN personal (deberia ser uno solo)."""
        pin = str(pin or "").strip()
        if not pin:
            return []
        return db_manager.fetchall("SELECT * FROM empleados WHERE TRIM(pin_mesero) = ?;", (pin,))

    @staticmethod
    def area_de_rol(rol):
        """A que pantalla de la app entra cada puesto: 'barra', 'cocina' o 'mesero'."""
        r = str(rol or "").lower()
        if any(p in r for p in ("michel", "barra", "bartender", "barman", "cantin", "bebida")):
            return "barra"
        if any(p in r for p in ("cocin", "chef", "cociner", "parrill", "freidor")):
            return "cocina"
        return "mesero"

    def area_por_pin(self, pin):
        """(empleado, area) del PIN personal, o (None, None). Si el PIN esta repetido, ('repetido', None)."""
        empleados = self.buscar_por_pin(pin)
        if len(empleados) > 1:
            return "repetido", None
        if not empleados:
            return None, None
        emp = empleados[0]
        return emp, self.area_de_rol(emp.get("rol"))

    def pin_en_uso(self, pin, excluir_id=None):
        """Nombre del otro empleado que ya usa ese PIN, o None si esta libre."""
        for emp in self.buscar_por_pin(pin):
            if str(emp['id_empleado']) != str(excluir_id):
                return emp['nombre']
        return None

    def link_device_to_employee(self, employee_id, device_id):
        return db_manager.execute("UPDATE empleados SET deviceId = ? WHERE id_empleado = ?;", (device_id, employee_id))

    def link_fingerprint_to_employee(self, employee_id, fingerprint_id):
        try:
            db_manager.execute("UPDATE empleados SET fingerprint_id = NULL WHERE fingerprint_id = ?", (fingerprint_id,))
            return db_manager.execute("UPDATE empleados SET fingerprint_id = ? WHERE id_empleado = ?", (fingerprint_id, employee_id))
        except Exception as e:
            logger.error(f"Error vinculando huella: {e}")
            return False
            
    def get_employee_by_fingerprint(self, fingerprint_id):
        return db_manager.fetchone("SELECT * FROM empleados WHERE fingerprint_id = ?", (fingerprint_id,))

    def get_first_unlinked_employee(self):
        return db_manager.fetchone("SELECT * FROM empleados WHERE deviceId IS NULL OR deviceId = '' ORDER BY nombre LIMIT 1;")

employee_repo = EmployeeRepository()
