"""Estadisticas del dataset.

`aggregate_stats` es pura (no depende de QGIS/GDAL). `compute_stats(project)`
es el puente que lee el proyecto real (tiles + capa de anotaciones) y le
pasa datos simples a `aggregate_stats`.
"""
from collections import Counter
from typing import Dict, List, Tuple

BBox = Tuple[str, int, float, float, float, float]


def aggregate_stats(tile_ids: List[str], boxes: List[BBox], class_names: Dict[int, str]) -> dict:
    n_boxes = len(boxes)
    per_class = Counter()
    areas = []
    boxes_per_tile = Counter()

    for tid, cls, x1, y1, x2, y2 in boxes:
        name = class_names.get(cls, f"clase_{cls}")
        per_class[name] += 1
        areas.append(max(0.0, x2 - x1) * max(0.0, y2 - y1))
        boxes_per_tile[tid] += 1

    n_tiles = len(tile_ids)
    labeled_tiles = len({tid for tid in boxes_per_tile if tid in set(tile_ids)})

    return {
        "n_images": n_tiles,
        "n_tiles": n_tiles,
        "n_boxes": n_boxes,
        "objects_per_class": dict(per_class),
        "class_percentage": {
            k: (v / n_boxes * 100.0 if n_boxes else 0.0) for k, v in per_class.items()
        },
        "avg_boxes_per_image": (n_boxes / n_tiles) if n_tiles else 0.0,
        "avg_area_px": (sum(areas) / len(areas)) if areas else 0.0,
        "coverage_percent": (labeled_tiles / n_tiles * 100.0) if n_tiles else 0.0,
        "box_areas": areas,
    }


def compute_stats(project) -> dict:
    """Calcula las estadisticas del proyecto real (usado por el plugin)."""
    from .tiling import TileInfo
    from . import annotations as ann_mod

    tiles = [TileInfo.from_dict(t) for t in project.tiles]
    tiles_by_id = {t.id: t for t in tiles}

    layer = ann_mod.get_or_create_layer(project)
    boxes = ann_mod.iter_boxes_pixel(layer, tiles_by_id)
    class_names = {c.id: c.name for c in project.class_manager.classes}

    return aggregate_stats(list(tiles_by_id.keys()), boxes, class_names)
