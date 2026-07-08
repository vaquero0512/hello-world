"""Gestion de las clases de objetos (catalogo de clases YOLO) de un proyecto.

Modulo puro en Python estandar: no depende de QGIS ni de GDAL, por lo que
puede probarse de forma aislada.
"""
from dataclasses import dataclass, asdict
from typing import List, Optional

DEFAULT_COLORS = [
    "#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231",
    "#911eb4", "#46f0f0", "#f032e6", "#bcf60c", "#fabebe",
    "#008080", "#e6beff", "#9a6324", "#fffac8", "#800000",
    "#aaffc3", "#808000", "#ffd8b1", "#000075", "#808080",
]


@dataclass
class ObjectClass:
    id: int
    name: str
    color: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ObjectClass":
        return cls(id=data["id"], name=data["name"], color=data["color"])


class ClassManager:
    """Mantiene el catalogo de clases de un proyecto.

    Los IDs no se reutilizan ni se reindexan al eliminar una clase, para no
    invalidar anotaciones ya guardadas que referencien esos IDs. La
    exportacion (core.export) se encarga de renumerar a IDs contiguos
    0..n-1, que es lo que exige el formato YOLO.
    """

    def __init__(self, classes: Optional[List[ObjectClass]] = None, next_id: Optional[int] = None):
        self._classes: List[ObjectClass] = list(classes) if classes else []
        # Contador monotono independiente de la lista actual de clases: si no
        # se hiciera asi, eliminar la ultima clase y agregar una nueva
        # reutilizaria su ID, y las anotaciones ya guardadas con ese ID
        # pasarian a apuntar silenciosamente a la clase equivocada.
        if next_id is None:
            next_id = (max((c.id for c in self._classes), default=-1)) + 1
        self._next_id = next_id

    @property
    def classes(self) -> List[ObjectClass]:
        return list(self._classes)

    @property
    def next_id(self) -> int:
        return self._next_id

    def add_class(self, name: str, color: Optional[str] = None) -> ObjectClass:
        name = (name or "").strip()
        if not name:
            raise ValueError("El nombre de la clase no puede estar vacio")
        if any(c.name.lower() == name.lower() for c in self._classes):
            raise ValueError(f"La clase '{name}' ya existe")
        new_id = self._next_id
        self._next_id += 1
        if color is None:
            color = DEFAULT_COLORS[new_id % len(DEFAULT_COLORS)]
        obj = ObjectClass(id=new_id, name=name, color=color)
        self._classes.append(obj)
        return obj

    def remove_class(self, class_id: int) -> None:
        before = len(self._classes)
        self._classes = [c for c in self._classes if c.id != class_id]
        if len(self._classes) == before:
            raise KeyError(f"Clase {class_id} no encontrada")

    def rename_class(self, class_id: int, new_name: str) -> None:
        new_name = (new_name or "").strip()
        if not new_name:
            raise ValueError("El nombre de la clase no puede estar vacio")
        for c in self._classes:
            if c.id == class_id:
                c.name = new_name
                return
        raise KeyError(f"Clase {class_id} no encontrada")

    def set_color(self, class_id: int, color: str) -> None:
        for c in self._classes:
            if c.id == class_id:
                c.color = color
                return
        raise KeyError(f"Clase {class_id} no encontrada")

    def get(self, class_id: int) -> Optional[ObjectClass]:
        return next((c for c in self._classes if c.id == class_id), None)

    def names(self) -> List[str]:
        return [c.name for c in self._classes]

    def to_list(self) -> list:
        return [c.to_dict() for c in self._classes]

    @classmethod
    def from_list(cls, data, next_id: Optional[int] = None) -> "ClassManager":
        return cls([ObjectClass.from_dict(d) for d in (data or [])], next_id=next_id)
