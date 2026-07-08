"""Punto de entrada del plugin GeoYOLO Dataset Builder para QGIS."""


def classFactory(iface):
    from .geoyolo_dataset_builder import GeoYoloDatasetBuilder
    return GeoYoloDatasetBuilder(iface)
