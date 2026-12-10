from src.database.connection import db_manager
from logger_setup import setup_logger

logger = setup_logger()

class MenuRepository:
    def get_menu_with_categories(self):
        categorias = db_manager.fetchall("SELECT * FROM menu_categorias ORDER BY nombre;")
        items = db_manager.fetchall("SELECT * FROM menu_items;")
        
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
        rows = db_manager.fetchall("SELECT id_item FROM menu_items WHERE disponible = 1;")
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

menu_repo = MenuRepository()
