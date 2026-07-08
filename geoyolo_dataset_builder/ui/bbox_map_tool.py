"""Herramienta de digitalizacion de Bounding Boxes sobre el lienzo de QGIS.

Dibuja un rectangulo con clic-arrastre (like la herramienta de rectangulo
nativa de QGIS) y entrega la geometria resultante mediante un callback, en
vez de reimplementar un lienzo de edicion propio.
"""
from qgis.core import QgsGeometry, QgsRectangle, QgsWkbTypes
from qgis.gui import QgsMapTool, QgsRubberBand
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor


class BBoxMapTool(QgsMapTool):
    def __init__(self, canvas, on_box_finished):
        super().__init__(canvas)
        self.canvas = canvas
        self.on_box_finished = on_box_finished
        self.start_point = None
        self.rubber_band = QgsRubberBand(canvas, QgsWkbTypes.PolygonGeometry)
        self.rubber_band.setColor(QColor(255, 0, 0, 90))
        self.rubber_band.setStrokeColor(QColor(255, 0, 0))
        self.rubber_band.setWidth(2)
        self.setCursor(Qt.CrossCursor)

    @staticmethod
    def _rect_geometry(p1, p2):
        return QgsGeometry.fromRect(QgsRectangle(p1, p2))

    def canvasPressEvent(self, event):
        self.start_point = self.toMapCoordinates(event.pos())
        self.rubber_band.reset(QgsWkbTypes.PolygonGeometry)

    def canvasMoveEvent(self, event):
        if self.start_point is None:
            return
        current = self.toMapCoordinates(event.pos())
        self.rubber_band.setToGeometry(self._rect_geometry(self.start_point, current), None)

    def canvasReleaseEvent(self, event):
        if self.start_point is None:
            return
        end_point = self.toMapCoordinates(event.pos())
        geometry = self._rect_geometry(self.start_point, end_point)
        self.start_point = None
        self.rubber_band.reset(QgsWkbTypes.PolygonGeometry)
        if geometry.area() > 0:
            self.on_box_finished(geometry)

    def deactivate(self):
        self.start_point = None
        self.rubber_band.reset(QgsWkbTypes.PolygonGeometry)
        super().deactivate()
