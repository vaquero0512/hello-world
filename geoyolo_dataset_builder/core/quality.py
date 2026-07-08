"""Control de calidad del dataset.

Las funciones de verificacion (`check_*`) son puras: reciben listas simples
de tuplas y no dependen de QGIS/GDAL, por lo que se pueden probar de forma
aislada. `run_checks(project)` es la unica funcion que toca QGIS/GDAL (via
importaciones locales) y sirve de puente entre el proyecto real y las
comprobaciones puras.
"""
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .geo_utils import iou

MIN_BOX_SIZE_PX = 4            # cajas mas pequenas que esto (en cualquier lado) se marcan
MIN_BOX_AREA_RATIO = 0.0005    # area minima relativa al area del tile (0.05%)
DUPLICATE_IOU_THRESHOLD = 0.95
OVERLAP_IOU_THRESHOLD = 0.7
EDGE_TOLERANCE_PX = 1

# tile_id, class_id, x_min, y_min, x_max, y_max (coordenadas de pixel del tile)
BBox = Tuple[str, int, float, float, float, float]


@dataclass
class QualityIssue:
    check: str
    tile_id: str
    message: str
    severity: str = "warning"  # "warning" | "error"


def check_tiles_without_labels(tile_ids: List[str], boxes: List[BBox]) -> List[QualityIssue]:
    labeled = {b[0] for b in boxes}
    return [
        QualityIssue("sin_etiquetas", tid, "El tile no tiene ninguna caja delimitadora")
        for tid in tile_ids if tid not in labeled
    ]


def check_too_small(boxes: List[BBox], tile_sizes: Dict[str, Tuple[int, int]]) -> List[QualityIssue]:
    issues = []
    for tid, cls, x1, y1, x2, y2 in boxes:
        w, h = x2 - x1, y2 - y1
        tile_w, tile_h = tile_sizes.get(tid, (0, 0))
        area_ratio = (w * h) / (tile_w * tile_h) if tile_w and tile_h else 0
        if w < MIN_BOX_SIZE_PX or h < MIN_BOX_SIZE_PX or area_ratio < MIN_BOX_AREA_RATIO:
            issues.append(QualityIssue(
                "objeto_pequeno", tid,
                f"Caja de clase {cls} demasiado pequena ({w:.0f}x{h:.0f}px)"))
    return issues


def check_outside_tile(boxes: List[BBox], tile_sizes: Dict[str, Tuple[int, int]]) -> List[QualityIssue]:
    issues = []
    for tid, cls, x1, y1, x2, y2 in boxes:
        tile_w, tile_h = tile_sizes.get(tid, (0, 0))
        if x1 < 0 or y1 < 0 or x2 > tile_w or y2 > tile_h:
            issues.append(QualityIssue(
                "fuera_de_tile", tid, f"Caja de clase {cls} se extiende fuera del tile"))
    return issues


def check_cut_objects(boxes: List[BBox], tile_sizes: Dict[str, Tuple[int, int]]) -> List[QualityIssue]:
    issues = []
    for tid, cls, x1, y1, x2, y2 in boxes:
        tile_w, tile_h = tile_sizes.get(tid, (0, 0))
        if not tile_w or not tile_h:
            continue
        touches_edge = (
            x1 <= EDGE_TOLERANCE_PX or y1 <= EDGE_TOLERANCE_PX or
            x2 >= tile_w - EDGE_TOLERANCE_PX or y2 >= tile_h - EDGE_TOLERANCE_PX
        )
        if touches_edge:
            issues.append(QualityIssue(
                "objeto_cortado", tid, f"Caja de clase {cls} toca el borde del tile"))
    return issues


def check_duplicates(boxes: List[BBox]) -> List[QualityIssue]:
    issues = []
    by_tile: Dict[str, List[BBox]] = {}
    for b in boxes:
        by_tile.setdefault(b[0], []).append(b)
    for tid, blist in by_tile.items():
        for i in range(len(blist)):
            for j in range(i + 1, len(blist)):
                if blist[i][1] != blist[j][1]:
                    continue
                if iou(blist[i][2:], blist[j][2:]) >= DUPLICATE_IOU_THRESHOLD:
                    issues.append(QualityIssue(
                        "caja_duplicada", tid,
                        f"Dos cajas de clase {blist[i][1]} practicamente identicas"))
    return issues


def check_overlaps(boxes: List[BBox]) -> List[QualityIssue]:
    """Cajas que se superponen mucho sin llegar a considerarse duplicados exactos."""
    issues = []
    by_tile: Dict[str, List[BBox]] = {}
    for b in boxes:
        by_tile.setdefault(b[0], []).append(b)
    for tid, blist in by_tile.items():
        for i in range(len(blist)):
            for j in range(i + 1, len(blist)):
                overlap = iou(blist[i][2:], blist[j][2:])
                if OVERLAP_IOU_THRESHOLD <= overlap < DUPLICATE_IOU_THRESHOLD:
                    issues.append(QualityIssue(
                        "cajas_superpuestas", tid,
                        f"Cajas de clase {blist[i][1]}/{blist[j][1]} se superponen (IoU={overlap:.2f})"))
    return issues


def check_invalid_classes(boxes: List[BBox], valid_class_ids) -> List[QualityIssue]:
    valid = set(valid_class_ids)
    return [
        QualityIssue("clase_invalida", tid, f"Clase {cls} no existe en el proyecto")
        for tid, cls, *_ in boxes if cls not in valid
    ]


def run_all_checks(tile_ids: List[str], boxes: List[BBox],
                    tile_sizes: Dict[str, Tuple[int, int]],
                    valid_class_ids) -> List[QualityIssue]:
    """Ejecuta todas las comprobaciones puras y devuelve la lista combinada."""
    issues: List[QualityIssue] = []
    issues += check_tiles_without_labels(tile_ids, boxes)
    issues += check_too_small(boxes, tile_sizes)
    issues += check_outside_tile(boxes, tile_sizes)
    issues += check_cut_objects(boxes, tile_sizes)
    issues += check_duplicates(boxes)
    issues += check_overlaps(boxes)
    issues += check_invalid_classes(boxes, valid_class_ids)
    return issues


def run_checks(project) -> List[QualityIssue]:
    """Punto de entrada usado por el plugin: lee el proyecto real (tiles y
    capa de anotaciones de QGIS) y ejecuta todas las comprobaciones."""
    from .tiling import TileInfo, is_tile_empty
    from . import annotations as ann_mod

    tiles = [TileInfo.from_dict(t) for t in project.tiles]
    tiles_by_id = {t.id: t for t in tiles}
    tile_sizes = {t.id: (t.width, t.height) for t in tiles}

    layer = ann_mod.get_or_create_layer(project)
    boxes = ann_mod.iter_boxes_pixel(layer, tiles_by_id)
    valid_ids = [c.id for c in project.class_manager.classes]

    issues = run_all_checks(list(tiles_by_id.keys()), boxes, tile_sizes, valid_ids)

    for t in tiles:
        if is_tile_empty(t.path):
            issues.append(QualityIssue(
                "tile_vacio", t.id, "El tile parece no contener informacion (imagen plana)"))

    return issues
