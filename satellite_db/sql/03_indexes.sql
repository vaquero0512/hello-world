-- =============================================================
-- 03_indexes.sql
-- Índices para rendimiento óptimo en consultas espaciales y temporales
-- =============================================================

-- Índice espacial GIST (fundamental para consultas de intersección/área)
CREATE INDEX IF NOT EXISTS idx_satellite_images_footprint
    ON public.satellite_images USING GIST (footprint);

-- Índice por fecha de adquisición (filtros temporales frecuentes)
CREATE INDEX IF NOT EXISTS idx_satellite_images_date
    ON public.satellite_images (acquisition_date DESC);

-- Índice por fuente (Sentinel, PeruSat, Drone)
CREATE INDEX IF NOT EXISTS idx_satellite_images_source
    ON public.satellite_images (source);

-- Índice compuesto: fuente + fecha (consultas combinadas)
CREATE INDEX IF NOT EXISTS idx_satellite_images_source_date
    ON public.satellite_images (source, acquisition_date DESC);

-- Índice por cobertura de nubes (filtro muy común)
CREATE INDEX IF NOT EXISTS idx_satellite_images_cloud
    ON public.satellite_images (cloud_cover_pct)
    WHERE cloud_cover_pct IS NOT NULL;

-- Índice por proyecto
CREATE INDEX IF NOT EXISTS idx_satellite_images_project
    ON public.satellite_images (project_name)
    WHERE project_name IS NOT NULL;

-- Índice GIN para metadatos JSONB (búsqueda dentro del JSON)
CREATE INDEX IF NOT EXISTS idx_satellite_images_metadata
    ON public.satellite_images USING GIN (metadata);

-- Índice GIN para etiquetas (array de texto)
CREATE INDEX IF NOT EXISTS idx_satellite_images_tags
    ON public.satellite_images USING GIN (tags);

-- Índice por scene_id (búsquedas exactas)
CREATE INDEX IF NOT EXISTS idx_satellite_images_scene_id
    ON public.satellite_images (scene_id)
    WHERE scene_id IS NOT NULL;

-- -------------------------------------------------------
-- Función helper: buscar imágenes que intersectan un bbox
-- -------------------------------------------------------
CREATE OR REPLACE FUNCTION public.images_in_bbox(
    min_lon FLOAT, min_lat FLOAT,
    max_lon FLOAT, max_lat FLOAT,
    p_source TEXT DEFAULT NULL,
    max_cloud FLOAT DEFAULT 100
)
RETURNS TABLE (
    id UUID, source TEXT, acquisition_date DATE,
    cloud_cover_pct NUMERIC, resolution_m NUMERIC,
    file_path TEXT, footprint GEOMETRY
) LANGUAGE sql STABLE AS $$
    SELECT
        id, source::TEXT, acquisition_date::DATE,
        cloud_cover_pct, resolution_m,
        file_path, footprint
    FROM public.satellite_images
    WHERE ST_Intersects(
            footprint,
            ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326)
          )
      AND (p_source IS NULL OR source::TEXT = p_source)
      AND (cloud_cover_pct IS NULL OR cloud_cover_pct <= max_cloud)
    ORDER BY acquisition_date DESC;
$$;
