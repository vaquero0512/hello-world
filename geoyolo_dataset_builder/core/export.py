"""Exportacion del dataset en formato YOLO.

Crea `export/dataset/{images,labels}/{train,val,test}/`, `classes.txt` y
`dataset.yaml`, listos para Ultralytics (YOLOv8/YOLO11/RT-DETR).
"""
import os
import shutil
from typing import Optional

from .geo_utils import to_yolo_line
from .splitting import assign_splits


def export_dataset(project, output_dir: Optional[str] = None, seed: int = 42,
                    progress_callback=None) -> dict:
    from . import annotations as ann_mod
    from .tiling import TileInfo

    tiles = [TileInfo.from_dict(t) for t in project.tiles]
    if not tiles:
        raise RuntimeError("El proyecto no tiene tiles generados todavia")
    tiles_by_id = {t.id: t for t in tiles}

    output_dir = output_dir or project.export_dataset_dir()
    for split in ("train", "val", "test"):
        os.makedirs(os.path.join(output_dir, "images", split), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "labels", split), exist_ok=True)

    splits = project.tile_splits or {}
    missing = [tid for tid in tiles_by_id if tid not in splits]
    if missing:
        splits = dict(splits)
        splits.update(assign_splits(missing, project.split_ratios, seed=seed))
    project.tile_splits = splits

    # Los IDs de clase almacenados en el proyecto pueden tener huecos (si se
    # elimino alguna clase); YOLO exige IDs contiguos 0..n-1, asi que se
    # renumeran solo en el momento de exportar.
    classes = sorted(project.class_manager.classes, key=lambda c: c.id)
    id_map = {c.id: i for i, c in enumerate(classes)}
    names = {i: c.name for i, c in enumerate(classes)}

    layer = ann_mod.get_or_create_layer(project)
    boxes = ann_mod.iter_boxes_pixel(layer, tiles_by_id)
    boxes_by_tile: dict = {}
    for tid, cls, x1, y1, x2, y2 in boxes:
        if cls not in id_map:
            continue  # caja con una clase que ya no existe en el proyecto
        boxes_by_tile.setdefault(tid, []).append((id_map[cls], x1, y1, x2, y2))

    total = len(tiles)
    for i, tile in enumerate(tiles):
        split = splits.get(tile.id, "train")

        img_dst = os.path.join(output_dir, "images", split, os.path.basename(tile.path))
        shutil.copyfile(tile.path, img_dst)

        label_path = os.path.join(output_dir, "labels", split, f"{tile.id}.txt")
        lines = [
            to_yolo_line(cls, x1, y1, x2, y2, tile.width, tile.height)
            for cls, x1, y1, x2, y2 in boxes_by_tile.get(tile.id, [])
        ]
        with open(label_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            if lines:
                f.write("\n")

        if progress_callback:
            progress_callback(i + 1, total)

    with open(os.path.join(output_dir, "classes.txt"), "w", encoding="utf-8") as f:
        for i in sorted(names):
            f.write(f"{names[i]}\n")

    with open(os.path.join(output_dir, "dataset.yaml"), "w", encoding="utf-8") as f:
        f.write("train: images/train\n")
        f.write("val: images/val\n")
        f.write("test: images/test\n\n")
        f.write(f"nc: {len(names)}\n\n")
        f.write("names:\n")
        for i in sorted(names):
            f.write(f"  {i}: {names[i]}\n")

    project.save()

    n_by_split = {"train": 0, "val": 0, "test": 0}
    for split in splits.values():
        n_by_split[split] = n_by_split.get(split, 0) + 1

    return {
        "output_dir": output_dir,
        "n_tiles": total,
        "n_boxes": len(boxes),
        "n_by_split": n_by_split,
        "n_classes": len(names),
    }
