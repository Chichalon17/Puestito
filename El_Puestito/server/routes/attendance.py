from flask import Blueprint, jsonify, request, current_app
from logger_setup import setup_logger
from server.routes.kds import require_auth
from src.services.attendance_service import attendance_service
from src.database.repositories.employees import employee_repo

logger = setup_logger()
attendance_bp = Blueprint('attendance', __name__)

@attendance_bp.route('/registrar', methods=['POST'])
@require_auth
def registrar_asistencia_movil():
    try:
        worker = current_app.worker
        data = request.json
        if not data or 'employee_id' not in data or 'deviceId' not in data: return jsonify({"error": "Datos incompletos"}), 400
        employee_id = data['employee_id']
        device_id = data['deviceId']
        
        empleado = employee_repo.get_employee_by_id(employee_id)
        if not empleado: return jsonify({"error": "not_found"}), 404
        
        if not empleado.get("deviceId"):
            employee_repo.link_device_to_employee(employee_id, device_id)
            worker._registrar_evento(employee_id, "entrada")
            return jsonify({"status": "success", "message": "Dispositivo vinculado y entrada marcada"}), 201
        elif empleado.get("deviceId") != device_id:
            return jsonify({"error": "device_mismatch"}), 403
        
        import datetime
        last_event = attendance_service.get_last_attendance_event(employee_id)
        if last_event:
            last_ts = datetime.datetime.fromisoformat(last_event['timestamp'])
            now = datetime.datetime.now()
            diff = (now - last_ts).total_seconds()
            if diff < 3: return jsonify({"status": "ignored", "message": f"Espera {3 - int(diff)}s antes de marcar de nuevo."}), 200

        tipo = "salida" if last_event and last_event['tipo'] == 'entrada' else "entrada"
        worker._registrar_evento(employee_id, tipo)
        return jsonify({"status": "success", "message": f"{tipo.capitalize()} registrada"}), 200
    except Exception as e:
        logger.error(f"Error en registrar_asistencia_movil: {e}")
        return jsonify({"error": "Error interno del servidor"}), 500


# Marcas que el celular guardo mientras la PC estaba apagada.
@attendance_bp.route('/registrar-pendientes', methods=['POST'])
@require_auth
def registrar_pendientes():
    import datetime
    from src.database.repositories.attendance import attendance_repo
    try:
        worker = current_app.worker
        data = request.get_json(silent=True) or {}
        employee_id = data.get('employee_id')
        device_id = data.get('deviceId')
        marcas = data.get('marcas') or []
        if not employee_id or not device_id:
            return jsonify({"error": "Datos incompletos"}), 400

        empleado = employee_repo.get_employee_by_id(employee_id)
        if not empleado:
            return jsonify({"error": "not_found"}), 404
        if empleado.get("deviceId") and empleado.get("deviceId") != device_id:
            return jsonify({"error": "device_mismatch"}), 403

        ahora = datetime.datetime.now()
        # Si el reloj del celular esta adelantado o atrasado, se corrige con la hora de la PC.
        desfase = datetime.timedelta(0)
        try:
            hora_cel = datetime.datetime.fromisoformat(str(data.get('ahora_celular'))[:19])
            desfase = ahora - hora_cel
        except Exception:
            pass

        aceptadas, rechazadas = [], []
        validas = []
        for m in marcas:
            try:
                ts = datetime.datetime.fromisoformat(str(m['timestamp'])[:19]) + desfase
            except Exception:
                rechazadas.append(m.get('id'))
                continue
            if ts > ahora + datetime.timedelta(minutes=5) or ts < ahora - datetime.timedelta(days=3):
                logger.warning(f"Marca sin conexion fuera de rango para {employee_id}: {ts}")
                rechazadas.append(m.get('id'))
                continue
            validas.append((ts, m.get('id')))

        for ts, id_local in sorted(validas):
            ts_txt = ts.isoformat(timespec='seconds')
            cerca_desde = (ts - datetime.timedelta(seconds=60)).isoformat(timespec='seconds')
            cerca_hasta = (ts + datetime.timedelta(seconds=60)).isoformat(timespec='seconds')
            if attendance_repo.hay_marca_cerca(employee_id, cerca_desde, cerca_hasta):
                aceptadas.append(id_local)  # ya estaba (envio repetido)
                continue
            previa = attendance_repo.get_last_event_before(employee_id, ts_txt)
            tipo = "salida" if previa and previa['tipo'] == 'entrada' else "entrada"
            attendance_repo.add_attendance_event(employee_id, tipo, ts_txt, sin_conexion=True)
            logger.info(f"Marca sin conexion: {tipo} de {empleado.get('nombre')} a las {ts_txt}")
            aceptadas.append(id_local)

        if aceptadas:
            worker.asistencias_sincronizadas.emit()
        return jsonify({"status": "success", "aceptadas": aceptadas, "rechazadas": rechazadas}), 200
    except Exception as e:
        logger.error(f"Error en registrar_pendientes: {e}")
        return jsonify({"error": "Error interno del servidor"}), 500
