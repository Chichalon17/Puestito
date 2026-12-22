import sqlite3
from src.database.connection import db_manager
from logger_setup import setup_logger

logger = setup_logger()

CATEGORIA_ELIMINADOS = "__eliminados__"


class MenuRepository:
    def get_menu_with_categories(self):
        categorias = db_manager.fetchall(
            "SELECT * FROM menu_categorias WHERE nombre != ? ORDER BY nombre;", (CATEGORIA_ELIMINADOS,))
        items = db_manager.fetchall("SELECT * FROM menu_items WHERE COALESCE(eliminado, 0) = 0;")
        
        menu_completo = {"categorias": []}
        items_por_categoria = {}
        for item in items:
            item_copy = dict(item)
            if 'precio' in item_copy:
                item_copy['precio'] = item_copy['precio'] / 100.0
            if 'precio_michelada' in item_copy:
                item_copy['precio_michelada'] = item_copy['precio_michelada'] / 100.0
                
            cat_id = item_copy['id_categoria']
            if cat_id not in items_por_categoria:
                items_por_categoria[cat_id] = []
            items_por_categoria[cat_id].append(item_copy)
            
        for cat in categorias:
            menu_completo["categorias"].append({
                "nombre": cat['nombre'],
                "destino": cat.get('destino', 'cocina'), 
                "items": items_por_categoria.get(cat['id_categoria'], [])
            })
        return menu_completo

    def create_combo_item(self, nombre, precio_cordobas, descripcion, imagen=""):
        """Crea un combo en la categoria 'Promociones'. El precio llega en cordobas y se guarda en centavos."""
        import uuid
        db_manager.execute(
            "INSERT OR IGNORE INTO menu_categorias (nombre, destino) VALUES ('Promociones', 'cocina');"
        )
        cat = db_manager.fetchone("SELECT id_categoria FROM menu_categorias WHERE nombre = 'Promociones';")
        if not cat:
            raise RuntimeError("No se pudo crear la categoria Promociones")
        # El prefijo COMBO_ evita que el combo aparezca como ingrediente de otros combos
        id_item = f"COMBO_{uuid.uuid4().hex[:8]}"
        precio_centavos = int(round(float(precio_cordobas or 0) * 100))
        db_manager.execute(
            """INSERT INTO menu_items
               (id_item, id_categoria, nombre, descripcion, precio, precio_michelada, imagen, disponible)
               VALUES (?, ?, ?, ?, ?, 0, ?, 1);""",
            (id_item, cat['id_categoria'], nombre, descripcion, precio_centavos, imagen or "")
        )
        logger.info(f"Combo creado: {nombre} ({id_item}) C$ {precio_centavos / 100:.2f}")
        return id_item

    def get_available_menu_items(self):
        rows = db_manager.fetchall(
            "SELECT id_item FROM menu_items WHERE disponible = 1 AND COALESCE(eliminado, 0) = 0;")
        return {row['id_item'] for row in rows}

    def update_menu_item_availability(self, item_id, is_available):
        return db_manager.execute("UPDATE menu_items SET disponible = ? WHERE id_item = ?;", (int(is_available), item_id))

    def get_destinations_map(self, item_ids):
        if not item_ids:
            return {}
            
        placeholders = ','.join('?' * len(item_ids))
        query = f"""
        SELECT i.id_item, c.destino
        FROM menu_items i
        JOIN menu_categorias c ON i.id_categoria = c.id_categoria
        WHERE i.id_item IN ({placeholders})
        """
        rows = db_manager.fetchall(query, tuple(item_ids))
        return {row['id_item']: row['destino'] for row in rows}

    # ---------------- Eliminar sin romper el historial de ventas ----------------
    def _categoria_eliminados(self):
        db_manager.execute(
            "INSERT OR IGNORE INTO menu_categorias (nombre, destino) VALUES (?, 'cocina');",
            (CATEGORIA_ELIMINADOS,))
        return db_manager.fetchone(
            "SELECT id_categoria FROM menu_categorias WHERE nombre = ?;", (CATEGORIA_ELIMINADOS,))['id_categoria']

    def eliminar_item(self, item_id):
        """Borra el platillo. Si ya se vendio alguna vez, lo oculta en lugar de borrarlo
        (asi los reportes viejos siguen mostrando su nombre). Devuelve 'borrado' u 'oculto'."""
        db_manager.execute("UPDATE inventario SET id_menu_vinculado = NULL WHERE id_menu_vinculado = ?;", (item_id,))
        vendido = db_manager.fetchone("SELECT 1 AS x FROM orden_detalle WHERE id_item_menu = ? LIMIT 1;", (item_id,))
        if not vendido:
            try:
                db_manager.execute("DELETE FROM menu_items WHERE id_item = ?;", (item_id,))
                return "borrado"
            except sqlite3.IntegrityError:
                pass
        db_manager.execute(
            "UPDATE menu_items SET eliminado = 1, disponible = 0, id_categoria = ? WHERE id_item = ?;",
            (self._categoria_eliminados(), item_id))
        logger.info(f"Platillo {item_id} oculto (tiene ventas registradas).")
        return "oculto"

    def eliminar_categoria(self, nombre):
        cat = db_manager.fetchone("SELECT id_categoria FROM menu_categorias WHERE nombre = ?;", (nombre,))
        if not cat:
            return False
        items = db_manager.fetchall("SELECT id_item FROM menu_items WHERE id_categoria = ?;", (cat['id_categoria'],))
        for it in items:
            self.eliminar_item(it['id_item'])
        db_manager.execute("DELETE FROM menu_categorias WHERE id_categoria = ?;", (cat['id_categoria'],))
        return True


menu_repo = MenuRepository()
