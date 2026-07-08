"""Modelo de proyecto GeoYOLO: creacion, apertura, guardado y estructura de carpetas.

Guarda toda la configuracion en un unico archivo JSON (`proyecto.geoyolo`)
dentro del directorio del proyecto. La lectura del raster (CRS, resolucion)
usa GDAL, que solo esta disponible dentro de QGIS o de un entorno con
`osgeo` instalado; se importa de forma local para que el resto del modulo
sea importable sin GDAL.
"""
import json
import os
from datetime import datetime

from .classes import ClassManager

PROJECT_FILE_NAME = "proyecto.geoyolo"

DEFAULT_SPLIT_RATIOS = {"train": 0.7, "val": 0.2, "test": 0.1}
TILE_SIZES = (256, 512, 640, 1024)
OVERLAPS = (0.0, 0.1, 0.2, 0.3)
IMAGE_FORMATS = ("jpg", "png")

# Estructura de carpetas creada en un proyecto nuevo (seccion 19 de la spec).
# images/ y labels/ (train/val/test) se crean en el momento de exportar,
# dentro de export/dataset/, para no confundirlas con los tiles "en bruto".
SUBDIRS = ("raster", "tiles", "metadata", "modelos", "export")


class GeoYoloProject:
    """Representa un proyecto de dataset GeoYOLO y su persistencia en disco."""

    def __init__(self):
        self.name: str = ""
        self.project_dir: str = ""
        self.raster_path: str = ""
        self.crs: str = ""
        self.resolution = (0.0, 0.0)
        self.created: str = ""
        self.user: str = ""
        self.tile_size: int = 640
        self.overlap: float = 0.1
        self.image_format: str = "jpg"
        self.split_ratios = dict(DEFAULT_SPLIT_RATIOS)
        self.class_manager = ClassManager()
        self.tiles: list = []          # lista de dicts, ver tiling.TileInfo.to_dict()
        self.tile_splits: dict = {}    # tile_id -> "train" | "val" | "test"

    # ------------------------------------------------------------------ #
    # Ciclo de vida
    # ------------------------------------------------------------------ #
    @classmethod
    def new(cls, project_dir: str, raster_path: str, name: str = "", user: str = "") -> "GeoYoloProject":
        if os.path.exists(os.path.join(project_dir, PROJECT_FILE_NAME)):
            raise FileExistsError(f"Ya existe un proyecto GeoYOLO en {project_dir}")
        if not os.path.isfile(raster_path):
            raise FileNotFoundError(f"No se encuentra el raster: {raster_path}")

        project = cls()
        project.project_dir = project_dir
        project.raster_path = raster_path
        project.name = name.strip() or os.path.basename(os.path.normpath(project_dir))
        project.user = user
        project.created = datetime.now().isoformat(timespec="seconds")

        for sub in SUBDIRS:
            os.makedirs(os.path.join(project_dir, sub), exist_ok=True)

        try:
            from osgeo import gdal
            ds = gdal.Open(raster_path)
            if ds is None:
                raise RuntimeError(f"GDAL no pudo abrir el raster: {raster_path}")
            gt = ds.GetGeoTransform()
            project.resolution = (abs(gt[1]), abs(gt[5]))
            project.crs = ds.GetProjection()
            ds = None
        except ImportError:
            # GDAL no disponible en este interprete (p. ej. al probar el
            # modelo fuera de QGIS): el CRS/resolucion se completan al
            # generar los tiles dentro del plugin real.
            pass

        project.save()
        return project

    @classmethod
    def open(cls, project_file_path: str) -> "GeoYoloProject":
        with open(project_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        project = cls()
        project.project_dir = os.path.dirname(os.path.abspath(project_file_path))
        project.name = data.get("name", "")
        project.raster_path = data.get("raster_path", "")
        project.crs = data.get("crs", "")
        project.resolution = tuple(data.get("resolution", (0.0, 0.0)))
        project.created = data.get("created", "")
        project.user = data.get("user", "")
        project.tile_size = data.get("tile_size", 640)
        project.overlap = data.get("overlap", 0.1)
        project.image_format = data.get("image_format", "jpg")
        project.split_ratios = data.get("split_ratios", dict(DEFAULT_SPLIT_RATIOS))
        project.class_manager = ClassManager.from_list(
            data.get("classes", []), next_id=data.get("next_class_id"))
        project.tiles = data.get("tiles", [])
        project.tile_splits = data.get("tile_splits", {})
        return project

    def save(self) -> str:
        if not self.project_dir:
            raise RuntimeError("El proyecto no tiene un directorio asignado")
        os.makedirs(self.project_dir, exist_ok=True)
        data = {
            "name": self.name,
            "raster_path": self.raster_path,
            "crs": self.crs,
            "resolution": list(self.resolution),
            "created": self.created,
            "user": self.user,
            "tile_size": self.tile_size,
            "overlap": self.overlap,
            "image_format": self.image_format,
            "split_ratios": self.split_ratios,
            "classes": self.class_manager.to_list(),
            "next_class_id": self.class_manager.next_id,
            "tiles": self.tiles,
            "tile_splits": self.tile_splits,
        }
        path = self.project_file()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return path

    def close(self) -> None:
        self.__init__()

    # ------------------------------------------------------------------ #
    # Rutas
    # ------------------------------------------------------------------ #
    def project_file(self) -> str:
        return os.path.join(self.project_dir, PROJECT_FILE_NAME)

    def tiles_dir(self) -> str:
        return os.path.join(self.project_dir, "tiles")

    def metadata_dir(self) -> str:
        return os.path.join(self.project_dir, "metadata")

    def export_root_dir(self) -> str:
        return os.path.join(self.project_dir, "export")

    def export_dataset_dir(self) -> str:
        return os.path.join(self.export_root_dir(), "dataset")

    def models_dir(self) -> str:
        return os.path.join(self.project_dir, "modelos")

    def tiles_geopackage(self) -> str:
        return os.path.join(self.metadata_dir(), "metadata.gpkg")

    def annotations_geopackage(self) -> str:
        return os.path.join(self.metadata_dir(), "annotations.gpkg")

    def is_open(self) -> bool:
        return bool(self.project_dir)
