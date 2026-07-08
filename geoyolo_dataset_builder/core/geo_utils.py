"""Utilidades geometricas puras (sin dependencias de QGIS/GDAL).

Todas las funciones de este modulo trabajan con tipos basicos de Python
(numeros, tuplas) para poder probarse sin necesitar un entorno QGIS.
"""
from typing import Tuple


def geo_to_pixel(x: float, y: float, tile_x_min: float, tile_y_max: float,
                  res_x: float, res_y: float) -> Tuple[float, float]:
    """Convierte una coordenada geografica a coordenada de pixel dentro de un tile.

    Asume un raster sin rotacion (terminos de rotacion del geotransform
    iguales a 0), que es el caso habitual de imagenes satelitales/aereas
    ya ortorrectificadas.
    """
    px = (x - tile_x_min) / res_x
    py = (tile_y_max - y) / res_y
    return px, py


def pixel_to_geo(px: float, py: float, tile_x_min: float, tile_y_max: float,
                  res_x: float, res_y: float) -> Tuple[float, float]:
    """Inversa de geo_to_pixel: de pixel de tile a coordenada geografica."""
    x = tile_x_min + px * res_x
    y = tile_y_max - py * res_y
    return x, y


def bbox_geo_to_pixel(x_min: float, y_min: float, x_max: float, y_max: float,
                       tile_x_min: float, tile_y_max: float,
                       res_x: float, res_y: float) -> Tuple[float, float, float, float]:
    """Convierte una caja delimitadora en coordenadas geograficas a pixeles
    de tile, devolviendo (x_min, y_min, x_max, y_max) ya ordenados."""
    px1, py1 = geo_to_pixel(x_min, y_max, tile_x_min, tile_y_max, res_x, res_y)
    px2, py2 = geo_to_pixel(x_max, y_min, tile_x_min, tile_y_max, res_x, res_y)
    return min(px1, px2), min(py1, py2), max(px1, px2), max(py1, py2)


def bbox_pixel_to_geo(x_min: float, y_min: float, x_max: float, y_max: float,
                       tile_x_min: float, tile_y_max: float,
                       res_x: float, res_y: float) -> Tuple[float, float, float, float]:
    """Inversa de bbox_geo_to_pixel."""
    gx1, gy1 = pixel_to_geo(x_min, y_max, tile_x_min, tile_y_max, res_x, res_y)
    gx2, gy2 = pixel_to_geo(x_max, y_min, tile_x_min, tile_y_max, res_x, res_y)
    return min(gx1, gx2), min(gy1, gy2), max(gx1, gx2), max(gy1, gy2)


def to_yolo_line(class_id: int, x_min: float, y_min: float, x_max: float, y_max: float,
                  img_w: int, img_h: int) -> str:
    """Devuelve una linea de anotacion YOLO normalizada (class cx cy w h),
    recortando la caja a los limites de la imagen."""
    if img_w <= 0 or img_h <= 0:
        raise ValueError("img_w e img_h deben ser mayores que 0")
    x_min = max(0.0, min(x_min, img_w))
    x_max = max(0.0, min(x_max, img_w))
    y_min = max(0.0, min(y_min, img_h))
    y_max = max(0.0, min(y_max, img_h))
    w = max(0.0, x_max - x_min)
    h = max(0.0, y_max - y_min)
    x_center = x_min + w / 2.0
    y_center = y_min + h / 2.0
    return "{} {:.6f} {:.6f} {:.6f} {:.6f}".format(
        class_id,
        x_center / img_w,
        y_center / img_h,
        w / img_w,
        h / img_h,
    )


def iou(box_a: Tuple[float, float, float, float],
        box_b: Tuple[float, float, float, float]) -> float:
    """Intersection-over-union de dos cajas (x_min, y_min, x_max, y_max)."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0
