"""Widget de barras horizontales minimalista para la pestana Estadisticas.

Se implementa con QPainter en lugar de anadir una dependencia a
matplotlib/PyQtChart, para mantener el plugin simple y ligero.
"""
from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter
from qgis.PyQt.QtWidgets import QSizePolicy, QWidget


class BarChartWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []  # list[(label, value, color)]
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, data):
        """data: iterable de (label:str, value:float, color:str opcional)."""
        self._data = list(data)
        self.setMinimumHeight(max(120, 26 * len(self._data) + 10))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        try:
            if not self._data:
                painter.drawText(self.rect(), Qt.AlignCenter, "Sin datos")
                return

            max_value = max((v for _, v, *_ in self._data), default=0) or 1
            row_h = 24
            gap = 4
            label_w = min(140, self.width() // 3)
            bar_area_w = max(20, self.width() - label_w - 60)

            y = 4
            for label, value, *rest in self._data:
                color = QColor(rest[0]) if rest else QColor("#4363d8")
                painter.setPen(self.palette().text().color())
                painter.drawText(QRectF(0, y, label_w, row_h), Qt.AlignVCenter | Qt.AlignRight,
                                  f"{label}  ")

                bar_w = bar_area_w * (value / max_value)
                painter.setBrush(color)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(QRectF(label_w + 4, y + 3, max(2, bar_w), row_h - 6), 3, 3)

                painter.setPen(self.palette().text().color())
                painter.drawText(QRectF(label_w + 8 + bar_w, y, 50, row_h),
                                  Qt.AlignVCenter | Qt.AlignLeft, str(value))
                y += row_h + gap
        finally:
            painter.end()
