"""Asignacion de tiles a los conjuntos train/val/test.

Modulo puro: no depende de QGIS ni GDAL.
"""
import random
from typing import Dict, List


def assign_splits(tile_ids: List[str], ratios: Dict[str, float], seed: int = 42) -> Dict[str, str]:
    """Reparte tile_ids entre 'train', 'val' y 'test' segun 'ratios'.

    El reparto es deterministico para una misma 'seed', de forma que
    reexportar el dataset produce siempre la misma division.
    """
    total = sum(ratios.get(k, 0) for k in ("train", "val", "test"))
    if total <= 0:
        raise ValueError("La suma de los ratios train/val/test debe ser mayor que 0")
    normalized = {k: ratios.get(k, 0) / total for k in ("train", "val", "test")}

    ids = sorted(tile_ids)
    random.Random(seed).shuffle(ids)

    n = len(ids)
    n_train = min(round(n * normalized["train"]), n)
    n_val = min(round(n * normalized["val"]), n - n_train)

    assignment: Dict[str, str] = {}
    for tid in ids[:n_train]:
        assignment[tid] = "train"
    for tid in ids[n_train:n_train + n_val]:
        assignment[tid] = "val"
    for tid in ids[n_train + n_val:]:
        assignment[tid] = "test"
    return assignment
