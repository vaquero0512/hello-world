"""Capa de anotaciones (bounding boxes) georreferenciadas de un proyecto.

Las anotaciones se guardan como una capa vectorial de poligonos en
`metadata/annotations.gpkg`, en el CRS del raster original. Al guardarlas
como una QgsVectorLayer normal, el plugin puede reutilizar directamente las
herramientas nativas de edicion de QGIS (deshacer/rehacer, copiar/pegar,
eliminar, nodo) en lugar de reimplementarlas.
"""
import os
from typing import List, Tuple


def get_or_create_layer(project):
    """Abre (o crea si no existe) la capa de anotaciones del proyecto."""
    from qgis.core import (
        QgsCoordinateReferenceSystem, QgsField, QgsProject, QgsVectorFileWriter,
        QgsVectorLayer,
    )
    from qgis.PyQt.QtCore import QVariant

    gpkg_path = project.annotations_geopackage()
    layer_name = "annotations"

    if os.path.exists(gpkg_path):
        layer = QgsVectorLayer(f"{gpkg_path}|layername={layer_name}", "annotations", "ogr")
        if layer.isValid():
            return layer

    crs = QgsCoordinateReferenceSystem()
    crs.createFromWkt(project.crs)
    crs_str = crs.authid() or project.crs or "EPSG:4326"

    layer = QgsVectorLayer(f"Polygon?crs={crs_str}", "annotations", "memory")
    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("tile_id", QVariant.String),
        QgsField("class_id", QVariant.Int),
        QgsField("class_name", QVariant.String),
    ])
    layer.updateFields()

    os.makedirs(os.path.dirname(gpkg_path), exist_ok=True)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = layer_name
    QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, gpkg_path, QgsProject.instance().transformContext(), options)

    return QgsVectorLayer(f"{gpkg_path}|layername={layer_name}", "annotations", "ogr")


def add_bbox_feature(layer, tile_id: str, class_id: int, class_name: str, geometry) -> bool:
    """Agrega una nueva caja a la capa. La capa debe estar en modo edicion
    (`layer.startEditing()`) para que el cambio quede en el buffer de
    edicion de QGIS y sea compatible con deshacer/rehacer."""
    from qgis.core import QgsFeature

    feat = QgsFeature(layer.fields())
    feat.setGeometry(geometry)
    feat.setAttribute("tile_id", tile_id)
    feat.setAttribute("class_id", class_id)
    feat.setAttribute("class_name", class_name)
    return layer.addFeature(feat)


def find_tile_at_point(project_tiles, x: float, y: float):
    """Busqueda simple (lineal) del tile que contiene el punto (x, y)."""
    from .tiling import TileInfo

    for t in project_tiles:
        tile = t if isinstance(t, TileInfo) else TileInfo.from_dict(t)
        if tile.x_min <= x <= tile.x_max and tile.y_min <= y <= tile.y_max:
            return tile
    return None


def iter_boxes_pixel(layer, tiles_by_id) -> List[Tuple[str, int, float, float, float, float]]:
    """Devuelve todas las cajas en coordenadas de pixel del tile:
    (tile_id, class_id, x_min, y_min, x_max, y_max)."""
    from .geo_utils import bbox_geo_to_pixel

    boxes = []
    for feat in layer.getFeatures():
        tile_id = feat["tile_id"]
        tile = tiles_by_id.get(tile_id)
        if tile is None or feat.geometry() is None or feat.geometry().isEmpty():
            continue
        rect = feat.geometry().boundingBox()
        x1, y1, x2, y2 = bbox_geo_to_pixel(
            rect.xMinimum(), rect.yMinimum(), rect.xMaximum(), rect.yMaximum(),
            tile.x_min, tile.y_max, tile.res_x, tile.res_y)
        boxes.append((tile_id, feat["class_id"], x1, y1, x2, y2))
    return boxes
