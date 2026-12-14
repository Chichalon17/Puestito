"""
Cálculo de nómina por minuto trabajado.

Regla de llegada tarde (margen de gracia de entrada, por defecto 15 min):
  * Llega antes o a la hora oficial  -> se cuenta desde que marcó.
  * Llega tarde DENTRO del margen     -> se cuenta desde la hora oficial (no se descuenta nada).
  * Llega tarde PASADO el margen      -> se cuenta desde que marcó: se descuentan solo los
                                         minutos que realmente no trabajó (nunca la hora completa).
El margen solo aplica a la PRIMERA entrada del día (si sale a almorzar y vuelve, el regreso
se cuenta tal cual).
"""
import datetime
from logger_setup import setup_logger

logger = setup_logger()

MARGEN_GRACIA_DEFECTO = 15


def _parse_hora(texto, defecto):
    try:
        h, m = map(int, str(texto).split(':'))
        return h, m
    except Exception:
        return defecto


def _nuevo_dia(is_holiday=False):
    return {"first_entry": None, "last_exit": None, "reg_mins": 0, "ot_mins": 0,
            "pay": 0.0, "is_holiday": is_holiday, "late_mins": 0, "grace_applied": False}


def inicio_efectivo(entrada, h_ent, m_ent, margen_min):
    """Devuelve (hora desde la que se paga, minutos tarde descontados, si se aplicó la gracia)."""
    oficial = entrada.replace(hour=h_ent, minute=m_ent, second=0, microsecond=0)
    if entrada <= oficial:
        return entrada, 0, False
    tarde = (entrada - oficial).total_seconds() / 60
    if tarde <= margen_min:
        return oficial, 0, True
    return entrada, tarde, False


def calcular_nomina(eventos, empleados, config):
    """
    eventos:   filas con 'id_empleado', 'timestamp' (ISO) y 'tipo' ('entrada'/'salida').
    empleados: lista de dicts con 'id_empleado' y 'rol'.
    config:    configuración de la app (roles_pago, horarios_y_margenes, politicas_pago_extra).
    Devuelve (resultados_por_empleado, detalle_diario_por_empleado).
    """
    roles_pago = config.get("roles_pago", {}) or {}
    horarios = config.get("horarios_y_margenes", {}) or {}
    politicas = config.get("politicas_pago_extra", {}) or {}

    h_ent, m_ent = _parse_hora(horarios.get("entrada_oficial", "08:00"), (8, 0))
    h_sal, m_sal = _parse_hora(horarios.get("salida_oficial", "17:00"), (17, 0))
    try:
        margen = float(horarios.get("margen_gracia_entrada", MARGEN_GRACIA_DEFECTO))
    except (TypeError, ValueError):
        margen = MARGEN_GRACIA_DEFECTO

    ot_multiplier = politicas.get("multiplicador_hora_extra", 2.0)
    feriados_info = politicas.get("feriados", {}) or {}
    holidays_list = feriados_info.get("fechas", []) or []
    holiday_mult = feriados_info.get("multiplicador", 2.0)

    employees_dict = {emp['id_empleado']: emp for emp in empleados}

    valid_entries = []
    for entry in eventos or []:
        try:
            valid_entries.append({
                "employee_id": entry['id_empleado'],
                "timestamp": datetime.datetime.fromisoformat(entry['timestamp']),
                "type": entry['tipo'],
            })
        except (ValueError, KeyError, TypeError):
            continue
    valid_entries.sort(key=lambda x: (x['employee_id'], x['timestamp']))

    results = {}
    details = {}
    entrada_abierta = {}       # por empleado: evita mezclar la entrada de uno con la salida de otro
    dias_con_entrada = set()   # (empleado, día) que ya tuvieron su primera entrada

    for entry in valid_entries:
        emp_id = entry['employee_id']
        ts = entry['timestamp']
        day_str = ts.date().isoformat()

        results.setdefault(emp_id, {"total_reg_mins": 0, "total_ot_mins": 0, "total_pay": 0.0,
                                    "total_reg_pay": 0.0, "total_ot_pay": 0.0, "total_late_mins": 0})
        emp_days = details.setdefault(emp_id, {})
        if day_str not in emp_days:
            emp_days[day_str] = _nuevo_dia(ts.strftime("%d-%m") in holidays_list)

        if entry['type'] == "entrada":
            if emp_days[day_str]["first_entry"] is None:
                emp_days[day_str]["first_entry"] = ts
            entrada_abierta[emp_id] = ts
            continue

        if entry['type'] != "salida":
            continue

        entrada = entrada_abierta.pop(emp_id, None)
        if entrada is None:
            continue  # salida sin entrada: se ignora

        shift_day = entrada.date().isoformat()
        if shift_day not in emp_days:
            emp_days[shift_day] = _nuevo_dia(entrada.strftime("%d-%m") in holidays_list)
        dia = emp_days[shift_day]
        dia["last_exit"] = ts

        # Margen de gracia: solo en la primera entrada del día
        inicio = entrada
        clave_dia = (emp_id, shift_day)
        if clave_dia not in dias_con_entrada:
            dias_con_entrada.add(clave_dia)
            inicio, tarde, gracia = inicio_efectivo(entrada, h_ent, m_ent, margen)
            dia["late_mins"] += tarde
            dia["grace_applied"] = dia["grace_applied"] or gracia
            results[emp_id]["total_late_mins"] += tarde

        total_minutes = (ts - inicio).total_seconds() / 60
        if total_minutes <= 0:
            logger.info(f"Salida inmediata para {emp_id} en turno del {shift_day}.")
            continue

        rol = (employees_dict.get(emp_id) or {}).get("rol")
        rate_info = roles_pago.get(rol) if rol else None
        if not rate_info or "pago_minuto" not in rate_info:
            logger.warning(f"No se pudo calcular pago para {emp_id} en turno del {shift_day} (rol '{rol}' o tarifa invalida).")
            continue
        rate = float(rate_info["pago_minuto"])

        overtime_start = inicio.replace(hour=h_sal, minute=m_sal, second=0, microsecond=0)
        if ts <= overtime_start:
            reg_m, ot_m = total_minutes, 0
        elif inicio >= overtime_start:
            reg_m, ot_m = 0, total_minutes
        else:
            reg_m = (overtime_start - inicio).total_seconds() / 60
            ot_m = (ts - overtime_start).total_seconds() / 60

        mult = holiday_mult if entrada.strftime("%d-%m") in holidays_list else 1.0
        reg_pay = reg_m * rate * mult
        ot_pay = ot_m * rate * ot_multiplier * mult

        r = results[emp_id]
        r["total_reg_mins"] += reg_m
        r["total_ot_mins"] += ot_m
        r["total_reg_pay"] += reg_pay
        r["total_ot_pay"] += ot_pay
        r["total_pay"] += reg_pay + ot_pay
        dia["reg_mins"] += reg_m
        dia["ot_mins"] += ot_m
        dia["pay"] += reg_pay + ot_pay

    return results, details


class PayrollService:
    def calculate_payroll(self, start_date_str, end_date_str):
        from src.config.config_service import config_service
        from src.database.repositories.attendance import attendance_repo
        from src.database.repositories.employees import employee_repo

        start_date = datetime.date.fromisoformat(start_date_str)
        end_date_exclusive = datetime.date.fromisoformat(end_date_str) + datetime.timedelta(days=1)
        eventos = attendance_repo.get_attendance_history_range(start_date.isoformat(), end_date_exclusive.isoformat())
        if not eventos:
            return {}, {}
        return calcular_nomina(eventos, employee_repo.get_employees(), config_service.get_config())


payroll_service = PayrollService()
