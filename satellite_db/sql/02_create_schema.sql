-- =============================================================
-- 02_create_schema.sql
-- Esquema principal de imágenes satelitales
-- =============================================================

-- -------------------------------------------------------
-- ENUM: fuentes de imagen soportadas
-- -------------------------------------------------------
DO $$ BEGIN
    CREATE TYPE image_source AS ENUM (
        'sentinel1',
        'sentinel2',
        'perusat1',
        'drone',
        'other'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE processing_level AS ENUM (
        'L0_RAW',
        'L1A',
        'L1B',
        'L1C',
        'L2A',
        'ORTHO',
        'MOSAIC'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- -------------------------------------------------------
-- TABLA PRINCIPAL: satellite_images
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.satellite_images (
    id                  UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    source              image_source NOT NULL,
    sensor              TEXT,                          -- e.g. MSI, SAR, RGB-Drone
    scene_id            TEXT        UNIQUE,            -- ID original del proveedor
    acquisition_date    TIMESTAMPTZ NOT NULL,
    processing_level    processing_level,
    resolution_m        NUMERIC(8,3),                  -- resolución espacial en metros
    cloud_cover_pct     NUMERIC(5,2) CHECK (cloud_cover_pct BETWEEN 0 AND 100),
    bands               TEXT[],                        -- ['B02','B03','B04','B08',...]
    epsg_code           INTEGER     DEFAULT 4326,
    footprint           GEOMETRY(POLYGON, 4326) NOT NULL,
    file_path           TEXT        NOT NULL,          -- ruta absoluta al archivo principal
    thumbnail_path      TEXT,                          -- imagen de previsualización
    file_size_mb        NUMERIC(12,3),
    checksum_md5        TEXT,
    metadata            JSONB       DEFAULT '{}',      -- metadatos adicionales libres
    tags                TEXT[]      DEFAULT '{}',      -- etiquetas personalizadas
    project_name        TEXT,                          -- proyecto al que pertenece
    operator            TEXT,                          -- usuario/operador que ingresó el dato
    ingested_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE  public.satellite_images IS 'Catálogo de imágenes satelitales y de drones con footprints geográficos';
COMMENT ON COLUMN public.satellite_images.file_path IS 'Ruta absoluta al archivo raster (GeoTIFF, JP2, SAFE, etc.)';
COMMENT ON COLUMN public.satellite_images.footprint IS 'Polígono del área cubierta en EPSG:4326';
COMMENT ON COLUMN public.satellite_images.metadata  IS 'Metadatos extras en formato JSON (bandas, ángulos, órbita, etc.)';

-- -------------------------------------------------------
-- TABLA: sensor_catalog  (referencia de sensores)
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.sensor_catalog (
    source          image_source PRIMARY KEY,
    full_name       TEXT NOT NULL,
    operator        TEXT,
    launch_year     INT,
    nominal_res_m   NUMERIC(8,3),
    swath_km        NUMERIC(8,1),
    revisit_days    NUMERIC(5,1),
    bands_info      JSONB DEFAULT '{}'
);

INSERT INTO public.sensor_catalog VALUES
  ('sentinel1', 'Sentinel-1 (SAR C-band)', 'ESA/Copernicus', 2014, 5,   250,  6,  '{"bands":["VV","VH"]}'),
  ('sentinel2', 'Sentinel-2 (MSI)',         'ESA/Copernicus', 2015, 10,  290,  5,  '{"bands":["B01","B02","B03","B04","B05","B06","B07","B08","B8A","B09","B10","B11","B12"]}'),
  ('perusat1',  'PeruSAT-1 (SPOT-like)',    'CONIDA/Peru',    2016, 0.7, 14,   3,  '{"bands":["PAN","R","G","B","NIR"]}'),
  ('drone',     'Dron/UAV ortomosaico',      NULL,             NULL, NULL, NULL, NULL,'{}'),
  ('other',     'Otra fuente',               NULL,             NULL, NULL, NULL, NULL,'{}')
ON CONFLICT DO NOTHING;

-- -------------------------------------------------------
-- TABLA: ingestion_log  (auditoría de cargas)
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ingestion_log (
    id              SERIAL      PRIMARY KEY,
    run_at          TIMESTAMPTZ DEFAULT NOW(),
    source          image_source,
    files_found     INT         DEFAULT 0,
    files_inserted  INT         DEFAULT 0,
    files_skipped   INT         DEFAULT 0,
    files_failed    INT         DEFAULT 0,
    error_details   TEXT,
    run_by          TEXT        DEFAULT CURRENT_USER
);

-- -------------------------------------------------------
-- TRIGGER: actualizar updated_at automáticamente
-- -------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_satellite_images_updated_at ON public.satellite_images;
CREATE TRIGGER trg_satellite_images_updated_at
    BEFORE UPDATE ON public.satellite_images
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- -------------------------------------------------------
-- VISTA: resumen por fuente
-- -------------------------------------------------------
CREATE OR REPLACE VIEW public.v_imagery_summary AS
SELECT
    source,
    COUNT(*)                                        AS total_scenes,
    MIN(acquisition_date)::DATE                     AS oldest_date,
    MAX(acquisition_date)::DATE                     AS newest_date,
    ROUND(AVG(cloud_cover_pct)::NUMERIC, 1)         AS avg_cloud_pct,
    ROUND(SUM(file_size_mb)::NUMERIC, 1)            AS total_size_mb,
    COUNT(*) FILTER (WHERE ingested_at > NOW() - INTERVAL '7 days') AS added_last_7d
FROM public.satellite_images
GROUP BY source;

-- -------------------------------------------------------
-- VISTA: footprints con atributos para QGIS
-- -------------------------------------------------------
CREATE OR REPLACE VIEW public.v_footprints_qgis AS
SELECT
    id,
    source::TEXT                                    AS source,
    sensor,
    scene_id,
    acquisition_date::DATE                          AS date,
    processing_level::TEXT                          AS level,
    resolution_m,
    cloud_cover_pct,
    bands,
    file_path,
    thumbnail_path,
    project_name,
    tags,
    ROUND(file_size_mb::NUMERIC, 1)                 AS size_mb,
    footprint                                       AS geom
FROM public.satellite_images;

COMMENT ON VIEW public.v_footprints_qgis IS 'Vista optimizada para carga en QGIS como capa vectorial de footprints';
