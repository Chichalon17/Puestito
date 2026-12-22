"""
Diseño del ticket de El Puestito (recibo de venta y pre-cuenta).

Se usa en dos lugares para que siempre coincidan:
  - printer_service: lo envía a la impresora térmica (ESC/POS)
  - printer_tab: lo muestra en la vista previa

construir_ticket() devuelve una lista de renglones. Cada renglón es un dict:
  {"t": texto, "a": "left"|"center"|"right", "b": negrita, "g": letra grande}
o {"barcode": "POS 123"} para el código de barras.
"""
import datetime
import textwrap

ENCABEZADO_DEFECTO = "El Puestito Chinandega\nDe La Fise Chinandega media cuadra al norte.\n505 8294 9639"
PIE_DEFECTO = "Gracias por visitarnos"

# Textos que traía el programa antes; si siguen así se reemplazan por los nuevos
_ENCABEZADOS_VIEJOS = {"EL PUESTITO\nTicket de Venta", "EL PUESTITO\nTICKET DE VENTA", ""}
_PIES_VIEJOS = {"Gracias por su compra!", ""}


def encabezado(ajustes):
    texto = (ajustes.get("header") or "").strip()
    return ENCABEZADO_DEFECTO if texto in _ENCABEZADOS_VIEJOS else texto


def pie(ajustes):
    texto = (ajustes.get("footer") or "").strip()
    return PIE_DEFECTO if texto in _PIES_VIEJOS else texto


def ancho_papel(ajustes):
    """32 caracteres para papel de 58 mm, 48 para 80 mm."""
    try:
        return 48 if int(ajustes.get("ancho_papel", 32)) >= 48 else 32
    except (TypeError, ValueError):
        return 32


def margen_izquierdo(ajustes):
    """Espacios en blanco al inicio de cada renglon (0-20), para impresoras que cortan el lado izquierdo."""
    try:
        return max(0, min(20, int(ajustes.get("margen_izquierdo", 0) or 0)))
    except (TypeError, ValueError):
        return 0


def dinero(valor):
    return f"C${float(valor or 0):,.2f}"


def _r(texto, a="left", b=False, g=False):
    return {"t": texto, "a": a, "b": b, "g": g}


def _par(izq, der, ancho):
    """'Total     C$100.00' alineado a la derecha, como en el recibo."""
    espacio = max(1, 14 if ancho >= 48 else 10)
    linea = f"{izq}{' ' * 2}{der.rjust(espacio)}"
    return linea.rjust(ancho)


def construir_ticket(datos, ajustes, es_proforma=False, ahora=None):
    W = ancho_papel(ajustes)
    ahora = ahora or datetime.datetime.now()
    lineas = []

    # --- Encabezado del negocio ---
    renglones = [l.strip() for l in encabezado(ajustes).split("\n") if l.strip()]
    for i, texto in enumerate(renglones):
        if i == 0:
            if len(texto) <= W // 2:
                lineas.append(_r(texto, "center", True, True))
            else:
                for parte in textwrap.wrap(texto, W):
                    lineas.append(_r(parte, "center", True))
        else:
            for parte in textwrap.wrap(texto, W):
                lineas.append(_r(parte, "center"))
    lineas.append(_r(""))

    # --- Tipo de documento y fecha ---
    lineas.append(_r("Pre-cuenta" if es_proforma else "Recibo de venta", "center"))
    fecha = ahora.strftime("%d/%m/%Y %I:%M:%S ") + ("am" if ahora.hour < 12 else "pm")
    lineas.append(_r(fecha, "center"))
    lineas.append(_r(""))

    # --- Datos de la venta ---
    id_venta = datos.get("id_venta")
    if id_venta:
        lineas.append(_r(f"ID de Venta: POS {id_venta}"))
    mesa = str(datos.get("mesa_key") or "")
    if mesa:
        if "-" in mesa:
            base, sub = mesa.split("-", 1)
            lineas.append(_r(f"Mesa: {base}  ({sub})"))
        else:
            lineas.append(_r(f"Mesa: {mesa}"))
    meseros = datos.get("meseros") or []
    if meseros:
        for parte in textwrap.wrap(f"Empleado: {', '.join(meseros)}", W):
            lineas.append(_r(parte))
    lineas.append(_r(""))

    # --- Productos en columnas ---
    if W >= 48:
        c_desc, c_cant, c_tot = 24, 10, 14
    else:
        c_desc, c_cant, c_tot = 15, 6, 11
    lineas.append(_r("Descrip.".ljust(c_desc) + "Cant.".center(c_cant) + "Total".rjust(c_tot), b=True))
    total = float(datos.get("total", 0) or 0)
    items = datos.get("items", []) or []
    for n, item in enumerate(items):
        nombre = str(item.get("name", item.get("nombre", "")))
        if item.get("nombre_cerveza"):
            nombre = f"{nombre} ({item['nombre_cerveza']})"
        cant = item.get("qty", item.get("cantidad", 1))
        precio = float(item.get("price", item.get("precio_unitario", 0)) or 0)
        partes = textwrap.wrap(nombre.upper(), c_desc - 1) or [""]
        for i, parte in enumerate(partes):
            if i == 0:
                lineas.append(_r(parte.ljust(c_desc) + str(cant).center(c_cant) + dinero(cant * precio).rjust(c_tot)))
            else:
                lineas.append(_r(parte))
        if n < len(items) - 1:
            lineas.append(_r(""))
    lineas.append(_r("-" * W))

    # --- Totales ---
    if es_proforma:
        lineas.append(_r(_par("Subtotal", dinero(total), W)))
        propinas = []
        if ajustes.get("tip1_enabled", True):
            propinas.append(ajustes.get("tip1_percent", 10))
        if ajustes.get("tip2_enabled", True):
            propinas.append(ajustes.get("tip2_percent", 15))
        if ajustes.get("tip3_enabled", False):
            propinas.append(ajustes.get("tip3_percent", 20))
        for p in propinas:
            propina = total * p / 100.0
            lineas.append(_r(""))
            lineas.append(_r(_par(f"Propina sugerida {p}%", dinero(propina), W)))
            lineas.append(_r(_par(f"Total con {p}%", dinero(total + propina), W)))
        lineas.append(_r(""))
        lineas.append(_r(_par("Total a pagar", dinero(total), W), b=True))
    else:
        lineas.append(_r(_par("Subtotal", dinero(total), W)))
        lineas.append(_r(_par("Total", dinero(total), W), b=True))
        lineas.append(_r(""))
        metodo = datos.get("metodo_pago")
        if metodo == "tarjeta":
            banco = datos.get("banco")
            etiqueta = f"Tarjeta {banco}" if banco else "Tarjeta"
            lineas.append(_r(_par(etiqueta[: W - 14], dinero(total), W)))
        elif metodo == "efectivo":
            recibido = datos.get("recibido")
            recibido = total if recibido in (None, "") else float(recibido)
            lineas.append(_r(_par("Efectivo", dinero(recibido), W)))
            lineas.append(_r(_par("Cambio", dinero(max(0.0, recibido - total)), W)))

    # --- Pie y código de barras ---
    lineas.append(_r(""))
    for texto in [l.strip() for l in pie(ajustes).split("\n") if l.strip()]:
        for parte in textwrap.wrap(texto, W):
            lineas.append(_r(parte, "center"))
    if id_venta and not es_proforma:
        lineas.append({"barcode": f"POS {id_venta}"})
    return lineas


def como_texto(lineas, ajustes):
    """Versión en texto plano (para la vista previa en pantalla)."""
    W = ancho_papel(ajustes)
    salida = []
    for l in lineas:
        if "barcode" in l:
            salida.append("|| ||| | |||| || ||| |||".center(W))
            salida.append(l["barcode"].center(W))
            continue
        t = l["t"].upper() if l.get("g") else l["t"]
        if l["a"] == "center":
            t = t.center(W)
        elif l["a"] == "right":
            t = t.rjust(W)
        salida.append(t.rstrip())
    return "\n".join(salida)
