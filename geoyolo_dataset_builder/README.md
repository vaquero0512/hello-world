# GeoYOLO Dataset Builder

Plugin para QGIS que crea datasets de entrenamiento en formato YOLO
(YOLOv8 / YOLO11 / RT-DETR) a partir de imagenes geoespaciales, manteniendo
en todo momento la relacion espacial entre cada etiqueta y el raster
original.

Flujo: **Proyecto -> Configuracion -> Generacion de tiles -> Etiquetado
(manual o asistido por IA) -> Control de calidad -> Exportacion YOLO**.

## Instalacion

1. Copia (o enlaza) la carpeta `geoyolo_dataset_builder/` dentro del
   directorio de plugins de QGIS:
   - Linux: `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
   - Windows: `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\`
   - macOS: `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
2. Reinicia QGIS (o `Complementos > Volver a cargar complementos` si tienes
   Plugin Reloader) y activa "GeoYOLO Dataset Builder" en
   `Complementos > Administrar e instalar complementos > Instalados`.
3. Abre el panel desde el icono de la barra de herramientas o desde el menu
   `Complementos > GeoYOLO Dataset Builder`.

Requiere QGIS 3.22+ (usa `QgsVectorFileWriter.writeAsVectorFormatV3`). No
necesita instalar nada mas: GDAL, NumPy y PyQt ya vienen con QGIS.

La deteccion automatica opcional (pestana "IA") requiere ademas
`onnxruntime` en el interprete Python de QGIS (`pip install onnxruntime`,
o via OSGeo4W Shell en Windows). Si no esta instalado, el boton muestra un
mensaje explicandolo en vez de fallar de forma confusa.

## Que hace cada pestana

| Pestana | Funcion |
|---|---|
| Proyecto | Nuevo / Abrir / Guardar / Cerrar proyecto (`proyecto.geoyolo`) |
| Configuracion | Tamano de tile (256/512/640/1024), solape (0/10/20/30%), formato (JPG/PNG), split train/val/test |
| Tiles | Genera los tiles georreferenciados + `metadata/metadata.gpkg` |
| Clases | Catalogo de clases (nombre, color, ID YOLO) |
| Etiquetado | Dibuja Bounding Box directamente sobre el lienzo de QGIS; edicion/deshacer/rehacer/copiar/pegar nativos de QGIS; navegacion Tab/Shift+Tab/Espacio |
| IA (opcional) | Auto Detect/Auto Label con un modelo YOLOv8/YOLO11 en ONNX |
| Control de Calidad | Tiles sin etiquetas, objetos pequenos, cajas duplicadas/superpuestas/fuera de tile/cortadas, clases invalidas, tiles vacios |
| Exportacion | `export/dataset/{images,labels}/{train,val,test}` + `classes.txt` + `dataset.yaml` |
| Estadisticas | Totales, objetos por clase, cobertura, area promedio |

## Decisiones de diseno (por que es simple)

- **El visor de etiquetado es el propio lienzo de QGIS**, mostrando el
  raster original. No se reimplementa un visor de imagenes: navegar entre
  tiles simplemente hace zoom del canvas a la extension de cada tile. Esto
  garantiza la trazabilidad geografica "gratis", sin logica adicional.
- **Las anotaciones son una QgsVectorLayer real** (`metadata/annotations.gpkg`,
  poligonos en el CRS del raster). Por eso Deshacer, Rehacer, Copiar, Pegar,
  Eliminar y edicion de nodos usan las acciones nativas de QGIS
  (`iface.actionUndo()`, etc.) en lugar de reimplementar un editor.
- **Generacion de tiles con GDAL puro** (`gdal.Translate`), sin OpenCV ni
  Pillow: GDAL ya sabe escribir JPEG/PNG y siempre esta disponible dentro
  de QGIS.
- **IDs de clase estables**: al eliminar una clase no se reindexan las
  demas ni se reutiliza su ID (evita que una anotacion antigua quede
  apuntando silenciosamente a una clase distinta). La exportacion renumera
  a IDs contiguos 0..n-1 solo en el momento de escribir `dataset.yaml`,
  que es lo que exige el formato YOLO.

## Limitaciones conocidas (documentadas, no ocultas)

- Solo admite rasters **sin rotacion** en el geotransform (norte arriba),
  que cubre la gran mayoria de imagenes satelitales/aereas ortorrectificadas.
- Para rasters con mas de 3 bandas se usan siempre las 3 primeras como
  RGB al generar los tiles (no hay seleccion de bandas en esta version).
- El redimensionado usado por la deteccion ONNX es por vecino mas cercano
  (mas simple, sin dependencias extra); no es tan preciso como un
  redimensionado bilineal/bicubico.
- **Auto Segment (SAM) y GroundingDINO no estan implementados.** En vez de
  simular una funcionalidad que no se puede validar sin un entorno QGIS
  real, se dejan como trabajo futuro (ver seccion siguiente).
- El plugin asume que el CRS del lienzo coincide con el del raster
  (sin reproyeccion al vuelo entre capas).
- La busqueda del tile que contiene una caja dibujada es lineal sobre la
  lista de tiles; en proyectos con decenas de miles de tiles puede notarse
  al etiquetar (no afecta a la exportacion).

## Mejoras futuras (no implementadas)

Segmentacion semantica/por instancias, clasificacion de escenas,
entrenamiento e inferencia desde el propio plugin, exportacion a
COCO/Pascal VOC/GeoJSON/Shapefile, integracion con Colab/Hugging Face,
descarga automatica de modelos, soporte OBIA, gestion de versiones de
dataset y bandas multiespectrales (NIR/SWIR/SAR) mas alla de RGB.

## Estructura del codigo

```
geoyolo_dataset_builder/
├── metadata.txt              # metadatos del plugin QGIS
├── __init__.py                # classFactory()
├── geoyolo_dataset_builder.py # clase principal (initGui/unload)
├── core/                      # logica de negocio (testeable sin QGIS)
│   ├── project.py             # proyecto .geoyolo, estructura de carpetas
│   ├── classes.py             # catalogo de clases (puro)
│   ├── tiling.py              # generacion de tiles con GDAL
│   ├── annotations.py         # capa vectorial de anotaciones
│   ├── quality.py             # control de calidad (checks puros + wrapper)
│   ├── stats.py                # estadisticas (agregacion pura + wrapper)
│   ├── splitting.py            # reparto train/val/test (puro)
│   ├── export.py               # exportacion YOLO
│   ├── geo_utils.py            # geo<->pixel, YOLO, IoU (puro)
│   └── ai.py                   # Auto Detect opcional via ONNX Runtime
├── ui/
│   ├── main_dock_widget.py     # panel principal con las 9 pestanas
│   ├── bbox_map_tool.py        # herramienta de dibujo de cajas
│   └── bar_chart_widget.py     # grafico de barras simple (QPainter)
└── tests/                      # unittest para los modulos puros de core/
```

Los modulos `geo_utils.py`, `classes.py`, `splitting.py` y las funciones
`check_*`/`aggregate_stats` de `quality.py`/`stats.py` no importan QGIS ni
GDAL: se pueden ejecutar con `python3 -m unittest discover -s
geoyolo_dataset_builder/tests -t .` fuera de QGIS. El resto del plugin
(tiling con GDAL, capas vectoriales, interfaz) solo puede probarse dentro
de QGIS real.
