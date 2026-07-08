"""Clase principal del plugin GeoYOLO Dataset Builder para QGIS."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QAction

from .ui.main_dock_widget import GeoYoloDockWidget


class GeoYoloDatasetBuilder:
    """Implementa la interfaz de plugin de QGIS (initGui/unload)."""

    MENU_NAME = "&GeoYOLO Dataset Builder"

    def __init__(self, iface):
        self.iface = iface
        self.dock_widget = None
        self.action = None

    def initGui(self):
        self.action = QAction("GeoYOLO Dataset Builder", self.iface.mainWindow())
        self.action.setCheckable(True)
        self.action.triggered.connect(self.toggle_dock)
        self.iface.addPluginToMenu(self.MENU_NAME, self.action)
        self.iface.addToolBarIcon(self.action)

    def toggle_dock(self):
        if self.dock_widget is None:
            self.dock_widget = GeoYoloDockWidget(self.iface)
            self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock_widget)
            self.dock_widget.visibilityChanged.connect(self.action.setChecked)
        self.dock_widget.setVisible(not self.dock_widget.isVisible())

    def unload(self):
        self.iface.removePluginMenu(self.MENU_NAME, self.action)
        self.iface.removeToolBarIcon(self.action)
        if self.dock_widget is not None:
            self.iface.removeDockWidget(self.dock_widget)
            self.dock_widget.deleteLater()
            self.dock_widget = None
