"""Ventana de cobro: efectivo o tarjeta (mismo precio, sin comisión) y banco de la tarjeta."""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QButtonGroup, QFrame
)
from PyQt6.QtCore import Qt

ESTILO = """
QDialog { background-color: #1e1e24; }
QLabel { color: #e0e0e0; }
QLabel#titulo { font-size: 18px; font-weight: bold; color: #ffffff; }
QLabel#total { font-size: 34px; font-weight: bold; color: #2ecc71; }
QLabel#nota { font-size: 12px; color: #9a9a9a; }
QLabel#aviso { font-size: 12px; color: #f39c12; }
QPushButton#metodo {
    background-color: #2b2b2b; color: #e0e0e0; border: 2px solid #3d3d3d;
    border-radius: 10px; font-size: 17px; font-weight: bold; padding: 18px 10px;
}
QPushButton#metodo:checked { border: 2px solid #f76606; background-color: #3a2a1e; color: #ffffff; }
QPushButton#metodo:hover { background-color: #333333; }
QComboBox {
    background-color: #2b2b2b; color: #ffffff; border: 1px solid #555;
    border-radius: 6px; padding: 8px; font-size: 15px;
}
QComboBox QAbstractItemView { background-color: #2b2b2b; color: #ffffff; selection-background-color: #f76606; }
QPushButton#cobrar {
    background-color: #f76606; color: white; border: none; border-radius: 8px;
    font-size: 16px; font-weight: bold; padding: 12px 22px;
}
QPushButton#cobrar:disabled { background-color: #5a4636; color: #aaaaaa; }
QPushButton#cancelar {
    background-color: #3d3d3d; color: #e0e0e0; border: none; border-radius: 8px;
    font-size: 15px; padding: 12px 22px;
}
"""


class PaymentDialog(QDialog):
    """Pregunta cómo se paga la cuenta. Tras aceptar: self.metodo ('efectivo'/'tarjeta') y self.banco."""

    def __init__(self, texto_mesa, total_texto, bancos=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cobrar cuenta")
        self.setModal(True)
        self.setMinimumWidth(440)
        self.setStyleSheet(ESTILO)
        self.metodo = "efectivo"
        self.banco = None
        self.bancos = [b for b in (bancos or []) if str(b).strip()]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        titulo = QLabel(f"Cobrar {texto_mesa}")
        titulo.setObjectName("titulo")
        layout.addWidget(titulo)

        total = QLabel(total_texto)
        total.setObjectName("total")
        total.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(total)

        layout.addWidget(QLabel("¿Cómo paga el cliente?"))
        fila = QHBoxLayout()
        fila.setSpacing(12)
        self.btn_efectivo = QPushButton("💵  Efectivo")
        self.btn_tarjeta = QPushButton("💳  Tarjeta")
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        for btn in (self.btn_efectivo, self.btn_tarjeta):
            btn.setObjectName("metodo")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.grupo.addButton(btn)
            fila.addWidget(btn)
        self.btn_efectivo.setChecked(True)
        layout.addLayout(fila)

        nota = QLabel("Mismo precio en efectivo o tarjeta · sin comisión")
        nota.setObjectName("nota")
        nota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(nota)

        # Banco (solo con tarjeta, como registro)
        self.panel_banco = QFrame()
        banco_layout = QVBoxLayout(self.panel_banco)
        banco_layout.setContentsMargins(0, 0, 0, 0)
        banco_layout.setSpacing(6)
        banco_layout.addWidget(QLabel("Banco de la tarjeta:"))
        self.combo_banco = QComboBox()
        if self.bancos:
            self.combo_banco.addItem("— Seleccione el banco —", None)
            for b in self.bancos:
                self.combo_banco.addItem(str(b), str(b))
        banco_layout.addWidget(self.combo_banco)
        self.aviso_banco = QLabel("")
        self.aviso_banco.setObjectName("aviso")
        self.aviso_banco.setWordWrap(True)
        banco_layout.addWidget(self.aviso_banco)
        if not self.bancos:
            self.combo_banco.hide()
            self.aviso_banco.setText("No hay bancos registrados. El administrador puede agregarlos en "
                                     "Administración → Ajustes → Bancos. Se cobrará sin banco.")
        layout.addWidget(self.panel_banco)

        botones = QHBoxLayout()
        botones.addStretch()
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setObjectName("cancelar")
        self.btn_cobrar = QPushButton("Cobrar y cerrar")
        self.btn_cobrar.setObjectName("cobrar")
        self.btn_cobrar.setDefault(True)
        botones.addWidget(self.btn_cancelar)
        botones.addWidget(self.btn_cobrar)
        layout.addLayout(botones)

        self.btn_cancelar.clicked.connect(self.reject)
        self.btn_cobrar.clicked.connect(self._aceptar)
        self.grupo.buttonToggled.connect(lambda *_: self._actualizar())
        self.combo_banco.currentIndexChanged.connect(lambda *_: self._actualizar())
        self._actualizar()

    def _actualizar(self):
        es_tarjeta = self.btn_tarjeta.isChecked()
        self.panel_banco.setVisible(es_tarjeta)
        # Con bancos registrados, la tarjeta exige elegir uno
        falta_banco = es_tarjeta and bool(self.bancos) and self.combo_banco.currentData() is None
        self.btn_cobrar.setEnabled(not falta_banco)
        self.adjustSize()

    def _aceptar(self):
        if self.btn_tarjeta.isChecked():
            self.metodo = "tarjeta"
            self.banco = self.combo_banco.currentData() if self.bancos else None
        else:
            self.metodo = "efectivo"
            self.banco = None
        self.accept()
