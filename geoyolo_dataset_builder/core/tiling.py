"""Generacion de tiles georreferenciados a partir del raster principal.

Usa GDAL directamente (via `osgeo.gdal`) tanto para leer el raster como para
escribir cada tile como JPG/PNG, evitando depender de OpenCV o Pillow: GDAL
ya sabe escribir JPEG/PNG y se instala siempre junto con QGIS.

Limitacion conocida (documentada, no oculta): solo se admiten rasters sin
rotacion en su geotransform (norte arriba), que es el caso de la practica
totalidad de las imagenes satelitales/aereas ya ortorrectificadas.
"""
import os
from dataclasses import dataclass, asdict
from typing import Callable, List, Optional

from osgeo import gdal

gdal.UseExceptions()


@dataclass
class TileInfo:
    id: str
    path: str
    col: int
    row: int
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    width: int
    height: int
    res_x: float
    res_y: float

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "TileInfo":
        return cls(**data)


def _band_stats(ds, max_bands: int = 3):
    band_count = min(ds.RasterCount, max_bands)
    stats = []
    for b in range(1, band_count + 1):
        band = ds.GetRasterBand(b)
        try:
            mn, mx, _mean, _std = band.ComputeStatistics(False)
        except Exception:
            mn, mx = band.ComputeRasterMinMax(False)
        if mn == mx:
            mx = mn + 1
        stats.append((mn, mx))
    return stats


def generate_tiles(raster_path: str, out_dir: str, tile_size: int = 640,
                    overlap: float = 0.1, image_format: str = "jpg",
                    progress_callback: Optional[Callable[[int, int], None]] = None
                    ) -> List[TileInfo]:
    """Recorre el raster principal y genera tiles georreferenciados en out_dir.

    Los tiles de borde pueden ser mas pequenos que `tile_size` (no se
    rellenan con padding): esto es habitual en herramientas de tiling y
    simplifica la exportacion, ya que YOLO redimensiona las imagenes al
    entrenar de todos modos.
    """
    image_format = image_format.lower()
    if image_format not in ("jpg", "jpeg", "png"):
        raise ValueError("Formato de imagen no soportado: usa 'jpg' o 'png'")
    if tile_size <= 0:
        raise ValueError("tile_size debe ser mayor que 0")
    if not (0 <= overlap < 1):
        raise ValueError("overlap debe estar entre 0 (incluido) y 1 (excluido)")

    os.makedirs(out_dir, exist_ok=True)

    ds = gdal.Open(raster_path)
    if ds is None:
        raise RuntimeError(f"No se pudo abrir el raster: {raster_path}")

    gt = ds.GetGeoTransform()
    if abs(gt[2]) > 1e-9 or abs(gt[4]) > 1e-9:
        raise RuntimeError(
            "El raster tiene rotacion en su geotransform; esta version del "
            "plugin solo admite rasters alineados a los ejes (norte arriba).")

    res_x, res_y = gt[1], abs(gt[5])
    x_size, y_size = ds.RasterXSize, ds.RasterYSize
    band_count = min(ds.RasterCount, 3)
    stride = max(1, int(round(tile_size * (1 - overlap))))

    driver_name = "JPEG" if image_format in ("jpg", "jpeg") else "PNG"
    ext = "jpg" if driver_name == "JPEG" else "png"

    needs_scaling = ds.GetRasterBand(1).DataType != gdal.GDT_Byte
    stats = _band_stats(ds) if needs_scaling else None

    rows = list(range(0, y_size, stride))
    cols = list(range(0, x_size, stride))
    total = len(rows) * len(cols)

    tiles: List[TileInfo] = []
    done = 0
    tile_idx = 0
    for row in rows:
        h = min(tile_size, y_size - row)
        for col in cols:
            w = min(tile_size, x_size - col)
            tile_idx += 1
            tile_id = f"tile_{tile_idx:06d}"
            out_path = os.path.join(out_dir, f"{tile_id}.{ext}")

            translate_kwargs = dict(
                format=driver_name,
                srcWin=[col, row, w, h],
                bandList=list(range(1, band_count + 1)),
            )
            if stats:
                translate_kwargs["outputType"] = gdal.GDT_Byte
                translate_kwargs["scaleParams"] = [[mn, mx, 0, 255] for mn, mx in stats]

            gdal.Translate(out_path, ds, **translate_kwargs)

            x_min = gt[0] + col * res_x
            x_max = gt[0] + (col + w) * res_x
            y_max = gt[3] - row * res_y
            y_min = gt[3] - (row + h) * res_y

            tiles.append(TileInfo(
                id=tile_id, path=out_path, col=col, row=row,
                x_min=x_min, y_min=y_min, x_max=x_max, y_max=y_max,
                width=w, height=h, res_x=res_x, res_y=res_y,
            ))
            done += 1
            if progress_callback:
                progress_callback(done, total)

    ds = None
    return tiles


def write_tiles_geopackage(tiles: List[TileInfo], gpkg_path: str, crs_wkt: str) -> None:
    """Guarda la extension y metadatos de cada tile en metadata.gpkg."""
    from qgis.core import (
        QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsGeometry,
        QgsProject, QgsRectangle, QgsVectorFileWriter, QgsVectorLayer,
    )
    from qgis.PyQt.QtCore import QVariant

    crs = QgsCoordinateReferenceSystem()
    crs.createFromWkt(crs_wkt)
    crs_str = crs.authid() or crs_wkt or "EPSG:4326"

    layer = QgsVectorLayer(f"Polygon?crs={crs_str}", "tiles", "memory")
    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("id", QVariant.String),
        QgsField("path", QVariant.String),
        QgsField("col", QVariant.Int),
        QgsField("row", QVariant.Int),
        QgsField("x_min", QVariant.Double),
        QgsField("y_min", QVariant.Double),
        QgsField("x_max", QVariant.Double),
        QgsField("y_max", QVariant.Double),
        QgsField("width", QVariant.Int),
        QgsField("height", QVariant.Int),
        QgsField("res_x", QVariant.Double),
        QgsField("res_y", QVariant.Double),
    ])
    layer.updateFields()

    features = []
    for t in tiles:
        feat = QgsFeature(layer.fields())
        rect = QgsRectangle(t.x_min, t.y_min, t.x_max, t.y_max)
        feat.setGeometry(QgsGeometry.fromRect(rect))
        feat.setAttributes([t.id, t.path, t.col, t.row, t.x_min, t.y_min,
                             t.x_max, t.y_max, t.width, t.height, t.res_x, t.res_y])
        features.append(feat)
    provider.addFeatures(features)
    layer.updateExtents()

    os.makedirs(os.path.dirname(gpkg_path), exist_ok=True)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "tiles"
    QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, gpkg_path, QgsProject.instance().transformContext(), options)


def is_tile_empty(path: str, std_threshold: float = 2.0) -> bool:
    """Heuristica simple: un tile se considera vacio si la desviacion
    estandar de sus pixeles es practicamente nula (imagen plana/sin datos)."""
    ds = gdal.Open(path)
    if ds is None:
        return True
    try:
        band = ds.GetRasterBand(1)
        _mn, _mx, _mean, std = band.ComputeStatistics(False)
        return std < std_threshold
    finally:
        ds = None
