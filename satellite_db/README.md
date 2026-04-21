# Base de Datos de Imágenes Satelitales – PostGIS + QGIS

Catálogo geoespacial de imágenes satelitales y de drones con visualización de footprints en QGIS y carga de imagen con doble clic.

## Arquitectura

```
satellite_db/
├── sql/
│   ├── 01_create_database.sql   # Extensiones PostGIS
│   ├── 02_create_schema.sql     # Tablas, vistas, triggers
│   └── 03_indexes.sql           # Índices espaciales + función búsqueda por bbox
├── ingestion/
│   ├── base_ingestor.py         # Clase base con upsert y helpers GDAL
│   ├── sentinel_ingestor.py     # Sentinel-1 SAR y Sentinel-2 MSI (.SAFE)
│   ├── perusat_ingestor.py      # PeruSAT-1 (DIM_*.XML o GeoTIFF directo)
│   ├── drone_ingestor.py        # Ortomosaicos UAV (Pix4D, ODM, Agisoft…)
│   └── run_ingestion.py         # CLI de ingesta
├── qgis/
│   ├── satellite_loader/        # Plugin QGIS
│   │   ├── __init__.py
│   │   ├── metadata.txt
│   │   ├── satellite_loader.py          # Clase principal del plugin
│   │   ├── satellite_loader_dialog.py   # Interfaz gráfica (PyQt5)
│   │   ├── db_connection.py             # Gestión conexión PostGIS
│   │   └── image_loader.py             # Carga de raster en QGIS
│   └── install_plugin.py        # Script de instalación automática
├── config/
│   ├── config.yaml              # Configuración general
│   └── requirements.txt         # Dependencias Python
└── setup_database.sh            # Script bash de instalación de la BD
```

## Fuentes de imagen soportadas

| Fuente       | Sensor        | Formato                  | Resolución |
|--------------|---------------|--------------------------|------------|
| `sentinel1`  | SAR C-band    | `.SAFE` (TIFF)           | 5–20 m     |
| `sentinel2`  | MSI 13 bandas | `.SAFE` (JP2)            | 10–60 m    |
| `perusat1`   | Óptico        | `DIM_*.XML` + TIFF/JP2   | 0.7 m PAN  |
| `drone`      | RGB / Multisp | GeoTIFF ortomosaico      | < 0.1 m    |

## Instalación rápida

### 1. Prerequisitos

```bash
# PostgreSQL 14+ con PostGIS 3+
sudo apt install postgresql postgis

# Python
pip install psycopg2-binary gdal PyYAML
```

### 2. Crear la base de datos

```bash
chmod +x setup_database.sh
./setup_database.sh localhost 5432 postgres
```

### 3. Ingestar imágenes

```bash
cd ingestion

# Sentinel-2
python run_ingestion.py \
  --source sentinel2 \
  --dir /data/sentinel2 \
  --db "postgresql://postgres:pass@localhost/satellite_imagery" \
  --project "Monitoreo Piura 2024"

# PeruSAT-1
python run_ingestion.py \
  --source perusat1 \
  --dir /data/perusat \
  --db "postgresql://postgres:pass@localhost/satellite_imagery"

# Drones (ortomosaicos GeoTIFF)
python run_ingestion.py \
  --source drone \
  --dir /data/vuelos \
  --sensor "RGB-DJI-Phantom4" \
  --altitude 120

# Todas las fuentes a la vez
python run_ingestion.py --source all --dir /data/imagenes
```

### 4. Instalar el plugin QGIS

```bash
cd qgis
python install_plugin.py --force
```

Luego en QGIS: **Complementos → Administrar e instalar complementos → Instalados → Satellite Imagery Loader ✔**

## Uso del plugin QGIS

1. Clic en el botón ![icono](qgis/satellite_loader/icon.png) o menú **Ráster → Imágenes Satelitales**
2. Complete los datos de conexión y haga clic en **Conectar**
3. Aplique filtros (fuente, fechas, % nubes, proyecto) y haga clic en **Buscar**
4. Clic en **Cargar footprints en QGIS** → aparece la capa vectorial coloreada por fuente
5. **Doble clic** en cualquier footprint en la tabla **o** en el mapa → se carga el raster

### Colores de footprints

| Color    | Fuente      |
|----------|-------------|
| 🟢 Verde  | Sentinel-1  |
| 🔵 Azul   | Sentinel-2  |
| 🔴 Rojo   | PeruSAT-1   |
| 🟠 Naranja | Drone/UAV  |

## Esquema de base de datos (tablas principales)

```sql
-- Tabla principal
SELECT id, source, sensor, acquisition_date, cloud_cover_pct,
       resolution_m, file_path, footprint
FROM public.satellite_images;

-- Búsqueda por bounding box
SELECT * FROM public.images_in_bbox(
    -77.5, -12.3, -76.8, -11.8,   -- Lima approx
    'sentinel2', 20               -- fuente, máx. nubes %
);

-- Vista para QGIS
SELECT * FROM public.v_footprints_qgis;

-- Resumen por fuente
SELECT * FROM public.v_imagery_summary;
```

## Variables de entorno

```bash
export PGPASSWORD="mi_contraseña"
export SAT_DB_HOST="192.168.1.10"
export SAT_DB_PORT="5432"
export SAT_DB_NAME="satellite_imagery"
```
