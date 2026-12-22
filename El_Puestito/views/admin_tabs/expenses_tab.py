"""Pestaña Gastos: registrar lo que se gasta en El Puestito (insumos, energía, agua...)
y ver cuánto se gastó, en qué, y la ganancia contra las ventas del periodo."""
import csv
import datetime

from PyQt6.QtCore import Qt, QDate
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QFormLayout, QLabel, QLineEdit,
    QComboBox, QDateEdit, QDoubleSpinBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFileDialog, QAbstractItemView, QSplitter
)

from logger_setup import setup_logger
from src.database.repositories.expenses import CATEGORIAS_DEFECTO

logger = setup_logger()

ESTILO_TABLA = """
    QTableWidget { background: #1e1e24; alternate-background-color: #2a2a33; color: white;
                   border-radius: 5px; border: 1px solid #444;
                   selection-background-color: #1976d2; selection-color: white; }
    QHeaderView::section { background-color: #2b2b2b; color: white; padding: 5px; border: none; font-weight: bold; }
    QTableWidget::item { padding: 5px; }
"""
ESTILO_CAMPO = "padding: 6px; background-color: #2b2b2b; color: white; border-radius: 4px;"
METODOS = [("Efectivo", "efectivo"), ("Tarjeta", "tarjeta"), ("Transferencia", "transferencia")]


def _dinero(v):
    return f"C${v:,.2f}"


def _celda(texto, derecha=False):
    item = QTableWidgetItem(texto)
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if derecha:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return item


class ExpensesTab(QWidget):
    def __init__(self, app_controller, parent=None):
        super().__init__(parent)
        self.repo = app_controller.expense_repo
        self.editando_id = None
        self.gastos = []
        self.setup_ui()
        self.cambiar_periodo()

    # ------------------------------------------------------------------ UI
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # --- Formulario ---
        self.grupo_form = QGroupBox("Registrar gasto")
        form = QFormLayout()
        self.in_fecha = QDateEdit(QDate.currentDate())
        self.in_fecha.setCalendarPopup(True)
        self.in_fecha.setDisplayFormat("dd/MM/yyyy")
        self.in_categoria = QComboBox()
        self.in_categoria.setEditable(True)
        self.in_categoria.setToolTip("Elige una categoría o escribe una nueva")
        self.in_descripcion = QLineEdit()
        self.in_descripcion.setPlaceholderText("Ej. 20 lb de carne, recibo de luz de diciembre...")
        self.in_proveedor = QLineEdit()
        self.in_proveedor.setPlaceholderText("Opcional. Ej. Mercado, Disnorte, La Colonia...")
        self.in_monto = QDoubleSpinBox()
        self.in_monto.setRange(0, 10_000_000)
        self.in_monto.setDecimals(2)
        self.in_monto.setPrefix("C$ ")
        self.in_monto.setGroupSeparatorShown(True)
        self.in_metodo = QComboBox()
        for texto, valor in METODOS:
            self.in_metodo.addItem(texto, valor)
        for w in (self.in_fecha, self.in_categoria, self.in_descripcion, self.in_proveedor,
                  self.in_monto, self.in_metodo):
            w.setStyleSheet(ESTILO_CAMPO)

        form.addRow("Fecha:", self.in_fecha)
        form.addRow("Categoría:", self.in_categoria)
        form.addRow("Descripción:", self.in_descripcion)
        form.addRow("Proveedor:", self.in_proveedor)
        form.addRow("Monto:", self.in_monto)
        form.addRow("Pagado con:", self.in_metodo)

        botones = QHBoxLayout()
        self.btn_guardar = QPushButton("Agregar gasto")
        self.btn_guardar.setStyleSheet("background-color: #2e7d32; color: white; padding: 8px 14px; border-radius: 4px; font-weight: bold;")
        self.btn_cancelar = QPushButton("Cancelar edición")
        self.btn_cancelar.setStyleSheet("background-color: #555; color: white; padding: 8px 14px; border-radius: 4px;")
        self.btn_cancelar.setVisible(False)
        botones.addWidget(self.btn_guardar)
        botones.addWidget(self.btn_cancelar)
        botones.addStretch()
        form.addRow(botones)
        self.grupo_form.setLayout(form)

        # --- Resumen ---
        grupo_resumen = QGroupBox("Resumen del periodo")
        resumen = QVBoxLayout(grupo_resumen)
        self.lbl_ventas = QLabel()
        self.lbl_gastos = QLabel()
        self.lbl_ganancia = QLabel()
        for lbl in (self.lbl_ventas, self.lbl_gastos, self.lbl_ganancia):
            lbl.setStyleSheet("font-size: 16px; padding: 2px;")
            resumen.addWidget(lbl)
        resumen.addWidget(QLabel("Gastos por categoría:"))
        self.tabla_categorias = QTableWidget(0, 3)
        self.tabla_categorias.setHorizontalHeaderLabels(["Categoría", "Total", "%"])
        hc = self.tabla_categorias.horizontalHeader()
        hc.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hc.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hc.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_categorias.verticalHeader().setVisible(False)
        self.tabla_categorias.setAlternatingRowColors(True)
        self.tabla_categorias.setShowGrid(False)
        self.tabla_categorias.setStyleSheet(ESTILO_TABLA)
        resumen.addWidget(self.tabla_categorias)

        arriba = QSplitter(Qt.Orientation.Horizontal)
        arriba.addWidget(self.grupo_form)
        arriba.addWidget(grupo_resumen)
        arriba.setStretchFactor(0, 3)
        arriba.setStretchFactor(1, 2)
        layout.addWidget(arriba)

        # --- Filtros ---
        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Periodo:"))
        self.cmb_periodo = QComboBox()
        self.cmb_periodo.addItems(["Hoy", "Esta semana", "Este mes", "Mes anterior", "Este año", "Personalizado"])
        self.cmb_periodo.setCurrentIndex(2)
        self.f_desde = QDateEdit(QDate.currentDate())
        self.f_hasta = QDateEdit(QDate.currentDate())
        for d in (self.f_desde, self.f_hasta):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd/MM/yyyy")
        self.cmb_filtro_cat = QComboBox()
        for w in (self.cmb_periodo, self.f_desde, self.f_hasta, self.cmb_filtro_cat):
            w.setStyleSheet(ESTILO_CAMPO)
        filtros.addWidget(self.cmb_periodo)
        filtros.addWidget(QLabel("Desde:"))
        filtros.addWidget(self.f_desde)
        filtros.addWidget(QLabel("Hasta:"))
        filtros.addWidget(self.f_hasta)
        filtros.addWidget(QLabel("Categoría:"))
        filtros.addWidget(self.cmb_filtro_cat)
        filtros.addStretch()
        self.btn_editar = QPushButton("Editar")
        self.btn_editar.setStyleSheet("background-color: #1976d2; color: white; padding: 8px 14px; border-radius: 4px; font-weight: bold;")
        self.btn_eliminar = QPushButton("Eliminar")
        self.btn_eliminar.setStyleSheet("background-color: #c62828; color: white; padding: 8px 14px; border-radius: 4px; font-weight: bold;")
        self.btn_exportar = QPushButton("Exportar a Excel (CSV)")
        self.btn_exportar.setStyleSheet("background-color: #455a64; color: white; padding: 8px 14px; border-radius: 4px;")
        filtros.addWidget(self.btn_editar)
        filtros.addWidget(self.btn_eliminar)
        filtros.addWidget(self.btn_exportar)
        layout.addLayout(filtros)

        # --- Lista de gastos ---
        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["Fecha", "Categoría", "Descripción", "Proveedor", "Pagado con", "Monto"])
        h = self.tabla.horizontalHeader()
        for i in (0, 1, 3, 4, 5):
            h.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setShowGrid(False)
        self.tabla.setStyleSheet(ESTILO_TABLA)
        layout.addWidget(self.tabla, 1)

        # --- Conexiones ---
        self.btn_guardar.clicked.connect(self.guardar)
        self.btn_cancelar.clicked.connect(self.limpiar_form)
        self.btn_editar.clicked.connect(self.editar_seleccionado)
        self.btn_eliminar.clicked.connect(self.eliminar_seleccionado)
        self.btn_exportar.clicked.connect(self.exportar)
        self.tabla.itemDoubleClicked.connect(lambda *_: self.editar_seleccionado())
        self.cmb_periodo.currentIndexChanged.connect(self.cambiar_periodo)
        self.f_desde.dateChanged.connect(self._fechas_manuales)
        self.f_hasta.dateChanged.connect(self._fechas_manuales)
        self.cmb_filtro_cat.currentIndexChanged.connect(lambda *_: self.cargar())

        self._cargar_categorias()

    # ------------------------------------------------------------ Datos
    def _cargar_categorias(self):
        usadas = self.repo.categorias_usadas()
        todas = list(CATEGORIAS_DEFECTO) + [c for c in usadas if c not in CATEGORIAS_DEFECTO]
        actual = self.in_categoria.currentText()
        self.in_categoria.blockSignals(True)
        self.in_categoria.clear()
        self.in_categoria.addItems(todas)
        if actual:
            self.in_categoria.setCurrentText(actual)
        self.in_categoria.blockSignals(False)

        filtro = self.cmb_filtro_cat.currentData()
        self.cmb_filtro_cat.blockSignals(True)
        self.cmb_filtro_cat.clear()
        self.cmb_filtro_cat.addItem("Todas", None)
        for c in todas:
            self.cmb_filtro_cat.addItem(c, c)
        idx = self.cmb_filtro_cat.findData(filtro)
        self.cmb_filtro_cat.setCurrentIndex(max(0, idx))
        self.cmb_filtro_cat.blockSignals(False)

    def _rango(self):
        return self.f_desde.date().toPyDate(), self.f_hasta.date().toPyDate()

    def cambiar_periodo(self, *_):
        hoy = datetime.date.today()
        opcion = self.cmb_periodo.currentText()
        if opcion == "Hoy":
            desde = hasta = hoy
        elif opcion == "Esta semana":
            desde, hasta = hoy - datetime.timedelta(days=hoy.weekday()), hoy
        elif opcion == "Este mes":
            desde, hasta = hoy.replace(day=1), hoy
        elif opcion == "Mes anterior":
            hasta = hoy.replace(day=1) - datetime.timedelta(days=1)
            desde = hasta.replace(day=1)
        elif opcion == "Este año":
            desde, hasta = hoy.replace(month=1, day=1), hoy
        else:
            self.cargar()
            return
        for d, v in ((self.f_desde, desde), (self.f_hasta, hasta)):
            d.blockSignals(True)
            d.setDate(QDate(v.year, v.month, v.day))
            d.blockSignals(False)
        self.cargar()

    def _fechas_manuales(self, *_):
        if self.cmb_periodo.currentText() != "Personalizado":
            self.cmb_periodo.blockSignals(True)
            self.cmb_periodo.setCurrentText("Personalizado")
            self.cmb_periodo.blockSignals(False)
        self.cargar()

    def cargar(self):
        desde, hasta = self._rango()
        if desde > hasta:
            desde, hasta = hasta, desde
        try:
            self.gastos = self.repo.listar(desde, hasta, self.cmb_filtro_cat.currentData())
            por_cat = self.repo.total_por_categoria(desde, hasta)
            ventas = self.repo.ventas_total(desde, hasta)
        except Exception as e:
            logger.error(f"Error cargando gastos: {e}")
            QMessageBox.critical(self, "Gastos", f"No se pudieron cargar los gastos:\n{e}")
            return

        metodos = dict((v, t) for t, v in METODOS)
        self.tabla.setRowCount(len(self.gastos))
        for fila, g in enumerate(self.gastos):
            try:
                fecha = datetime.date.fromisoformat(str(g["fecha"])[:10]).strftime("%d/%m/%Y")
            except ValueError:
                fecha = str(g["fecha"])
            valores = [fecha, g["categoria"], g.get("descripcion") or "", g.get("proveedor") or "",
                       metodos.get(g.get("metodo_pago"), g.get("metodo_pago") or "")]
            for col, v in enumerate(valores):
                self.tabla.setItem(fila, col, _celda(v))
            self.tabla.setItem(fila, 5, _celda(_dinero(g["monto"]), derecha=True))

        total_gastos = sum(c["total"] for c in por_cat)
        self.tabla_categorias.setRowCount(len(por_cat))
        for fila, c in enumerate(por_cat):
            pct = (c["total"] / total_gastos * 100) if total_gastos else 0
            self.tabla_categorias.setItem(fila, 0, _celda(c["categoria"]))
            self.tabla_categorias.setItem(fila, 1, _celda(_dinero(c["total"]), derecha=True))
            self.tabla_categorias.setItem(fila, 2, _celda(f"{pct:.0f}%", derecha=True))

        ganancia = ventas - total_gastos
        color = "#4caf50" if ganancia >= 0 else "#ff5252"
        self.lbl_ventas.setText(f"Ventas cobradas: <b>{_dinero(ventas)}</b>")
        self.lbl_gastos.setText(f"Gastos: <b style='color:#ff9800'>{_dinero(total_gastos)}</b>")
        palabra = "Ganancia" if ganancia >= 0 else "Pérdida"
        self.lbl_ganancia.setText(f"{palabra}: <b style='color:{color}'>{_dinero(abs(ganancia))}</b>")

    # ---------------------------------------------------------- Acciones
    def guardar(self):
        categoria = self.in_categoria.currentText().strip()
        monto = self.in_monto.value()
        if not categoria:
            QMessageBox.warning(self, "Gastos", "Elige o escribe una categoría.")
            return
        if monto <= 0:
            QMessageBox.warning(self, "Gastos", "Escribe el monto del gasto.")
            return
        datos = dict(
            fecha=self.in_fecha.date().toPyDate().isoformat(), categoria=categoria, monto=monto,
            descripcion=self.in_descripcion.text(), proveedor=self.in_proveedor.text(),
            metodo_pago=self.in_metodo.currentData())
        try:
            if self.editando_id:
                self.repo.actualizar(self.editando_id, **datos)
                logger.info(f"Gasto {self.editando_id} actualizado.")
            else:
                self.repo.agregar(**datos)
                logger.info(f"Gasto agregado: {categoria} C${monto:.2f}")
        except Exception as e:
            logger.error(f"Error guardando gasto: {e}")
            QMessageBox.critical(self, "Gastos", f"No se pudo guardar el gasto:\n{e}")
            return
        self.limpiar_form()
        self._cargar_categorias()
        self.cargar()

    def limpiar_form(self):
        self.editando_id = None
        self.in_fecha.setDate(QDate.currentDate())
        self.in_descripcion.clear()
        self.in_proveedor.clear()
        self.in_monto.setValue(0)
        self.in_metodo.setCurrentIndex(0)
        self.grupo_form.setTitle("Registrar gasto")
        self.btn_guardar.setText("Agregar gasto")
        self.btn_cancelar.setVisible(False)

    def _seleccionado(self):
        fila = self.tabla.currentRow()
        if fila < 0 or fila >= len(self.gastos):
            QMessageBox.information(self, "Gastos", "Selecciona un gasto de la lista.")
            return None
        return self.gastos[fila]

    def editar_seleccionado(self):
        g = self._seleccionado()
        if not g:
            return
        self.editando_id = g["id_gasto"]
        try:
            f = datetime.date.fromisoformat(str(g["fecha"])[:10])
            self.in_fecha.setDate(QDate(f.year, f.month, f.day))
        except ValueError:
            pass
        self.in_categoria.setCurrentText(g["categoria"])
        self.in_descripcion.setText(g.get("descripcion") or "")
        self.in_proveedor.setText(g.get("proveedor") or "")
        self.in_monto.setValue(g["monto"])
        idx = self.in_metodo.findData(g.get("metodo_pago"))
        self.in_metodo.setCurrentIndex(max(0, idx))
        self.grupo_form.setTitle("Editando gasto")
        self.btn_guardar.setText("Guardar cambios")
        self.btn_cancelar.setVisible(True)

    def eliminar_seleccionado(self):
        g = self._seleccionado()
        if not g:
            return
        r = QMessageBox.question(
            self, "Eliminar gasto",
            f"¿Eliminar este gasto?\n\n{g['categoria']} - {_dinero(g['monto'])}\n{g.get('descripcion') or ''}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if r != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repo.eliminar(g["id_gasto"])
            logger.info(f"Gasto {g['id_gasto']} eliminado.")
        except Exception as e:
            QMessageBox.critical(self, "Gastos", f"No se pudo eliminar:\n{e}")
            return
        if self.editando_id == g["id_gasto"]:
            self.limpiar_form()
        self.cargar()

    def exportar(self):
        desde, hasta = self._rango()
        nombre = f"Gastos_{desde.strftime('%d-%m-%Y')}_al_{hasta.strftime('%d-%m-%Y')}.csv"
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar gastos", nombre, "CSV (*.csv)")
        if not ruta:
            return
        try:
            # utf-8-sig y punto y coma para que Excel en español lo abra bien
            with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Fecha", "Categoría", "Descripción", "Proveedor", "Pagado con", "Monto C$"])
                for g in self.gastos:
                    w.writerow([g["fecha"], g["categoria"], g.get("descripcion") or "",
                                g.get("proveedor") or "", g.get("metodo_pago") or "",
                                f"{g['monto']:.2f}"])
                w.writerow([])
                w.writerow(["", "", "", "", "TOTAL", f"{sum(g['monto'] for g in self.gastos):.2f}"])
            QMessageBox.information(self, "Gastos", f"Archivo guardado:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Gastos", f"No se pudo guardar el archivo:\n{e}")
