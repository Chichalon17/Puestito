from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCalendarWidget, QFrame, QTableWidget, QHeaderView, QTableWidgetItem, QComboBox
import datetime
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from logger_setup import setup_logger

logger = setup_logger()

class ReportsTab(QWidget):
    def __init__(self, app_controller, parent=None):
        super().__init__(parent)
        self.app_controller = app_controller
        self.setup_ui()
        self.mostrar_reporte_del_dia()

    def setup_ui(self):
        reportes_layout = QVBoxLayout(self)
        reportes_layout.setContentsMargins(20, 20, 20, 20)
        reportes_layout.setSpacing(20)
        top_container = QWidget()
        top_layout = QHBoxLayout(top_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(20)
        cal_wrapper = QWidget()
        cal_layout = QVBoxLayout(cal_wrapper)
        cal_layout.setContentsMargins(0, 0, 0, 0)
        cal_layout.setSpacing(5)
        lbl_fecha = QLabel("Seleccione fecha:")
        lbl_fecha.setStyleSheet("font-size: 16px; font-weight: bold; color: #dddddd;")
        cal_layout.addWidget(lbl_fecha)
        self.calendar = QCalendarWidget()
        self.calendar.setObjectName("report_calendar")
        self.calendar.setGridVisible(True)
        self.calendar.setFixedSize(400, 280)
        cal_layout.addWidget(self.calendar)
        self.stats_card = QFrame()
        self.stats_card.setObjectName("stats_card")
        self.stats_card.setStyleSheet("""
            QFrame#stats_card {
                background-color: #2b2b2b; 
                border: 1px solid #3d3d3d;
                border-radius: 12px;
            }
            QLabel { color: white; }
        """)
        stats_layout = QVBoxLayout(self.stats_card)
        stats_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stats_layout.setSpacing(5)
        lbl_titulo_ventas = QLabel("VENTAS TOTALES DEL DÍA")
        lbl_titulo_ventas.setAlignment(Qt.AlignmentFlag.AlignCenter) 
        lbl_titulo_ventas.setStyleSheet("font-size: 14px; font-weight: bold; color: #aaaaaa; letter-spacing: 1px;") 
        stats_layout.addWidget(lbl_titulo_ventas)
        self.report_total_label = QLabel("C$ 0.00")
        self.report_total_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.report_total_label.setStyleSheet("font-size: 48px; font-weight: bold; color: #4caf50;")
        stats_layout.addWidget(self.report_total_label)
        self.report_count_label = QLabel("0 artículos vendidos")
        self.report_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.report_count_label.setStyleSheet("font-size: 16px; color: #888888;")
        stats_layout.addWidget(self.report_count_label)

        # Desglose por forma de pago (el precio es el mismo en efectivo o tarjeta)
        self.report_pago_label = QLabel("")
        self.report_pago_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.report_pago_label.setWordWrap(True)
        self.report_pago_label.setStyleSheet("color: #cfcfcf; font-size: 14px; margin-top: 6px;")
        stats_layout.addWidget(self.report_pago_label)
        top_layout.addWidget(cal_wrapper)
        top_layout.addWidget(self.stats_card)
        top_layout.setStretch(0, 0) 
        top_layout.setStretch(1, 1) 
        reportes_layout.addWidget(top_container)
        lbl_desglose = QLabel("Desglose de productos:")
        lbl_desglose.setStyleSheet("font-size: 16px; font-weight: bold; margin-top: 10px;")
        self.report_table = QTableWidget()
        self.report_table.setObjectName("employee_table") 
        self.report_table.setColumnCount(2)
        self.report_table.setHorizontalHeaderLabels(["Platillo", "Cantidad Vendida"])
        self.report_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.report_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.report_table.setColumnWidth(1, 150)
        btn_web_report = QPushButton("Ver Gráficas Detalladas (Web)")
        btn_web_report.setObjectName("blue_button") 
        btn_web_report.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_web_report.setFixedHeight(40)
        btn_web_report.clicked.connect(self.abrir_reportes_web)
        reportes_layout.addWidget(btn_web_report) 

        # Productos (izquierda) y ventas por mesero (derecha)
        tablas_layout = QHBoxLayout()
        col_productos = QVBoxLayout()
        col_productos.addWidget(lbl_desglose)
        col_productos.addWidget(self.report_table)

        col_meseros = QVBoxLayout()
        meseros_header = QHBoxLayout()
        lbl_meseros = QLabel("Ventas por mesero:")
        lbl_meseros.setStyleSheet("font-size: 16px; font-weight: bold; margin-top: 10px;")
        self.periodo_meseros = QComboBox()
        self.periodo_meseros.addItems(["Día seleccionado", "Semana (lun–dom)", "Mes completo"])
        self.periodo_meseros.currentIndexChanged.connect(self.mostrar_ventas_por_mesero)
        meseros_header.addWidget(lbl_meseros)
        meseros_header.addStretch()
        meseros_header.addWidget(self.periodo_meseros)
        col_meseros.addLayout(meseros_header)

        self.lbl_rango_meseros = QLabel("")
        self.lbl_rango_meseros.setStyleSheet("color: #aaa; font-size: 12px;")
        col_meseros.addWidget(self.lbl_rango_meseros)

        self.meseros_table = QTableWidget()
        self.meseros_table.setObjectName("employee_table")
        self.meseros_table.setColumnCount(4)
        self.meseros_table.setHorizontalHeaderLabels(["Mesero", "Órdenes", "Productos", "Total (C$)"])
        hh = self.meseros_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.meseros_table.verticalHeader().setVisible(False)
        col_meseros.addWidget(self.meseros_table)

        tablas_layout.addLayout(col_productos, 1)
        tablas_layout.addLayout(col_meseros, 1)
        reportes_layout.addLayout(tablas_layout)
        self.calendar.selectionChanged.connect(self.mostrar_reporte_del_dia)

    def mostrar_reporte_del_dia(self):
        selected_date = self.calendar.selectedDate().toPyDate()
        selected_date_str = selected_date.isoformat()
        logger.info(f"Generando reporte visual para {selected_date_str}")
        total_ventas, items_vendidos = self.app_controller.data_manager.get_sales_report(selected_date_str)
        total_items = sum(item["cantidad_total"] for item in items_vendidos)
        self.report_total_label.setText(f"C$ {total_ventas:,.2f}") 
        self.report_count_label.setText(f"{total_items} artículos vendidos")
        self.report_table.setRowCount(len(items_vendidos))
        for row, item in enumerate(items_vendidos):
            item_nombre = QTableWidgetItem(item["nombre"])
            item_cantidad = QTableWidgetItem(str(item["cantidad_total"]))
            item_cantidad.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.report_table.setItem(row, 0, item_nombre)
            self.report_table.setItem(row, 1, item_cantidad)
        logger.info(f"Reporte generado. Total: C${total_ventas:.2f}")
        self.mostrar_formas_de_pago(selected_date_str)
        self.mostrar_ventas_por_mesero()

    def mostrar_formas_de_pago(self, fecha):
        try:
            filas = self.app_controller.order_repo.get_sales_by_payment_range(fecha, fecha)
        except Exception as e:
            logger.error(f"Error en formas de pago: {e}")
            filas = []
        efectivo = sum(f["total"] for f in filas if f["metodo"] == "efectivo")
        tarjeta = sum(f["total"] for f in filas if f["metodo"] == "tarjeta")
        sin_reg = sum(f["total"] for f in filas if f["metodo"] not in ("efectivo", "tarjeta"))
        partes = [f"💵 Efectivo: C$ {efectivo:,.2f}", f"💳 Tarjeta: C$ {tarjeta:,.2f}"]
        if sin_reg:
            partes.append(f"Sin registrar: C$ {sin_reg:,.2f}")
        nb = lambda t: t.replace(" ", "&nbsp;")  # que cada monto no se parta en dos lineas
        texto = " &nbsp;·&nbsp; ".join(nb(p) for p in partes)
        bancos = [f for f in filas if f["metodo"] == "tarjeta"]
        if bancos:
            detalle = ", ".join(nb(f"{f['banco'] or 'Sin banco'} C$ {f['total']:,.2f}") for f in bancos)
            texto += f"<br><span style='color:#9a9a9a; font-size:12px;'>Tarjeta por banco: {detalle}</span>"
        self.report_pago_label.setText(texto)

    def _rango_meseros(self):
        dia = self.calendar.selectedDate().toPyDate()
        modo = self.periodo_meseros.currentIndex()
        if modo == 1:  # semana lunes-domingo que contiene el dia
            inicio = dia - datetime.timedelta(days=dia.weekday())
            return inicio, inicio + datetime.timedelta(days=6)
        if modo == 2:  # mes completo
            inicio = dia.replace(day=1)
            siguiente = (inicio + datetime.timedelta(days=32)).replace(day=1)
            return inicio, siguiente - datetime.timedelta(days=1)
        return dia, dia

    def mostrar_ventas_por_mesero(self, *args):
        inicio, fin = self._rango_meseros()
        if inicio == fin:
            self.lbl_rango_meseros.setText(inicio.strftime("%d/%m/%Y"))
        else:
            self.lbl_rango_meseros.setText(f"Del {inicio.strftime('%d/%m/%Y')} al {fin.strftime('%d/%m/%Y')}")
        try:
            filas = self.app_controller.order_repo.get_sales_by_waiter_range(inicio.isoformat(), fin.isoformat())
        except Exception as e:
            logger.error(f"Error en ventas por mesero: {e}")
            filas = []
        self.meseros_table.setRowCount(len(filas))
        for row, f in enumerate(filas):
            valores = [f["mesero"], str(f["ordenes"]), str(f["productos"]), f"{f['total']:,.2f}"]
            for col, texto in enumerate(valores):
                celda = QTableWidgetItem(texto)
                if col > 0:
                    celda.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.meseros_table.setItem(row, col, celda)

    def abrir_reportes_web(self):
        selected_date = self.calendar.selectedDate().toPyDate().isoformat()
        url = f"{self.app_controller.SERVER_URL}/reportes-web?start={selected_date}&end={selected_date}"
        QDesktopServices.openUrl(QUrl(url))