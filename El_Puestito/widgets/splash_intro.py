"""Animación del logo de El Puestito al abrir el programa (como en CR TECH).

Se muestran los cuadros de la animación (Assets/intro/f001.jpg ...) en una ventana sin bordes.
Al terminar se queda el logo fijo mientras se carga el programa y luego se desvanece.
Un clic o una tecla la salta. Si faltan los cuadros, el programa abre normal."""
import glob
import os

from PyQt6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

FPS = 30
TAMANO = 440          # lado de la ventana en pixeles
DESVANECER = 0.35     # segundos


class SplashIntro(QWidget):
    terminado = pyqtSignal()     # la animación acabó: ya se puede construir la ventana principal

    def __init__(self, carpeta):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.SplashScreen |
                            Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(TAMANO, TAMANO)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cuadros = [QPixmap(p) for p in sorted(glob.glob(os.path.join(carpeta, "f*.jpg")))]
        self.cuadros = [c for c in self.cuadros if not c.isNull()]
        self.indice = 0
        self.opacidad = 1.0
        self.reloj = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._fin_emitido = False
        self._cerrando = False
        self._reloj_fin = QElapsedTimer()

    @property
    def disponible(self):
        return len(self.cuadros) > 0

    def iniciar(self):
        pantalla = QApplication.primaryScreen().availableGeometry()
        self.move(pantalla.center() - self.rect().center())
        self.show()
        self.reloj.start()
        self.timer.start(1000 // FPS)

    def _tick(self):
        if self._cerrando:
            t = self._reloj_fin.elapsed() / 1000
            self.opacidad = max(0.0, 1 - t / DESVANECER)
            self.update()
            if self.opacidad <= 0:
                self.timer.stop()
                self.close()
            return
        i = int(self.reloj.elapsed() / 1000 * FPS)
        if i >= len(self.cuadros) - 1:
            self.indice = len(self.cuadros) - 1
            self.update()
            self._emitir_fin()
            return
        if i != self.indice:
            self.indice = i
            self.update()

    def _emitir_fin(self):
        if not self._fin_emitido:
            self._fin_emitido = True
            # Se deja pintar el ultimo cuadro antes de que el programa se ponga a cargar.
            QTimer.singleShot(30, self.terminado.emit)

    def desvanecer(self):
        """Llamar cuando la ventana principal ya esta lista."""
        self._cerrando = True
        self._reloj_fin.start()
        if not self.timer.isActive():
            self.timer.start(1000 // FPS)

    def saltar(self):
        if not self._fin_emitido:
            self.indice = len(self.cuadros) - 1
            self.update()
            self._emitir_fin()

    def mousePressEvent(self, e):
        self.saltar()

    def keyPressEvent(self, e):
        self.saltar()

    def paintEvent(self, e):
        if not self.cuadros:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(self.opacidad)
        r = QRectF(self.rect())
        borde = QPainterPath()
        borde.addRoundedRect(r, 28, 28)
        p.setClipPath(borde)
        p.fillRect(r, QColor(1, 1, 1))
        p.drawPixmap(r.toRect(), self.cuadros[self.indice])
        p.end()
