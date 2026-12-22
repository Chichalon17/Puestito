"""Gastos del negocio (insumos, energia, agua, alquiler...). Montos guardados en centavos."""
from src.database.connection import db_manager

CATEGORIAS_DEFECTO = [
    "Insumos / Compras", "Bebidas y cervezas", "Energía eléctrica", "Agua", "Gas",
    "Internet y teléfono", "Alquiler", "Salarios y pagos", "Mantenimiento y reparaciones",
    "Limpieza", "Transporte", "Impuestos y permisos", "Publicidad", "Otros",
]


def _centavos(monto):
    return int(round(float(monto or 0) * 100))


def _fila(r):
    r = dict(r)
    r["monto"] = (r.get("monto") or 0) / 100.0
    return r


class ExpenseRepository:
    def agregar(self, fecha, categoria, monto, descripcion="", proveedor="", metodo_pago="efectivo"):
        return db_manager.execute(
            "INSERT INTO gastos (fecha, categoria, descripcion, proveedor, monto, metodo_pago) "
            "VALUES (?, ?, ?, ?, ?, ?);",
            (str(fecha), categoria.strip(), (descripcion or "").strip(), (proveedor or "").strip(),
             _centavos(monto), metodo_pago))

    def actualizar(self, id_gasto, fecha, categoria, monto, descripcion="", proveedor="", metodo_pago="efectivo"):
        return db_manager.execute(
            "UPDATE gastos SET fecha=?, categoria=?, descripcion=?, proveedor=?, monto=?, metodo_pago=? "
            "WHERE id_gasto=?;",
            (str(fecha), categoria.strip(), (descripcion or "").strip(), (proveedor or "").strip(),
             _centavos(monto), metodo_pago, id_gasto))

    def eliminar(self, id_gasto):
        return db_manager.execute("DELETE FROM gastos WHERE id_gasto=?;", (id_gasto,))

    def listar(self, desde, hasta, categoria=None):
        sql = "SELECT * FROM gastos WHERE DATE(fecha) BETWEEN DATE(?) AND DATE(?)"
        params = [str(desde), str(hasta)]
        if categoria:
            sql += " AND categoria = ?"
            params.append(categoria)
        sql += " ORDER BY fecha DESC, id_gasto DESC;"
        return [_fila(r) for r in db_manager.fetchall(sql, tuple(params))]

    def total_por_categoria(self, desde, hasta):
        rows = db_manager.fetchall(
            "SELECT categoria, SUM(monto) AS total, COUNT(*) AS cantidad FROM gastos "
            "WHERE DATE(fecha) BETWEEN DATE(?) AND DATE(?) GROUP BY categoria ORDER BY total DESC;",
            (str(desde), str(hasta)))
        return [{"categoria": r["categoria"], "total": (r["total"] or 0) / 100.0, "cantidad": r["cantidad"]}
                for r in rows]

    def categorias_usadas(self):
        rows = db_manager.fetchall("SELECT DISTINCT categoria FROM gastos ORDER BY categoria;")
        return [r["categoria"] for r in rows]

    def ventas_total(self, desde, hasta):
        """Ventas cobradas en el periodo, para calcular la ganancia."""
        r = db_manager.fetchone("""
            SELECT SUM(d.cantidad * d.precio_unitario_congelado) AS total
            FROM ordenes o JOIN orden_detalle d ON o.id_orden = d.id_orden
            WHERE o.estado = 'cerrada' AND d.estado_item != 'cancelado'
              AND DATE(o.fecha_cierre) BETWEEN DATE(?) AND DATE(?);
        """, (str(desde), str(hasta)))
        return ((r or {}).get("total") or 0) / 100.0


expense_repo = ExpenseRepository()
