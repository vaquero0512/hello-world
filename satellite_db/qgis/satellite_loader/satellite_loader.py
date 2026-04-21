"""Main plugin class for the Satellite Imagery Loader."""
from __future__ import annotations

import os

from qgis.core import QgsApplication
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .satellite_loader_dialog import SatelliteLoaderDialog


class SatelliteLoaderPlugin:
    """QGIS Plugin for loading satellite imagery from PostGIS."""

    def __init__(self, iface):
        self.iface = iface
        self.dialog: SatelliteLoaderDialog | None = None
        self.action: QAction | None = None
        self._icon_path = os.path.join(os.path.dirname(__file__), "icon.png")

    def initGui(self):
        icon = QIcon(self._icon_path) if os.path.exists(self._icon_path) \
               else QgsApplication.getThemeIcon("/mActionAddRasterLayer.svg")
        self.action = QAction(icon, "Imágenes Satelitales", self.iface.mainWindow())
        self.action.setToolTip("Abrir catálogo de imágenes satelitales PostGIS")
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToRasterMenu("&Imágenes Satelitales", self.action)

    def unload(self):
        self.iface.removePluginRasterMenu("&Imágenes Satelitales", self.action)
        self.iface.removeToolBarIcon(self.action)
        if self.dialog:
            self.dialog.close()

    def run(self):
        if self.dialog is None:
            self.dialog = SatelliteLoaderDialog(self.iface)
        self.dialog.show()
        self.dialog.raise_()
