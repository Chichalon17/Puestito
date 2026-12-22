from flask import render_template, Blueprint, jsonify, request, current_app, send_from_directory
from logger_setup import setup_logger
from server.routes.kds import require_auth
from src.path_manager import get_persistent_path, get_asset_path
import os
import json

logger = setup_logger()
main_bp = Blueprint('main', __name__)

@main_bp.route('/api/update-fcm', methods=['POST'])
@require_auth
def update_fcm_endpoint():
    try:
        data = request.json
        emp_id = data.get('employee_id')
        token = data.get('fcm_token')
        recibe_alertas = data.get('recibe_alertas', True)
        if not emp_id or not token: return jsonify({"error": "Faltan datos"}), 400
        from src.database.connection import db_manager
        db_manager.execute("UPDATE empleados SET fcm_token = ?, recibe_alertas = ? WHERE id_empleado = ?;", (token, int(recibe_alertas), emp_id))
        return jsonify({"status": "success"}), 200
    except Exception as e:
        return jsonify({"error": "Error interno"}), 500

@main_bp.route('/shutdown', methods=['POST'])
@require_auth
def shutdown():
    return jsonify({"status": "shutdown_ignored_in_threading_mode"})

@main_bp.route('/configuracion', methods=['GET'])
@require_auth
def get_configuracion():
    try:
        config_path = get_persistent_path("config.json")
        with open(config_path, 'r') as f:
            return jsonify(json.load(f))
    except Exception:
        return jsonify({"error": "Error cargando config"}), 500

@main_bp.route('/images/<path:filename>')
def serve_image(filename):
    allowed_extensions = {'.png', '.jpg', '.jpeg', '.webp', '.ico'}
    ext = os.path.splitext(filename)[1].lower()
    if ext not in allowed_extensions: return jsonify({"error": "Forbidden"}), 403
    try:
        from src.path_manager import resolve_image_path
        directory, resolved_filename = resolve_image_path(filename)
        return send_from_directory(directory, resolved_filename)
    except FileNotFoundError:
        return jsonify({"error": "Image not found"}), 404

@main_bp.route('/menu', methods=['GET'])
@require_auth
def get_menu():
    try:
        from src.database.repositories.menu import menu_repo
        menu_data = menu_repo.get_menu_with_categories()
        menu_filtrado = {"categorias": []}
        for categoria_original in menu_data.get("categorias", []):
            items_disponibles = [item for item in categoria_original.get("items", []) if item.get("disponible", True)]
            if items_disponibles:
                nueva_categoria = categoria_original.copy()
                items_app_format = []
                for item in items_disponibles:
                    item_copy = item.copy()
                    item_copy['id'] = item_copy.pop('id_item', item_copy.get('id'))
                    items_app_format.append(item_copy)
                nueva_categoria["items"] = items_app_format
                menu_filtrado["categorias"].append(nueva_categoria)
        return jsonify(menu_filtrado)
    except Exception as e:
        return jsonify({"error": "No se pudo cargar el menu"}), 500

@main_bp.route('/employees', methods=['GET'])
@require_auth
def get_employees():
    try:
        from src.database.repositories.employees import employee_repo
        employees_full = employee_repo.get_employees() 
        if employees_full is None: return jsonify({"error": "No se pudo cargar la lista de empleados"}), 500
        employee_list = [{"id": emp.get("id_empleado"), "nombre": emp.get("nombre")} for emp in employees_full if emp.get("id_empleado") and emp.get("nombre")]
        return jsonify(employee_list)
    except Exception:
        return jsonify({"error": "Error interno"}), 500


# ---------------------------------------------------------------------------
# App de meseros: cada mesero se identifica con su nombre y su PIN personal
# ---------------------------------------------------------------------------
import time as _time
_intentos_pin = {}  # ip -> [marcas de tiempo de intentos fallidos]
_MAX_INTENTOS = 5
_VENTANA_SEG = 60


@main_bp.route('/meseros', methods=['GET'])
@require_auth
def listar_meseros():
    """Empleados que tienen PIN de mesero configurado (solo id y nombre)."""
    try:
        from src.database.repositories.employees import employee_repo
        empleados = employee_repo.get_employees() or []
        lista = [{"id": e.get("id_empleado"), "nombre": e.get("nombre")}
                 for e in empleados if e.get("id_empleado") and e.get("nombre") and e.get("pin_mesero")]
        return jsonify(lista)
    except Exception as e:
        logger.error(f"Error listando meseros: {e}")
        return jsonify({"error": "Error interno"}), 500


@main_bp.route('/mesero/login', methods=['POST'])
@require_auth
def login_mesero():
    ip = request.remote_addr or "?"
    ahora = _time.time()
    recientes = [t for t in _intentos_pin.get(ip, []) if ahora - t < _VENTANA_SEG]
    _intentos_pin[ip] = recientes
    if len(recientes) >= _MAX_INTENTOS:
        return jsonify({"ok": False, "error": "Demasiados intentos. Espera un minuto."}), 429

    data = request.get_json(silent=True) or {}
    employee_id = str(data.get("employee_id") or "").strip()
    pin = str(data.get("pin") or "").strip()
    if not employee_id or not pin:
        return jsonify({"ok": False, "error": "Faltan datos"}), 400

    from src.database.repositories.employees import employee_repo
    emp = employee_repo.verificar_pin_mesero(employee_id, pin)
    if not emp:
        _intentos_pin[ip].append(ahora)
        logger.warning(f"PIN de mesero incorrecto para {employee_id} desde {ip}")
        return jsonify({"ok": False, "error": "PIN incorrecto"}), 401

    _intentos_pin.pop(ip, None)
    logger.info(f"Mesero {emp['nombre']} ({employee_id}) inicio sesion desde {ip}")
    return jsonify({"ok": True, "id": emp["id_empleado"], "nombre": emp["nombre"]})


# ---------------------------------------------------------------------------
# App unica (meseros + cocina + barra): un solo PIN decide a donde entra.
# ---------------------------------------------------------------------------
def _limite_superado(ip, ahora):
    recientes = [t for t in _intentos_pin.get(ip, []) if ahora - t < _VENTANA_SEG]
    _intentos_pin[ip] = recientes
    return len(recientes) >= _MAX_INTENTOS


@main_bp.route('/app/login', methods=['POST'])
@require_auth
def login_app():
    ip = request.remote_addr or "?"
    ahora = _time.time()
    if _limite_superado(ip, ahora):
        return jsonify({"ok": False, "error": "Demasiados intentos. Espera un minuto."}), 429

    pin = str((request.get_json(silent=True) or {}).get("pin") or "").strip()
    if not pin:
        return jsonify({"ok": False, "error": "Escribe tu PIN"}), 400

    from src.database.repositories.employees import employee_repo
    emp, area = employee_repo.area_por_pin(pin)
    if emp == "repetido":
        return jsonify({"ok": False, "error": "Ese PIN lo tienen varios empleados. Cambialo en la PC (Empleados)."}), 409
    if not emp:
        _intentos_pin.setdefault(ip, []).append(ahora)
        logger.warning(f"App: PIN incorrecto desde {ip}")
        return jsonify({"ok": False, "error": "PIN incorrecto"}), 401

    # Cada quien entra a su area segun su puesto (rol) en Empleados.
    if area in ("cocina", "barra"):
        _intentos_pin.pop(ip, None)
        logger.info(f"App: {emp['nombre']} ({emp.get('rol')}) entro a {area} desde {ip}")
        return jsonify({"ok": True, "tipo": "kds", "destino": area,
                        "id": emp["id_empleado"], "nombre": emp["nombre"]})

    _intentos_pin.pop(ip, None)
    logger.info(f"Mesero {emp['nombre']} ({emp['id_empleado']}) inicio sesion desde {ip}")
    return jsonify({"ok": True, "tipo": "mesero", "id": emp["id_empleado"], "nombre": emp["nombre"]})


# ---------------------------------------------------------------------------
# Asistencia desde el navegador (iPhone o cualquier celular) con PIN personal.
# ---------------------------------------------------------------------------
@main_bp.route('/asistencia', methods=['GET'])
def asistencia_web():
    return render_template('asistencia.html')


@main_bp.route('/api/asistencia-web', methods=['POST'])
def marcar_asistencia_web():
    import datetime
    ip = request.remote_addr or "?"
    ahora = _time.time()
    if _limite_superado(ip, ahora):
        return jsonify({"ok": False, "error": "Demasiados intentos. Espera un minuto."}), 429

    data = request.get_json(silent=True) or {}
    pin = str(data.get("pin") or "").strip()
    confirmar = bool(data.get("confirmar"))
    from src.database.repositories.employees import employee_repo
    from src.services.attendance_service import attendance_service
    empleados = employee_repo.buscar_por_pin(pin)
    if len(empleados) > 1:
        return jsonify({"ok": False, "error": "Ese PIN lo tienen varios empleados. Pide que lo cambien en la PC."}), 409
    if not empleados:
        _intentos_pin.setdefault(ip, []).append(ahora)
        logger.warning(f"Asistencia web: PIN incorrecto desde {ip}")
        return jsonify({"ok": False, "error": "PIN incorrecto"}), 401
    _intentos_pin.pop(ip, None)

    emp = empleados[0]
    ultimo = attendance_service.get_last_attendance_event(emp["id_empleado"])
    tipo = "salida" if ultimo and ultimo["tipo"] == "entrada" else "entrada"

    # Primero se pregunta; se marca solo cuando la persona confirma.
    if not confirmar:
        ultimo_txt = None
        if ultimo:
            try:
                ts = datetime.datetime.fromisoformat(ultimo["timestamp"])
                ultimo_txt = f"{ultimo['tipo'].capitalize()} el {ts.strftime('%d/%m')} a las {ts.strftime('%I:%M %p').lower()}"
            except Exception:
                ultimo_txt = None
        return jsonify({"ok": True, "pregunta": True, "nombre": emp["nombre"], "tipo": tipo, "ultimo": ultimo_txt})

    if ultimo:
        try:
            dif = (datetime.datetime.now() - datetime.datetime.fromisoformat(ultimo["timestamp"])).total_seconds()
            if dif < 60:
                return jsonify({"ok": False, "error": "Ya marcaste hace menos de un minuto."}), 409
        except Exception:
            pass

    current_app.worker._registrar_evento(emp["id_empleado"], tipo)
    hora = datetime.datetime.now().strftime('%I:%M %p').lower()
    logger.info(f"Asistencia web: {tipo} de {emp['nombre']} desde {ip}")
    return jsonify({"ok": True, "nombre": emp["nombre"], "tipo": tipo, "hora": hora})
