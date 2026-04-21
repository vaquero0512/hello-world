"""Handles loading a satellite image into QGIS as a raster layer.

Called when the user double-clicks a footprint feature.
Supports:
  - Single GeoTIFF / JP2
  - Sentinel-2 .SAFE  → loads the TCI (true colour) JP2 inside GRANULE/
  - Multi-band GeoTIFF with optional contrast enhancement
"""
from __future__ import annotations

import glob
import logging
import os

from qgis.core import (
    QgsContrastEnhancement,
    QgsMessageLog,
    QgsProject,
    QgsRasterLayer,
    Qgis,
)
from qgis.PyQt.QtWidgets import QMessageBox

logger = logging.getLogger(__name__)

# Source-to-friendly-name mapping
SOURCE_LABELS = {
    "sentinel1": "S1",
    "sentinel2": "S2",
    "perusat1":  "PS1",
    "drone":     "UAV",
    "other":     "IMG",
}


def load_image_into_qgis(iface, image_id: str, file_path: str,
                          source: str, scene_id: str | None = None,
                          acquisition_date=None) -> bool:
    """
    Load the raster at file_path into QGIS.
    Returns True on success.
    """
    if not file_path:
        _warn(iface, "No se encontró la ruta del archivo para esta imagen.")
        return False

    # Resolve the actual raster path (SAFE directories need special handling)
    raster_path = _resolve_raster_path(file_path, source)
    if not raster_path:
        _warn(iface, f"No se pudo encontrar el archivo raster:\n{file_path}")
        return False

    if not os.path.exists(raster_path):
        _warn(iface, f"El archivo no existe en disco:\n{raster_path}")
        return False

    # Build a descriptive layer name
    label = SOURCE_LABELS.get(source, "IMG")
    date_str = str(acquisition_date)[:10] if acquisition_date else "???"
    name = scene_id or os.path.splitext(os.path.basename(raster_path))[0]
    layer_name = f"{label}_{date_str}_{name}"[:60]

    # Check if already loaded to avoid duplicates
    existing = _find_existing_layer(layer_name, raster_path)
    if existing:
        iface.setActiveLayer(existing)
        QgsMessageLog.logMessage(
            f"Capa ya cargada: {layer_name}", "SatelliteLoader", Qgis.Info)
        return True

    # Create and add the raster layer
    rlayer = QgsRasterLayer(raster_path, layer_name)
    if not rlayer.isValid():
        _warn(iface, f"QGIS no pudo cargar el raster:\n{raster_path}\n\n"
                     f"Verifique que el archivo no esté corrupto y que GDAL "
                     f"tenga el driver necesario.")
        return False

    QgsProject.instance().addMapLayer(rlayer)
    _apply_contrast_enhancement(rlayer, source)
    iface.setActiveLayer(rlayer)

    # Zoom to layer extent
    iface.mapCanvas().setExtent(rlayer.extent())
    iface.mapCanvas().refresh()

    QgsMessageLog.logMessage(
        f"Imagen cargada: {layer_name}  ({raster_path})",
        "SatelliteLoader", Qgis.Success)
    iface.messageBar().pushMessage(
        "Satellite Loader",
        f"Imagen cargada: {layer_name}",
        level=Qgis.Success, duration=4)
    return True


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_raster_path(file_path: str, source: str) -> str | None:
    """Return the actual loadable raster path from what's stored in the DB."""

    # Case 1: direct file that exists
    if os.path.isfile(file_path):
        return file_path

    # Case 2: .SAFE directory (Sentinel-2)
    if file_path.endswith(".SAFE") or os.path.isdir(file_path):
        return _resolve_safe(file_path)

    # Case 3: path stored without extension — try common extensions
    for ext in (".tif", ".TIF", ".tiff", ".jp2", ".JP2", ".vrt"):
        candidate = file_path + ext
        if os.path.exists(candidate):
            return candidate

    return None


def _resolve_safe(safe_dir: str) -> str | None:
    """Find the best raster inside a Sentinel-2 .SAFE directory."""
    if not os.path.isdir(safe_dir):
        return None

    # Priority: TCI (true colour) at 10 m → B04 → any JP2
    for pattern in [
        "GRANULE/*/IMG_DATA/R10m/*TCI*10m*.jp2",
        "GRANULE/*/IMG_DATA/*TCI*.jp2",
        "GRANULE/*/IMG_DATA/R10m/*B04*10m*.jp2",
        "GRANULE/*/IMG_DATA/*B04*.jp2",
        "GRANULE/*/IMG_DATA/**/*.jp2",
    ]:
        files = glob.glob(os.path.join(safe_dir, pattern), recursive=True)
        if files:
            return sorted(files)[0]

    # Last resort: any JP2 under the SAFE dir
    files = glob.glob(os.path.join(safe_dir, "**", "*.jp2"), recursive=True)
    return sorted(files)[0] if files else None


def _apply_contrast_enhancement(layer: QgsRasterLayer, source: str) -> None:
    """Apply sensible default contrast enhancement per sensor type."""
    renderer = layer.renderer()
    if renderer is None:
        return

    if source in ("sentinel2", "perusat1"):
        # Multi-band: cumulative count cut stretch
        layer.setContrastEnhancement(
            QgsContrastEnhancement.StretchToMinimumMaximum,
            QgsRasterLayer.ContrastEnhancementMinMax,
        )
    elif source == "sentinel1":
        # SAR: logarithmic stretch helps visualise
        layer.setContrastEnhancement(
            QgsContrastEnhancement.StretchToMinimumMaximum,
            QgsRasterLayer.ContrastEnhancementMinMax,
        )
    # Drone RGB: usually already well-stretched
    layer.triggerRepaint()


def _find_existing_layer(name: str, path: str) -> "QgsMapLayer | None":
    """Return already-loaded layer with same path, if any."""
    for layer in QgsProject.instance().mapLayers().values():
        if hasattr(layer, "source") and os.path.normpath(layer.source()) == \
                os.path.normpath(path):
            return layer
    return None


def _warn(iface, msg: str) -> None:
    QgsMessageLog.logMessage(msg, "SatelliteLoader", Qgis.Warning)
    iface.messageBar().pushMessage("Satellite Loader", msg,
                                   level=Qgis.Warning, duration=6)
